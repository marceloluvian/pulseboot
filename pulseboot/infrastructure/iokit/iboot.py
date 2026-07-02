# -*- coding: utf-8 -*-
"""USB control transfers to the iBoot of a device in Recovery/DFU mode via IOKit.

IOKitIBoot implements raw USB access in the style of libirecovery: opens the
device through the IOKit COM plugin and sends text commands via outbound
control transfers (bmRequestType=0x40).

WARNING: best-effort experimental. Vtable indices and CFUUIDs are centralized
in infrastructure/iokit/constants.py, verified against the macOS SDK.
"""
from __future__ import annotations

import ctypes
import logging

from pulseboot.domain.constants import (
    APPLE_VENDOR_ID,
    RECOVERY_PRODUCTS,
)
from pulseboot.application.errors import (
    IoctlUnavailableError,
    RecoveryCommandError,
    UsbTransferError as AppUsbTransferError,
)
from pulseboot.infrastructure.errors import (
    FrameworkUnavailableError,
    InfrastructureError,
    UsbTransferError as InfraUsbTransferError,
)
from pulseboot.infrastructure.iokit.constants import (
    _IDX_DEVICE_REQUEST_TO,
    _IDX_QUERY_INTERFACE,
    _IDX_RELEASE,
    _IDX_SET_CONFIGURATION,
    _IDX_USB_DEVICE_CLOSE,
    _IDX_USB_DEVICE_OPEN,
    _IDX_USB_DEVICE_OPEN_SEIZE,
    _KERN_SUCCESS,
    _USB_TIMEOUT_MS,
    _UUID_PLUGIN,
    _UUID_USB_DEVICE_INTERFACE_320,
    _UUID_USB_DEVICE_USERCLIENT,
)
from pulseboot.infrastructure.iokit.loader import IOKitLoader
from pulseboot.infrastructure.iokit.structs import (
    CFUUIDBytes,
    IOUSBDevRequestTO,
)

# Compatibility alias: existing IOKitIBoot code uses the unprefixed name.
UsbTransferError = InfraUsbTransferError

_log = logging.getLogger(__name__)


class IOKitIBoot:
    """Send iBoot commands to a device in Recovery/DFU via control transfer.

    Uses IOKitLoader to access IOKit/CoreFoundation and the vtable indices
    from infrastructure/iokit/constants.py. This is EXPERIMENTAL; if a step
    fails, InfrastructureError is raised so the caller can offer manual guidance.

    Flow (mirroring libirecovery irecv_open_with_* + irecv_send_command_raw):
      1) Locate the io_object_t of the device by idProduct.
      2) IOCreatePlugInInterfaceForService -> COM plugin.
      3) QueryInterface -> IOUSBDeviceInterface320.
      4) USBDeviceOpenSeize (fallback to USBDeviceOpen).
      5) SetConfiguration(1).
      6) For each command: ONE control transfer 0x40 with data "<cmd>\\0".
    """

    def __init__(self, loader: IOKitLoader) -> None:
        """Receive the already-initialized loader."""
        self._loader: IOKitLoader = loader

    def send_iboot_commands(
        self,
        commands: list,
        product_ids: tuple | None = None,
        tolerate_last: bool = True,
        location_id: int | None = None,
    ) -> str:
        """Open the Recovery/DFU device and send iBoot commands.

        Raises FrameworkUnavailableError if IOKit is not available, or
        InfrastructureError/UsbTransferError if any protocol step fails.

        tolerate_last: the last command is usually a reboot that drops the USB
        bus and causes the final transfer to fail; when True, that final error
        is ignored (reboot error tolerated: USB bus drops on purpose).

        location_id: when given, only the device whose IORegistry locationID
        matches is opened, so reboot commands never reach a different unit
        when several devices share a product id.
        """
        if product_ids is None:
            product_ids = tuple(RECOVERY_PRODUCTS)
        if not self._loader.available:
            raise FrameworkUnavailableError(
                "IOKit no está disponible en este entorno; usa la guía manual."
            )

        entry = self._find_entry_by_product(product_ids, location_id)
        if not entry:
            raise InfrastructureError(
                "no se encontró el dispositivo USB en ese modo para hablarle "
                "por IOKit."
            )

        device_iface = None
        plugin_ptr = ctypes.c_void_p()
        try:
            device_iface = self._open_usb_interface(entry, plugin_ptr)
            self._open_device(device_iface)
            try:
                # SetConfiguration(1) before the first transfer, as
                # libirecovery does. Runs inside the try block so the device
                # is closed even if it fails, and its return code is checked
                # instead of silently ignored.
                kr = self._vtable_call(
                    device_iface, _IDX_SET_CONFIGURATION, ctypes.c_int,
                    [ctypes.c_uint8], 1,
                )
                if kr != _KERN_SUCCESS:
                    raise InfrastructureError(
                        "SetConfiguration(1) falló "
                        "(código 0x{:08x}).".format(kr & 0xFFFFFFFF)
                    )
                last = len(commands) - 1
                for i, cmd in enumerate(commands):
                    tolerate = tolerate_last and i == last
                    self._send_command(device_iface, cmd, tolerate=tolerate)
            finally:
                self._vtable_call(
                    device_iface, _IDX_USB_DEVICE_CLOSE, ctypes.c_int, []
                )
            return "comandos enviados al iBoot: {}".format(", ".join(commands))
        finally:
            if device_iface:
                self._vtable_call(
                    device_iface, _IDX_RELEASE, ctypes.c_ulong, []
                )
            if plugin_ptr:
                self._loader.iokit.IODestroyPlugInInterface(plugin_ptr)
            self._loader.iokit.IOObjectRelease(entry)

    def _find_entry_by_product(
        self,
        product_ids,
        location_id: int | None = None,
    ) -> int | None:
        """Return the io_object_t of the Apple device that matches.

        Matches idVendor Apple + idProduct in product_ids. When location_id
        is given, the IORegistry "locationID" property must also match, so
        the right unit is selected when several devices share a product id.
        When location_id is None (could not be determined), falls back to the
        first product-id match to keep the no-UDID flow working.

        The caller must release the io_object_t with IOObjectRelease.
        """
        for class_name in (b"IOUSBHostDevice", b"IOUSBDevice"):
            for entry in self._loader.iter_matching(class_name):
                try:
                    vendor = self._loader.read_int_prop(entry, "idVendor")
                    product = self._loader.read_int_prop(entry, "idProduct")
                    matches = (
                        vendor == APPLE_VENDOR_ID and product in product_ids
                    )
                    if matches and location_id is not None:
                        entry_location = self._loader.read_int_prop(
                            entry, "locationID"
                        )
                        matches = entry_location == location_id
                except Exception:
                    # Release the io_object_t before re-raising to avoid
                    # leaking the Mach port if property reading fails.
                    self._loader.iokit.IOObjectRelease(entry)
                    raise
                if matches:
                    return entry
                self._loader.iokit.IOObjectRelease(entry)
        return None

    def _open_usb_interface(
        self,
        entry: int,
        plugin_ptr_out: ctypes.c_void_p,
    ) -> ctypes.c_void_p:
        """Build the IOUSBDeviceInterface for entry via the IOKit COM plugin.

        Leaves the plugin pointer in plugin_ptr_out (for later destruction)
        and returns the queried device interface pointer.
        """
        cf = self._loader.cf
        plugin_uuid = cf.CFUUIDGetConstantUUIDWithBytes(None, *_UUID_PLUGIN)
        userclient_uuid = cf.CFUUIDGetConstantUUIDWithBytes(
            None, *_UUID_USB_DEVICE_USERCLIENT
        )
        iface_uuid = cf.CFUUIDGetConstantUUIDWithBytes(
            None, *_UUID_USB_DEVICE_INTERFACE_320
        )

        score = ctypes.c_int32(0)
        kr = self._loader.iokit.IOCreatePlugInInterfaceForService(
            entry, userclient_uuid, plugin_uuid,
            ctypes.byref(plugin_ptr_out), ctypes.byref(score),
        )
        if kr != _KERN_SUCCESS or not plugin_ptr_out:
            raise InfrastructureError(
                "IOCreatePlugInInterfaceForService falló "
                "(código 0x{:08x}).".format(kr & 0xFFFFFFFF)
            )

        iface_bytes = cf.CFUUIDGetUUIDBytes(iface_uuid)
        device_iface = ctypes.c_void_p()
        hr = self._vtable_call(
            plugin_ptr_out, _IDX_QUERY_INTERFACE, ctypes.c_int32,
            [CFUUIDBytes, ctypes.POINTER(ctypes.c_void_p)],
            iface_bytes, ctypes.byref(device_iface),
        )
        if hr != 0 or not device_iface:
            raise InfrastructureError(
                "QueryInterface(IOUSBDeviceInterface) falló "
                "(código 0x{:08x}).".format(hr & 0xFFFFFFFF)
            )
        return device_iface

    def _open_device(self, device_iface: ctypes.c_void_p) -> None:
        """Open the device with USBDeviceOpenSeize, falling back to USBDeviceOpen.

        libirecovery uses Seize to claim the device even if another process
        holds it. If Seize fails, retries with plain USBDeviceOpen.
        """
        opened = self._vtable_call(
            device_iface, _IDX_USB_DEVICE_OPEN_SEIZE, ctypes.c_int, []
        )
        if opened == _KERN_SUCCESS:
            return
        opened = self._vtable_call(
            device_iface, _IDX_USB_DEVICE_OPEN, ctypes.c_int, []
        )
        if opened != _KERN_SUCCESS:
            raise InfrastructureError(
                "USBDeviceOpen/Seize falló (código 0x{:08x}); suele requerir "
                "que ninguna otra app (Finder, Apple Configurator) tenga el "
                "dispositivo tomado.".format(opened & 0xFFFFFFFF)
            )

    def _vtable_call(
        self,
        iface_ptr,
        index: int,
        restype,
        argtypes: list,
        *args,
    ):
        """Invoke the function at index in the vtable of an IOKit COM interface.

        iface_ptr is a pointer-to-pointer to the vtable (COM style). The first
        argument passed to the function is always that same pointer (this).
        Indices are centralized in iokit/constants.py, verified against
        IOUSBLib.h (macOS SDK). Vtable index per IOUSBDeviceInterface320.
        """
        # iface_ptr -> *(iface_ptr) = pointer to the function table.
        table_ptr = ctypes.cast(
            iface_ptr, ctypes.POINTER(ctypes.c_void_p)
        )[0]
        funcs = ctypes.cast(table_ptr, ctypes.POINTER(ctypes.c_void_p))
        fnptr = funcs[index]
        proto = ctypes.CFUNCTYPE(restype, ctypes.c_void_p, *argtypes)
        fn = proto(fnptr)
        return fn(iface_ptr, *args)

    def _device_request(
        self,
        device_iface,
        bm_request_type: int,
        b_request: int,
        w_value: int,
        w_index: int,
        data: bytes | None,
    ) -> int:
        """Assemble and send an IOUSBDevRequestTO (control transfer with timeout).

        Uses the DeviceRequestTO vtable method. Returns the IOReturn code.
        """
        req = IOUSBDevRequestTO()
        req.bmRequestType = bm_request_type
        req.bRequest = b_request
        req.wValue = w_value
        req.wIndex = w_index
        if data:
            buf = ctypes.create_string_buffer(data, len(data))
            req.wLength = len(data)
            req.pData = ctypes.cast(buf, ctypes.c_void_p)
        else:
            buf = None
            req.wLength = 0
            req.pData = None
        req.wLenDone = 0
        req.noDataTimeout = _USB_TIMEOUT_MS
        req.completionTimeout = _USB_TIMEOUT_MS

        kr = self._vtable_call(
            device_iface, _IDX_DEVICE_REQUEST_TO, ctypes.c_int,
            [ctypes.POINTER(IOUSBDevRequestTO)], ctypes.byref(req),
        )
        # Keep buf alive until here via the local reference.
        del buf
        return kr

    def _send_command(
        self,
        device_iface,
        command: str,
        tolerate: bool = False,
    ) -> None:
        """Send a text command to iBoot via a single control transfer.

        Mirrors irecv_send_command_raw from libirecovery: outbound control
        transfer (bmRequestType=0x40) with a NUL-terminated string. There is
        no second "commit" transfer; iBoot executes the command on receipt.

        If tolerate is True (reboot case, which drops the USB bus), a transfer
        error is ignored (reboot error tolerated: USB bus drops on purpose).
        """
        payload = command.encode("ascii", errors="replace") + b"\x00"
        kr = self._device_request(device_iface, 0x40, 0, 0, 0, payload)
        if kr != _KERN_SUCCESS and not tolerate:
            raise UsbTransferError(
                "falló el envío del comando '{}' "
                "(código 0x{:08x}).".format(command, kr & 0xFFFFFFFF)
            )


# ---------------------------------------------------------------------------
# Adapters: implement IBootGateway and UsbEnumerator
# ---------------------------------------------------------------------------


class IOKitIBootGateway:
    """Adapter that implements IBootGateway using IOKitIBoot.

    Wraps IOKitIBoot and translates Infrastructure errors to Application
    errors according to the layer error hierarchy:
      FrameworkUnavailableError -> IoctlUnavailableError
      InfraUsbTransferError     -> AppUsbTransferError
      InfrastructureError       -> RecoveryCommandError

    Implements IBootGateway via structural subtyping (no explicit inheritance).
    Only applies to Recovery; DFU does not accept iBoot text commands.
    """

    def __init__(self, loader: IOKitLoader) -> None:
        """Receive the already-initialized loader and create the IOKitIBoot instance."""
        self._iboot: IOKitIBoot = IOKitIBoot(loader)

    def send_commands(
        self,
        location_id: int | None,
        product_ids: frozenset[int],
        commands: list[str],
    ) -> None:
        """Send commands to iBoot via IOKit and translate infra->application errors.

        location_id pins the IOKit lookup to that exact USB device, so with
        several devices in Recovery the commands never reboot the wrong unit.
        If it is None (unknown), the first product-id match is used.

        Raises:
          IoctlUnavailableError if IOKit is not available.
          AppUsbTransferError   if a control transfer fails.
          RecoveryCommandError  for other infrastructure failures.
        """
        try:
            self._iboot.send_iboot_commands(
                list(commands),
                product_ids=tuple(product_ids),
                tolerate_last=True,
                location_id=location_id,
            )
        except FrameworkUnavailableError as exc:
            raise IoctlUnavailableError(
                "IOKit no está disponible; usa la guía de botones manual.",
                message_key="error.ioctl_unavailable",
            ) from exc
        except InfraUsbTransferError as exc:
            raise AppUsbTransferError(
                "falló el control transfer USB al iBoot: {}".format(exc),
                message_key="error.usb_transfer",
                params={"detail": str(exc)},
            ) from exc
        except InfrastructureError as exc:
            raise RecoveryCommandError(
                "error al enviar comandos al iBoot: {}".format(exc),
                message_key="error.recovery_command",
                params={"detail": str(exc)},
            ) from exc


class IOKitUsbEnumerator:
    """Adapter that implements UsbEnumerator via IOKit (experimental, best-effort).

    The USBDeviceReEnumerate vtable method has not been verified against
    IOUSBLib.h (macOS SDK) for IOUSBDeviceInterface320. Only 8 indices were
    verified. To avoid the risk of memory corruption from a wrong vtable index,
    reenumerate() returns False until the index is confirmed on hardware.

    Implements UsbEnumerator via structural subtyping (no explicit inheritance).
    """

    def __init__(self, loader: IOKitLoader) -> None:
        """Receive the already-initialized loader (for future use when implemented)."""
        self._loader: IOKitLoader = loader

    def reenumerate(self, location_id: int) -> bool:
        """Attempt USB re-enumeration on location_id. Returns False.

        The vtable index for USBDeviceReEnumerate has not been verified against
        the macOS SDK. Returning False is the safe behavior until the index is
        confirmed on hardware. Never raises (UsbEnumerator.reenumerate contract).
        """
        _log.debug(
            "reenumerate(0x%08x): USBDeviceReEnumerate vtable index unverified; "
            "returning False (pending hardware validation).",
            location_id,
        )
        return False
