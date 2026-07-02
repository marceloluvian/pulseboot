# -*- coding: utf-8 -*-
"""Pure domain rules for Pulseboot.

Side-effect-free functions that encapsulate classification, deduplication,
and device selection logic. Testable without hardware or adapters.

Does not import Application, Infrastructure, or Presentation layers.
"""
from __future__ import annotations

import re
from typing import Optional

from pulseboot.domain.constants import (
    DFU_PRODUCTS,
    NORMAL_PRODUCTS,
    PRODUCT_DFU,
    PRODUCT_PORT_DFU,
    PRODUCT_WTF,
    RECOVERY_PRODUCTS,
)
from pulseboot.domain.entities import (
    PhysicalDevice,
    RawBootloaderDevice,
    UsbConnection,
)
from pulseboot.domain.enums import (
    DeviceMode,
    DfuModelGroup,
    DfuVariant,
)
from pulseboot.domain.errors import (
    AmbiguousDeviceError,
    DeviceNotFoundError,
)

# Extracts the model number from an iOS device commercial name,
# e.g. "iPhone 15 Pro" -> 15, "iPhone 6s Plus" -> 6.
# No \b so it matches "6s" (the 's' follows the digit with no word boundary).
_IPHONE_NUM_RE = re.compile(r"^iPhone (\d+)")
# Exact pattern for iPhone 7 / 7 Plus: anchored so it does not match
# "iPhone 17 Pro" (whose numeric prefix also starts with "1").
_IPHONE_7_RE = re.compile(r"^iPhone 7\b")

# iPad classification patterns (Confidence MEDIUM, best-effort).
# Used in _ipad_dfu_group to distinguish models with and without a Home button.
_IPAD_PRO_12_FACE_ID_RE = re.compile(r"\b(3rd|4th|5th|6th|7th)\b")
# iPad Pro 12.9-inch with Face ID: from 3rd generation onward.
_IPAD_AIR_FACE_ID_RE = re.compile(r"\b(4th|5th|6th|7th)\b")
# iPad Air without Home button: from 4th generation onward.
_IPAD_MINI_FACE_ID_RE = re.compile(r"\b(6th|7th)\b")
# iPad mini without Home button: from 6th generation onward.
_IPAD_BASE_GEN_RE = re.compile(r"\b(\d+)(?:st|nd|rd|th)\b")
# Extracts the generation number from strings like "iPad (10th generation)".


def classify_mode(product_id: Optional[int]) -> DeviceMode:
    """Translates an Apple idProduct to the corresponding DeviceMode.

    All products in DFU_PRODUCTS (including 0x1228, UNCERTAIN) are
    classified as DeviceMode.DFU; the concrete variant is returned by
    classify_dfu_variant.

    Returns DeviceMode.UNKNOWN for None or unrecognized idProduct.
    """
    if product_id is None:
        return DeviceMode.UNKNOWN
    if product_id in RECOVERY_PRODUCTS:
        return DeviceMode.RECOVERY
    if product_id in DFU_PRODUCTS:
        return DeviceMode.DFU
    if product_id in NORMAL_PRODUCTS:
        return DeviceMode.NORMAL
    return DeviceMode.UNKNOWN


def classify_dfu_variant(product_id: Optional[int]) -> Optional[DfuVariant]:
    """Returns the DFU variant for an Apple idProduct.

    Only applies when product_id is one of the three recognized values:
      0x1227 -> DfuVariant.DFU
      0x1222 -> DfuVariant.WTF
      0xF014 -> DfuVariant.PORT_DFU

    Returns None for any other value (including 0x1228, which is UNCERTAIN
    and has no recognized variant, and any non-DFU product). The additive
    'dfu_variant' JSON field is null in those cases.
    """
    if product_id == PRODUCT_DFU:
        return DfuVariant.DFU
    if product_id == PRODUCT_WTF:
        return DfuVariant.WTF
    if product_id == PRODUCT_PORT_DFU:
        return DfuVariant.PORT_DFU
    return None


def select_usb_connection(
    connections: list[UsbConnection],
) -> Optional[UsbConnection]:
    """Given a group of connections for the SAME UDID, returns the USB one.

    WiFi-sync dedup rule: a physical device with both a USB and a Network
    connection is presented once using the USB connection. Returns None if
    no USB connection exists (caller decides the fallback).
    """
    for conn in connections:
        if conn.connection_type == "USB":
            return conn
    return None


def merge_device_sources(
    usbmux_connections: list[UsbConnection],
    iokit_devices: list[RawBootloaderDevice],
) -> list[PhysicalDevice]:
    """Merges what usbmux and IOKit report into a deduplicated list of
    physical devices.

    Rules:
    - usbmux dedup by UDID: groups all UsbConnection entries for the same
      UDID, picks the USB one with select_usb_connection, discards Network.
    - IOKit devices: only includes those in RECOVERY or DFU mode (NORMAL
      and UNKNOWN are covered by usbmux or are irrelevant). One
      PhysicalDevice is created per raw entry.
    - No cross-source dedup: usbmux covers Normal, IOKit covers Recovery/DFU;
      the modes do not overlap under normal conditions.

    This function is pure: it has no knowledge of source availability
    (that is handled by DetectDevicesUseCase with SourceStatus).
    """
    result: list[PhysicalDevice] = []

    # --- usbmux devices (Normal mode) ---
    # Group by UDID and pick the USB connection as canonical.
    by_udid: dict[str, list[UsbConnection]] = {}
    no_udid_conns: list[UsbConnection] = []

    for conn in usbmux_connections:
        if conn.udid:
            by_udid.setdefault(conn.udid, []).append(conn)
        else:
            no_udid_conns.append(conn)

    for udid, conns in by_udid.items():
        canonical = select_usb_connection(conns)
        if canonical is None:
            # No USB connection: fall back to the first available (Network).
            canonical = conns[0]
        result.append(PhysicalDevice(
            udid=udid,
            mode=DeviceMode.NORMAL,
            dfu_variant=None,
            product_id=canonical.product_id,
            location_id=canonical.location_id,
            device_id=canonical.device_id,
            connection_type=canonical.connection_type,
            source="usbmux",
            raw_connections=list(conns),
        ))

    # usbmux connections without UDID (unusual; included as Normal).
    for conn in no_udid_conns:
        result.append(PhysicalDevice(
            udid=None,
            mode=DeviceMode.NORMAL,
            dfu_variant=None,
            product_id=conn.product_id,
            location_id=conn.location_id,
            device_id=conn.device_id,
            connection_type=conn.connection_type,
            source="usbmux",
            raw_connections=[conn],
        ))

    # --- IOKit devices (Recovery / DFU) ---
    for raw in iokit_devices:
        mode = classify_mode(raw.product_id)
        if mode in (DeviceMode.NORMAL, DeviceMode.UNKNOWN):
            # Normal and Unknown are covered by usbmux or are irrelevant;
            # skip to avoid duplicating devices.
            continue
        dfu_variant = classify_dfu_variant(raw.product_id)
        result.append(PhysicalDevice(
            udid=raw.serial,
            mode=mode,
            dfu_variant=dfu_variant,
            product_id=raw.product_id,
            location_id=raw.location_id,
            device_id=None,
            connection_type=None,
            source="iokit",
            raw_connections=[],
        ))

    return result


def pick_device(
    devices: list[PhysicalDevice],
    udid: Optional[str] = None,
    want_modes: Optional[set[DeviceMode]] = None,
) -> PhysicalDevice:
    """Selects a device from the list according to the given criteria.

    Filters by mode (want_modes), then by UDID if specified. Returns the
    single remaining candidate. Raises a DomainError if no unique device
    can be determined (not found or ambiguous).
    """
    candidates: list[PhysicalDevice] = list(devices)

    if want_modes:
        candidates = [d for d in candidates if d.mode in want_modes]

    if udid:
        candidates = [
            d for d in candidates
            if (d.udid or "").lower() == udid.lower()
        ]
        if not candidates:
            raise DeviceNotFoundError(
                "no se encontró un dispositivo con UDID {}.".format(udid),
                message_key="error.device_not_found_by_udid",
                params={"udid": udid},
            )

    if not candidates:
        raise DeviceNotFoundError(
            "no hay dispositivos que cumplan el criterio.",
            message_key="error.device_not_found",
        )

    if len(candidates) > 1:
        raise AmbiguousDeviceError(
            "hay varios dispositivos; especifica el UDID para elegir uno.",
            message_key="error.ambiguous_device",
        )

    return candidates[0]


def _ipad_dfu_group(name: str) -> DfuModelGroup:
    """Classifies an iPad into its DFU button-sequence group.

    Confidence MEDIUM (best-effort). Classification based on commercial names
    from public Apple sources. NOT validated against iPad hardware.

    Rules (by commercial name):
      IPAD_FACE_ID — no Home button; DFU sequence: Vol+, Vol-, Top button:
        - iPad Pro 11-inch (all generations).
        - iPad Pro 12.9-inch (3rd gen onward).
        - iPad Air (4th gen onward).
        - iPad mini (6th gen onward).
        - iPad base (10th gen onward).
      IPAD_HOME_BUTTON — physical Home button; DFU sequence: Home + Top button:
        - Everything else (iPad, mini 1st-5th gen, Air 1st-3rd gen,
          Pro 9.7-inch/10.5-inch/12.9-inch 1st-2nd gen).
    """
    # iPad Pro 11-inch: all generations have Face ID (no Home button).
    if "iPad Pro (11" in name:
        return DfuModelGroup.IPAD_FACE_ID

    # iPad Pro 12.9-inch: Face ID from 3rd generation onward.
    if "iPad Pro (12.9" in name:
        if _IPAD_PRO_12_FACE_ID_RE.search(name):
            return DfuModelGroup.IPAD_FACE_ID
        return DfuModelGroup.IPAD_HOME_BUTTON

    # iPad Air: Face ID / side Touch ID from 4th generation onward.
    if name.startswith("iPad Air"):
        if _IPAD_AIR_FACE_ID_RE.search(name):
            return DfuModelGroup.IPAD_FACE_ID
        return DfuModelGroup.IPAD_HOME_BUTTON

    # iPad mini: no Home button from 6th generation onward.
    if name.startswith("iPad mini"):
        if _IPAD_MINI_FACE_ID_RE.search(name):
            return DfuModelGroup.IPAD_FACE_ID
        return DfuModelGroup.IPAD_HOME_BUTTON

    # iPad base (N generation): no Home button from 10th generation onward.
    if name.startswith("iPad ("):
        m = _IPAD_BASE_GEN_RE.search(name)
        if m and int(m.group(1)) >= 10:
            return DfuModelGroup.IPAD_FACE_ID
        return DfuModelGroup.IPAD_HOME_BUTTON

    # Older iPad Pro variants (9.7-inch, 10.5-inch) and unrecognized names:
    # conservative fallback -> Home button.
    return DfuModelGroup.IPAD_HOME_BUTTON


def group_for_dfu_guide(product_name: Optional[str]) -> DfuModelGroup:
    """Determines the device model group for the DFU button-sequence guide.

    Best-effort mapping based on the commercial name of the iOS/iPadOS device:

    iPhone:
      - iPhone 8 and later (Face ID, SE 2nd/3rd gen): IPHONE_8_AND_LATER.
      - iPhone 7 / 7 Plus: IPHONE_7.
      - iPhone 6s, 6, 5x, SE (1st gen) and earlier: IPHONE_6S_AND_EARLIER.

    iPad (Confidence MEDIUM; not validated against hardware):
      - No Home button: IPAD_FACE_ID.
      - Physical Home button: IPAD_HOME_BUTTON.
      See _ipad_dfu_group() for per-model rules.

    Returns IPHONE_8_AND_LATER if product_name is None or the model is
    not recognized (most common group on current hardware).
    """
    if not product_name:
        return DfuModelGroup.IPHONE_8_AND_LATER

    name = product_name.strip()

    # --- iPad family (checked before iPhone to avoid false matches) ---
    if name.startswith("iPad"):
        return _ipad_dfu_group(name)

    # --- iPhone family ---

    # iPhone 7 / 7 Plus: no physical Home button, but no Face ID either.
    # Pattern is anchored at the start to avoid matching "iPhone 17".
    if _IPHONE_7_RE.match(name):
        return DfuModelGroup.IPHONE_7

    # Extract model number (e.g. "iPhone 6s Plus" -> 6, "iPhone 15" -> 15).
    m = _IPHONE_NUM_RE.match(name)
    if m:
        num = int(m.group(1))
        if num <= 6:
            return DfuModelGroup.IPHONE_6S_AND_EARLIER
        # 8 and above -> IPHONE_8_AND_LATER (7 was already matched above).

    # iPhone SE without an explicit number. 2nd and 3rd generations are named
    # "iPhone SE (2nd generation)" / "iPhone SE (3rd generation)". The 1st
    # appears as "iPhone SE" or "iPhone SE (1st generation)".
    if "SE" in name and not any(x in name for x in ("2nd", "3rd", "(2", "(3")):
        return DfuModelGroup.IPHONE_6S_AND_EARLIER

    return DfuModelGroup.IPHONE_8_AND_LATER
