# -*- coding: utf-8 -*-
"""IOKit/CoreFoundation hardware constants for USB control of iOS devices.

WARNING: this is the most fragile file in the entire implementation. Vtable
indices, CFUUID bytes, and the IOUSBDevRequestTO layout are verified against
primary sources (macOS SDK IOUSBLib.h / USB.h / IOCFPlugIn.h / CFPlugInCOM.h).
A wrong value may corrupt memory or cause IOKit to return invalid handles
without an observable error.

All values verified against SDK Command Line Tools MacOSX26.5.sdk
(CLTools_Executables 26.6.0.0.1781586589). Headers read:
  - IOKit.framework/Headers/usb/IOUSBLib.h (IOUSBDeviceStruct320, UUIDs)
  - IOKit.framework/Headers/usb/USB.h (IOUSBDevRequestTO)
  - IOKit.framework/Headers/IOCFPlugIn.h (kIOCFPlugInInterfaceID)
  - CoreFoundation.framework/Headers/CFPlugInCOM.h (IUNKNOWN_C_GUTS)

Confidence: HIGH against SDK headers; definitive validation requires hardware.
These constants are isolated here and are the first place to check if a
control transfer fails with an unexpected code.
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# CoreFoundation constants
# ---------------------------------------------------------------------------
# kCFStringEncodingUTF8 = 0x08000100
# Source: CoreFoundation/CFString.h, enum CFStringBuiltInEncodings.
# Confidence: HIGH. Passed to CFStringCreateWithCString.
_KCFENC_UTF8: int = 0x08000100

# kCFNumberSInt64Type = 4
# Source: CoreFoundation/CFNumber.h, enum CFNumberType.
# Confidence: HIGH. Passed to CFNumberGetValue.
_KCFNUM_SINT64: int = 4

# KERN_SUCCESS = 0
# Source: mach/kern_return.h. IOKit success return value.
# Confidence: HIGH.
_KERN_SUCCESS: int = 0

# ---------------------------------------------------------------------------
# Control transfer timeout
# ---------------------------------------------------------------------------
# USB_TIMEOUT = 10000 ms
# Source: libirecovery/src/libirecovery.c, constant USB_TIMEOUT.
# Confidence: HIGH.
_USB_TIMEOUT_MS: int = 10000

# ---------------------------------------------------------------------------
# IOKit CFUUIDs (16 bytes each)
# ---------------------------------------------------------------------------
# Passed by value (not by pointer) to QueryInterface and
# IOCreatePlugInInterfaceForService.
#
# All bytes verified against IOUSBLib.h and IOCFPlugIn.h (macOS SDK).
# Confidence: HIGH against SDK headers; ABI pass-by-value on arm64
# (small-struct ABI) is MEDIUM and requires hardware validation.
#
# _UUID_PLUGIN = kIOCFPlugInInterfaceID (IOCFPlugIn.h, lines 40-42).
# Third argument (interfaceType) of IOCreatePlugInInterfaceForService.
_UUID_PLUGIN: tuple = (
    0xC2, 0x44, 0xE8, 0x58, 0x10, 0x9C, 0x11, 0xD4,
    0x91, 0xD4, 0x00, 0x50, 0xE4, 0xC6, 0x42, 0x6F,
)

# _UUID_USB_DEVICE_USERCLIENT = kIOUSBDeviceUserClientTypeID (IOUSBLib.h).
# Second argument (pluginType) of IOCreatePlugInInterfaceForService.
_UUID_USB_DEVICE_USERCLIENT: tuple = (
    0x9D, 0xC7, 0xB7, 0x80, 0x9E, 0xC0, 0x11, 0xD4,
    0xA5, 0x4F, 0x00, 0x0A, 0x27, 0x05, 0x28, 0x61,
)

# _UUID_USB_DEVICE_INTERFACE_320 = kIOUSBDeviceInterfaceID320 (IOUSBLib.h).
# Used in QueryInterface to obtain the IOUSBDeviceInterface320** for the device.
_UUID_USB_DEVICE_INTERFACE_320: tuple = (
    0x01, 0xA2, 0xD0, 0xE9, 0x42, 0xF6, 0x4A, 0x87,
    0x8B, 0x8B, 0x77, 0x05, 0x7C, 0x8C, 0xE0, 0xCE,
)

# ---------------------------------------------------------------------------
# IOUSBDeviceInterface320 vtable indices
# ---------------------------------------------------------------------------
# Struct IOUSBDeviceStruct320 in IOUSBLib.h (macOS SDK).
#
# Slots 0..3 belong to IUnknown (IUNKNOWN_C_GUTS, CFPlugInCOM.h lines 82-88):
#   [0] _reserved   [1] QueryInterface   [2] AddRef   [3] Release
# Methods from each interface version (100/182/187/.../320) are appended at
# the end, so these indices do NOT shift between versions of the interface.
#
# All indices verified one-by-one against IOUSBDeviceStruct320 in IOUSBLib.h
# (macOS SDK). Confidence: HIGH against SDK header; definitive validation
# requires hardware.
_IDX_QUERY_INTERFACE: int = 1        # IUnknown::QueryInterface    [1]
_IDX_RELEASE: int = 3                # IUnknown::Release           [3]
_IDX_USB_DEVICE_OPEN: int = 8        # USBDeviceOpen               [8]  (base)
_IDX_USB_DEVICE_CLOSE: int = 9       # USBDeviceClose              [9]  (base)
_IDX_SET_CONFIGURATION: int = 23     # SetConfiguration            [23] (base)
# _IDX_DEVICE_REQUEST [26]: documented but NOT USED in iboot.py.
# Included for vtable completeness. iboot.py uses DeviceRequestTO (index 30)
# because it includes a timeout; a control transfer without timeout may block
# indefinitely if the device stops responding.
_IDX_DEVICE_REQUEST: int = 26        # DeviceRequest               [26] (base, no timeout; see note above)
_IDX_USB_DEVICE_OPEN_SEIZE: int = 29 # USBDeviceOpenSeize          [29] (from v182)
_IDX_DEVICE_REQUEST_TO: int = 30     # DeviceRequestTO             [30] (from v182, with timeout)
