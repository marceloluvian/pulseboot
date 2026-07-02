# -*- coding: utf-8 -*-
"""Application-layer ports (interfaces).

Seven ports declared as typing.Protocol with @runtime_checkable.
Infrastructure implements them via structural subtyping (no explicit inheritance).
Application depends only on these protocols; it never imports Infrastructure.

Dependency rule:
  Domain <- Application <- Infrastructure/Presentation
  Application defines the ports; Infrastructure implements them.
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from pulseboot.domain.entities import (
    BootloaderDevices,
    DeviceDiagnostics,
    PairRecord,
    UsbmuxConnections,
)


@runtime_checkable
class UsbmuxPort(Protocol):
    """Port to usbmuxd. Provides Normal-mode devices and pair records."""

    def list_connections(self) -> UsbmuxConnections:
        """List all active usbmuxd connections (USB and Network) with source status.

        Returns UsbmuxConnections with connections=[] and status.available=False
        when usbmuxd is not reachable (indistinguishable from a legitimate empty
        list, which also returns connections=[] with status.available=True).
        Never raises: the adapter collapses InfrastructureError to
        status.available=False.
        """
        ...

    def read_pair_record(self, udid: str) -> PairRecord | None:
        """Read the pair record for the given UDID from usbmuxd.

        Returns None if no pairing record exists. Never raises: infrastructure
        errors are caught internally and None is returned.
        """
        ...

    def open_lockdown_tunnel(self, device_id: int) -> object:
        """Open a usbmux tunnel to the lockdownd port and return the raw socket.

        The socket is ready to speak the lockdown protocol (4-byte BE framing +
        plist XML). The caller is responsible for closing it.
        Raises InfrastructureError if usbmuxd rejects the connection; the adapter
        or use case translates it to an ApplicationError.
        """
        ...


@runtime_checkable
class IBootSource(Protocol):
    """Port for enumerating bootloader (Recovery/DFU) devices via IOKit."""

    def list_bootloader_devices(self) -> BootloaderDevices:
        """Return Apple devices in Recovery/DFU detected by IOKit, with source status.

        Returns BootloaderDevices with devices=[] and status.available=False when
        IOKit is not available. Never raises: the adapter collapses
        FrameworkUnavailableError or InfrastructureError to status.available=False.
        """
        ...


@runtime_checkable
class RecoveryGateway(Protocol):
    """Port for instructing a Normal-mode iOS device to enter recovery.

    The tunnel is opened beforehand by UsbmuxPort.open_lockdown_tunnel to keep
    responsibilities separate: this port only speaks lockdown.
    """

    def enter_recovery(self, tunnel_socket: object, pair_record: PairRecord) -> None:
        """Speak the lockdown protocol over tunnel_socket and send EnterRecovery.

        Handles the SessionInactive -> StartSession+TLS -> retry flow.
        Raises ApplicationError on failure:
          - DeviceNotTrustedError if lockdownd rejects the HostID.
          - TlsHandshakeError if the TLS handshake fails.
          - EnterRecoveryError if lockdownd rejects EnterRecovery.
        """
        ...


@runtime_checkable
class DeviceInfoGateway(Protocol):
    """Read-only port for reading public lockdownd properties.

    Separate from RecoveryGateway because this port ONLY reads and does not
    trigger reboots or require pairing/TLS. LockdownAdapter implements both ports.
    """

    def get_product_type(self, udid: str) -> str | None:
        """Return the ProductType (e.g. "iPhone15,2") for a Normal-mode device.

        Reads the value from lockdownd via GetValue WITHOUT session/TLS/pairing.
        Never raises: on any failure (usbmuxd down, lockdownd rejection, GetValue
        unsupported) returns None. Missing ProductType is modeled as data (None),
        not as an error; this is best-effort with medium confidence.
        """
        ...

    def get_diagnostics(self, udid: str) -> DeviceDiagnostics | None:
        """Read several public lockdownd keys and return a DeviceDiagnostics.

        Honest confidence tiers:
          - HIGH (verified without session): ProductVersion, DeviceClass, UniqueDeviceID.
          - MEDIUM (best-effort, degrades to None): ProductType, BuildVersion,
            HardwareModel, SerialNumber.
          - UNCERTAIN without session (best-effort, may be None): ecid,
            activation_state -- attempted via plain GetValue; not verified
            against primary sources.
          - UNCERTAIN with session (best-effort, may be None): battery,
            storage -- attempted over StartSession+TLS with the pair record;
            domains not verified against primary sources or hardware; degrade
            to None if pairing, the TLS handshake, or the domain read fails.
        Never raises: any failure returns None. Per-key failures degrade that key
        to None without aborting the rest.
        """
        ...


@runtime_checkable
class IBootGateway(Protocol):
    """Port for sending text commands to the iBoot of a Recovery-mode device.

    Only applicable to Recovery mode; a device in DFU does not accept iBoot
    text commands.
    """

    def send_commands(
        self,
        location_id: int | None,
        product_ids: frozenset[int],
        commands: list[str],
    ) -> None:
        """Locate the device by product_id in the IOKit registry, open it with
        the COM plugin, and send each command as a 0x40 control transfer.

        The last command (typically "reboot") has error tolerance because the
        device closes the USB bus before the response arrives.
        Raises ApplicationError:
          - IoctlUnavailableError if IOKit is not available.
          - UsbTransferError if a control transfer fails.
          - RecoveryCommandError for other infrastructure failures.
        """
        ...


@runtime_checkable
class UsbEnumerator(Protocol):
    """Port for low-level USB enumeration operations.

    Used by ExitRecoveryUseCase (DFU best-effort path) and ForgetDeviceUseCase.
    """

    def reenumerate(self, location_id: int) -> bool:
        """Attempt to force USB re-enumeration of the device at the given locationID
        via IOKit USBDeviceReEnumerate.

        Best-effort: returns False if not applicable, if IOKit is unavailable,
        or if the attempt fails. Never raises.
        Returning True only means the attempt was EMITTED at the USB level, not
        that the device changed mode.
        """
        ...


@runtime_checkable
class ClipboardPort(Protocol):
    """Port for writing text to the system clipboard."""

    def write_text(self, text: str) -> bool:
        """Write text to the system clipboard.

        Best-effort: returns True when the text was stored, False on any
        failure (framework unavailable, headless session without a window
        server, runtime error). Never raises: the adapter degrades every
        failure to False.
        """
        ...
