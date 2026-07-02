# -*- coding: utf-8 -*-
"""Detection of Apple devices on the USB bus via IOKit.

IOKitDetector enumerates Apple devices in Recovery/DFU mode using the IOKit
registry. It covers both IOUSBHostDevice (modern macOS, Apple Silicon) and
IOUSBDevice (older macOS), deduplicating by locationID to avoid reporting the
same device twice.

Implements the IBootSource port (application/ports.py) via structural
subtyping: list_bootloader_devices() returns BootloaderDevices with
SourceStatus.
"""
from __future__ import annotations

import logging

from pulseboot.domain.constants import APPLE_VENDOR_ID
from pulseboot.domain.entities import (
    BootloaderDevices,
    RawBootloaderDevice,
    SourceStatus,
)
from pulseboot.domain.enums import DeviceMode
from pulseboot.domain.rules import classify_mode
from pulseboot.infrastructure.iokit.loader import IOKitLoader

_log = logging.getLogger(__name__)


class IOKitDetector:
    """Enumerate Apple devices on the USB bus via IOKit.

    Uses IOKitLoader to access the frameworks and read registry properties
    (idVendor, idProduct, locationID, serial, etc.). The result is a list of
    homogeneous dicts (vendor_id, product_id, location_id, serial,
    product_name, mode).
    """

    def __init__(self, loader: IOKitLoader) -> None:
        """Receive the already-initialized loader."""
        self._loader: IOKitLoader = loader

    def list_apple_usb_devices(self) -> list:
        """Enumerate Apple devices on the USB bus via IOKit.

        Returns a list of dicts with: vendor_id, product_id, location_id,
        serial, product_name, mode (as the DeviceMode.value string).
        Both IOUSBHostDevice (modern macOS / Apple Silicon) and IOUSBDevice
        (older macOS) are queried, then deduplicated by locationID.

        Returns an empty list without raising if IOKit is unavailable.
        """
        if not self._loader.available:
            return []

        found: dict = {}
        for class_name in (b"IOUSBHostDevice", b"IOUSBDevice"):
            for entry in self._loader.iter_matching(class_name):
                try:
                    vendor = self._loader.read_int_prop(entry, "idVendor")
                    if vendor != APPLE_VENDOR_ID:
                        continue
                    product = self._loader.read_int_prop(entry, "idProduct")
                    location = self._loader.read_int_prop(entry, "locationID")
                    serial = self._loader.read_str_prop(
                        entry, "USB Serial Number"
                    )
                    name = self._loader.read_str_prop(
                        entry, "USB Product Name"
                    )
                    key = location if location is not None else id(entry)
                    if key in found:
                        continue
                    found[key] = {
                        "vendor_id": vendor,
                        "product_id": product,
                        "location_id": location,
                        "serial": serial,
                        "product_name": name,
                        "mode": classify_mode(product).value,
                    }
                finally:
                    self._loader.iokit.IOObjectRelease(entry)
        return list(found.values())

    # -- IBootSource.list_bootloader_devices --------------------------------

    def list_bootloader_devices(self) -> BootloaderDevices:
        """Return Apple Recovery/DFU devices together with the IOKit source status.

        Implements IBootSource via structural subtyping. Never raises: if IOKit
        is unavailable or enumeration fails, returns BootloaderDevices with
        status.available=False and an empty list.

        Only includes devices whose idProduct corresponds to Recovery or DFU;
        Normal and Unknown mode devices are omitted (covered by usbmux).
        """
        if not self._loader.available:
            _log.debug("IOKit no disponible; BootloaderDevices vacío.")
            return BootloaderDevices(
                status=SourceStatus(name="iokit", available=False),
                devices=[],
            )
        try:
            raw_list = self.list_apple_usb_devices()
            devices = []
            for d in raw_list:
                mode = classify_mode(d.get("product_id"))
                if mode not in (DeviceMode.RECOVERY, DeviceMode.DFU):
                    # Normal and Unknown mode covered by usbmux; skip them.
                    continue
                devices.append(RawBootloaderDevice(
                    vendor_id=d["vendor_id"],
                    product_id=d.get("product_id"),
                    location_id=d.get("location_id"),
                    serial=d.get("serial"),
                    product_name=d.get("product_name"),
                ))
            return BootloaderDevices(
                status=SourceStatus(name="iokit", available=True),
                devices=devices,
            )
        except Exception as exc:
            _log.warning("error al listar dispositivos IOKit: %s", exc)
            return BootloaderDevices(
                status=SourceStatus(name="iokit", available=False),
                devices=[],
            )
