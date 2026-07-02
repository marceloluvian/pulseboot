# -*- coding: utf-8 -*-
"""ctypes structures for USB access via IOKit.

CFUUIDBytes: 16 raw bytes of a CFUUID, passed by value to QueryInterface.
IOUSBDevRequestTO: USB control request with timeouts.

Verified against macOS SDK headers (IOUSBLib.h / USB.h).
"""
from __future__ import annotations

import ctypes


class CFUUIDBytes(ctypes.Structure):
    """16 raw bytes of a CFUUID, passed by value to QueryInterface.

    Used when calling (*plugInInterface)->QueryInterface with the UUID of
    kIOUSBDeviceInterfaceID320 as the argument (passed by value, not by
    pointer). Confidence: HIGH — trivial layout of 16 x uint8.
    """

    _fields_ = [("byte{}".format(i), ctypes.c_uint8) for i in range(16)]


class IOUSBDevRequestTO(ctypes.Structure):
    """USB control request with timeouts (IOUSBDevRequestTO from IOKit/usb/USB.h).

    Field order taken from USB.h (macOS SDK, lines 726-737) and matched by
    libirecovery (iokit_usb_control_transfer). This is the timeout variant
    consumed by the DeviceRequestTO vtable method.

    Exact 64-bit layout without _pack_ (natural ABI alignment):
      offset  0: bmRequestType    (UInt8,  1 byte)
      offset  1: bRequest         (UInt8,  1 byte)
      offset  2: wValue           (UInt16, 2 bytes)
      offset  4: wIndex           (UInt16, 2 bytes)
      offset  6: wLength          (UInt16, 2 bytes)
      offset  8: pData            (void*,  8 bytes)
        -- the two UInt8 + three UInt16 fill offsets 0..7 exactly with no
           internal padding before pData. pData lands at offset 8.
      offset 16: wLenDone         (UInt32, 4 bytes)
      offset 20: noDataTimeout    (UInt32, 4 bytes)
      offset 24: completionTimeout (UInt32, 4 bytes)
      offset 28: [4 bytes of tail padding to align struct to 8 bytes]
      sizeof = 32 bytes

    Correction vs. the original comment: there is no "2 bytes of padding before
    pData"; the real padding is 4 bytes at the TAIL (offset 28->32). The byte
    layout does not change; only the original comment was inaccurate.
    No _pack_: ctypes replicates the compiler's default 64-bit alignment,
    which matches the ABI without pragma pack. Confidence: HIGH — field order
    and types verified against USB.h; sizeof=32 confirmed. Matches IOUSBLib.h
    (macOS SDK).
    """

    _fields_ = [
        ("bmRequestType",    ctypes.c_uint8),
        ("bRequest",         ctypes.c_uint8),
        ("wValue",           ctypes.c_uint16),
        ("wIndex",           ctypes.c_uint16),
        ("wLength",          ctypes.c_uint16),
        ("pData",            ctypes.c_void_p),
        ("wLenDone",         ctypes.c_uint32),
        ("noDataTimeout",    ctypes.c_uint32),
        ("completionTimeout", ctypes.c_uint32),
    ]
