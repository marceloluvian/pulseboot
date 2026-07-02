# -*- coding: utf-8 -*-
"""Domain entities and value objects for Pulseboot.

Only imports from the stdlib (dataclasses, typing) and other domain modules
(enums). Does not import Application, Infrastructure, or Presentation.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from pulseboot.domain.enums import DeviceMode, DfuVariant


@dataclass(frozen=True)
class UsbConnection:
    """A connection record known to usbmux for a single device.

    Can be USB or Network (WiFi-sync). The same physical device may
    appear as two UsbConnection entries with the same UDID (one USB
    and one Network); the dedup rule collapses them into one PhysicalDevice.
    """

    device_id: int
    # Ephemeral ID assigned by usbmux; changes between connections.

    udid: str
    # Physical device serial/UDID (Properties.SerialNumber from usbmux ListDevices).

    product_id: Optional[int]
    # USB idProduct; None for Network connections.

    location_id: Optional[int]
    # USB locationID; None for Network connections.

    connection_type: str
    # "USB" or "Network" (literal from usbmux).


@dataclass(frozen=True)
class RawBootloaderDevice:
    """Raw data read from the IORegistry for a device in Recovery or DFU mode.

    Reflects the properties IOKit exposes on the IOUSBHostDevice /
    IOUSBDevice of the bootloader-mode device. No field carries domain
    semantics yet; classification happens in rules.py.
    """

    vendor_id: int
    product_id: Optional[int]
    location_id: Optional[int]

    serial: Optional[str]
    # USB iSerial ('USB Serial Number' in the IORegistry). In Recovery/DFU
    # mode this may contain iBoot key-value pairs (CPID, ECID, etc.)
    # or be None if the device does not expose it.

    product_name: Optional[str]
    # 'USB Product Name' from the IORegistry (USB class name, not the
    # commercial model name). Not to be confused with PhysicalDevice.product_name.


@dataclass
class PhysicalDevice:
    """Represents a single physical Apple device, regardless of how many
    active connections it has in usbmux.

    Identity: the UDID (falls back to location_id when udid is None).
    The WiFi-sync duplication (usbmux reports the same device as two
    entries: USB and Network) is resolved in merge_device_sources: one
    PhysicalDevice per UDID with the USB connection as canonical.

    SEMANTICS of udid/serial:
      - Normal (source='usbmux'): udid = SerialNumber from usbmux (real UDID).
      - Recovery/DFU (source='iokit'): udid = IOKit iSerial, which MAY be
        None (DFU may not expose a serial, or may expose iBoot key-value pairs).
      - The JSON field 'serial' is NOT a separate attribute: the formatter
        projects it from udid (serial == udid), preserving the contract.
        There is no 'serial' attribute here to avoid a second source of truth.

    The product_type and product_name fields are populated on demand by
    DescribeDeviceUseCase; after DetectDevicesUseCase both are None.
    """

    udid: Optional[str]
    mode: DeviceMode
    dfu_variant: Optional[DfuVariant]
    # Only meaningful when mode == DFU; None in other modes or when the variant
    # is not recognized (e.g. idProduct 0x1228, UNCERTAIN).

    product_id: Optional[int]
    location_id: Optional[int]
    device_id: Optional[int]
    # usbmux DeviceID; None for Recovery/DFU devices (IOKit source).

    connection_type: Optional[str]
    # "USB" or "Network" when sourced from usbmux; None when sourced from IOKit.

    source: str
    # "usbmux" | "iokit"

    raw_connections: list
    # list[UsbConnection]; original usbmux connections for diagnostics and
    # dedup. Empty for IOKit-sourced devices.

    # Additive product fields. Populated by DescribeDeviceUseCase on demand,
    # NOT during detection.
    product_type: Optional[str] = None
    # ProductType from lockdown (e.g. "iPhone15,2"); None in Recovery/DFU
    # or when the query fails.

    product_name: Optional[str] = None
    # Commercial name resolved from product_names.py (e.g. "iPhone 15 Pro");
    # None if product_type is None or not in the table.

    paired: Optional[bool] = None
    # Whether a pair record exists in usbmuxd for this device.
    # True  = pair record found (does NOT guarantee active trust).
    # False = no pair record in usbmuxd.
    # None  = not applicable (Recovery/DFU, no UDID, or not yet queried).
    # Populated on demand by CheckPairingUseCase (not in DetectDevices).


@dataclass(frozen=True)
class SourceStatus:
    """Availability of a detection source (usbmux or IOKit) after a query.

    Distinguishes 'no devices found' (available=True, empty list) from
    'source did not respond' (available=False). The detail field carries
    an actionable message; it is filled by the Application layer (never by
    the Infrastructure adapter).
    """

    name: str
    # "usbmux" | "iokit"

    available: bool

    detail: Optional[str] = None
    # Actionable message to display in TUI/stderr when available=False.
    # Not included in the JSON output.


@dataclass(frozen=True)
class UsbmuxConnections:
    """Result of querying usbmux: the connections plus the source status.

    If usbmuxd did not respond, status.available is False and connections is [].
    """

    status: SourceStatus
    connections: list
    # list[UsbConnection]


@dataclass(frozen=True)
class BootloaderDevices:
    """Result of querying IOKit: bootloader-mode devices plus the source status.

    If IOKit is not available, status.available is False and devices is [].
    """

    status: SourceStatus
    devices: list
    # list[RawBootloaderDevice]


@dataclass(frozen=True)
class DetectionResult:
    """Output of DetectDevicesUseCase: the deduplicated device list plus
    the status of each queried source.

    Presentation uses 'sources' to distinguish a downed source from a
    legitimately empty device list.
    """

    devices: list
    # list[PhysicalDevice]

    sources: list
    # list[SourceStatus]


@dataclass(frozen=True)
class DeviceDiagnostics:
    """Read-only diagnostics value object for a device.

    Carries raw parsed values; Presentation formats them for display.
    None means the value was not obtained (unavailable, wrong type, or
    hardware-pending). Confidence breakdown:

    Confidence HIGH (no session required):
        product_version, device_class, unique_device_id.
    Confidence MEDIUM (best-effort; attempted without session, degrades to None):
        product_type, build_version, hardware_model, serial_number.
    UNCERTAIN/best-effort (no session; via GetValue without StartSession+TLS;
        not verified against hardware; degrades to None if lockdownd does not
        expose the value without a session):
        ecid (UniqueChipID integer -> "0x%X"), activation_state.
    UNCERTAIN/best-effort with session (attempted over StartSession+TLS with
        the usbmuxd pair record, via GetValue with a Domain field; the Domain
        mechanism and domains are not verified against primary sources or
        hardware; degrades to None when there is no pair record, the TLS
        handshake fails, or the device rejects the domain):
        battery_level, is_charging, storage_used_bytes, storage_total_bytes.

    Immutable (frozen=True): produced by the adapter, consumed by Presentation.
    Does not carry business logic.
    """

    # -- Confidence HIGH (no session required) ---------------------------------
    product_version: Optional[str] = None
    # ProductVersion: iOS version (e.g. "18.5").

    device_class: Optional[str] = None
    # DeviceClass: device class (e.g. "iPhone", "iPad").

    unique_device_id: Optional[str] = None
    # UniqueDeviceID: device UDID as reported by lockdownd.

    # -- Confidence MEDIUM (best-effort; degrades to None) --------------------
    product_type: Optional[str] = None
    # ProductType: Apple model identifier (e.g. "iPhone15,2").

    build_version: Optional[str] = None
    # BuildVersion: iOS build string (e.g. "22F82").

    hardware_model: Optional[str] = None
    # HardwareModel: hardware identifier (e.g. "D74AP").

    serial_number: Optional[str] = None
    # SerialNumber as printed on the device packaging.

    # -- UNCERTAIN (best-effort, session) ---------------------------------------
    # Attempted over a lockdown session (StartSession + TLS with the usbmuxd
    # pair record) via GetValue with a Domain field. The Domain mechanism and
    # the battery/disk-usage domains are not verified against primary sources
    # or hardware. None when the session cannot be established or the device
    # does not expose the value.
    battery_level: Optional[int] = None
    # BatteryCurrentCapacity as integer percentage (0-100). UNCERTAIN/best-effort.

    is_charging: Optional[bool] = None
    # True when BatteryIsCharging is True; False when not; None when unknown.

    storage_used_bytes: Optional[int] = None
    # TotalDiskCapacity - TotalDataAvailable in bytes. None when unavailable
    # or when available bytes are inconsistent with total bytes.

    storage_total_bytes: Optional[int] = None
    # TotalDiskCapacity in bytes. None when unavailable or unusable.

    # -- UNCERTAIN (best-effort, no session) ----------------------------------
    # Attempted via GetValue without StartSession+TLS (ideviceinfo mechanism).
    # Not verified against hardware. May be None if lockdownd does not expose
    # the value without a session, or if behavior varies across iOS versions.
    ecid: Optional[str] = None
    # UniqueChipID (integer) formatted as "0x%X". UNCERTAIN/best-effort.

    activation_state: Optional[str] = None
    # ActivationState (string, e.g. "Activated"). UNCERTAIN/best-effort.


@dataclass(frozen=True)
class PairRecord:
    """Host-device pairing credentials required for a lockdown+TLS session.

    The pair record is read from usbmuxd (ReadPairRecord) without root access.
    The host_certificate and host_private_key fields are written to temporary
    files with mode 600 during the TLS handshake and deleted in the finally block.
    """

    host_id: str
    # HostID from the pair record (host UUID).

    system_buid: Optional[str]
    # Host SystemBUID; required by StartSession if present.

    host_certificate: bytes
    # HostCertificate PEM; presented to the device during the TLS handshake.

    host_private_key: bytes
    # HostPrivateKey PEM; private key paired with host_certificate.
