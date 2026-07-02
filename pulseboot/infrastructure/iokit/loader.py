# -*- coding: utf-8 -*-
"""IOKit and CoreFoundation framework loader via ctypes.

IOKitLoader loads both frameworks once and declares all argtypes/restype
signatures for the functions used in detection and control transfers. It also
provides CoreFoundation helpers (CFString, CFNumber, IOKit registry properties)
so that IOKitDetector and IOKitIBoot can share them without repeating
declarations.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import logging

from pulseboot.infrastructure.errors import FrameworkUnavailableError
from pulseboot.infrastructure.iokit.constants import (
    _KCFENC_UTF8,
    _KCFNUM_SINT64,
    _KERN_SUCCESS,
)
from pulseboot.infrastructure.iokit.structs import CFUUIDBytes

_log = logging.getLogger(__name__)


class IOKitLoader:
    """Load IOKit and CoreFoundation and declare C function prototypes.

    Provides CoreFoundation helpers as methods so that IOKitDetector and
    IOKitIBoot can share them without duplicating code. If the frameworks
    cannot be loaded, available=False and the helpers must not be used.

    A single instance should be created and passed to both IOKitDetector and
    IOKitIBoot to avoid loading the frameworks twice.
    """

    def __init__(self) -> None:
        """Load frameworks; sets available based on the outcome."""
        self.available: bool = False
        self.iokit: ctypes.CDLL | None = None
        self.cf: ctypes.CDLL | None = None
        try:
            self._load_frameworks()
            self.available = True
        except Exception as exc:
            # Without frameworks there is no IOKit detection or control
            # transfers; the rest of the tool (usbmux/lockdown) keeps working.
            _log.warning("IOKit/CoreFoundation no disponibles: %s", exc)
            self.available = False

    # -- framework loading and prototype declarations ----------------------

    def _load_frameworks(self) -> None:
        """Load libraries and declare C function prototypes."""
        iokit_path = ctypes.util.find_library("IOKit")
        cf_path = ctypes.util.find_library("CoreFoundation")
        if not iokit_path or not cf_path:
            raise FrameworkUnavailableError(
                "no se encontraron IOKit/CoreFoundation."
            )

        self.iokit = ctypes.CDLL(iokit_path)
        self.cf = ctypes.CDLL(cf_path)

        cf = self.cf
        iokit = self.iokit

        cf.CFStringCreateWithCString.restype = ctypes.c_void_p
        cf.CFStringCreateWithCString.argtypes = [
            ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32,
        ]

        cf.CFStringGetCString.restype = ctypes.c_bool
        cf.CFStringGetCString.argtypes = [
            ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint32,
        ]

        cf.CFNumberGetValue.restype = ctypes.c_bool
        cf.CFNumberGetValue.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p,
        ]

        cf.CFGetTypeID.restype = ctypes.c_ulong
        cf.CFGetTypeID.argtypes = [ctypes.c_void_p]
        cf.CFNumberGetTypeID.restype = ctypes.c_ulong
        cf.CFNumberGetTypeID.argtypes = []
        cf.CFStringGetTypeID.restype = ctypes.c_ulong
        cf.CFStringGetTypeID.argtypes = []

        cf.CFRelease.restype = None
        cf.CFRelease.argtypes = [ctypes.c_void_p]

        cf.CFUUIDGetConstantUUIDWithBytes.restype = ctypes.c_void_p
        cf.CFUUIDGetConstantUUIDWithBytes.argtypes = (
            [ctypes.c_void_p] + [ctypes.c_uint8] * 16
        )
        cf.CFUUIDGetUUIDBytes.restype = CFUUIDBytes
        cf.CFUUIDGetUUIDBytes.argtypes = [ctypes.c_void_p]

        iokit.IOServiceMatching.restype = ctypes.c_void_p
        iokit.IOServiceMatching.argtypes = [ctypes.c_char_p]

        iokit.IOServiceGetMatchingServices.restype = ctypes.c_int
        iokit.IOServiceGetMatchingServices.argtypes = [
            ctypes.c_uint, ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint),
        ]

        iokit.IOIteratorNext.restype = ctypes.c_uint
        iokit.IOIteratorNext.argtypes = [ctypes.c_uint]

        iokit.IOObjectRelease.restype = ctypes.c_int
        iokit.IOObjectRelease.argtypes = [ctypes.c_uint]

        # IORegistryEntrySearchCFProperty is used instead of
        # IORegistryEntryCreateCFProperty because it searches the parent node
        # when the property is absent from the node itself. This is more robust
        # on modern macOS where idVendor/idProduct may live at a higher level in
        # the IOKit registry hierarchy.
        iokit.IORegistryEntrySearchCFProperty.restype = ctypes.c_void_p
        iokit.IORegistryEntrySearchCFProperty.argtypes = [
            ctypes.c_uint, ctypes.c_char_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_uint32,
        ]

        # For control transfers to iBoot (best-effort experimental).
        iokit.IOCreatePlugInInterfaceForService.restype = ctypes.c_int
        iokit.IOCreatePlugInInterfaceForService.argtypes = [
            ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_int32),
        ]
        iokit.IODestroyPlugInInterface.restype = ctypes.c_int
        iokit.IODestroyPlugInInterface.argtypes = [ctypes.c_void_p]

    # -- CoreFoundation helpers -------------------------------------------

    def cfstr(self, text: str) -> ctypes.c_void_p:
        """Create a CFString from a Python str (caller must release it)."""
        return self.cf.CFStringCreateWithCString(
            None, text.encode("utf-8"), _KCFENC_UTF8
        )

    def cf_to_int(self, cf_value) -> int | None:
        """Convert a CFNumber to a Python int; None if not a number."""
        if not cf_value:
            return None
        if self.cf.CFGetTypeID(cf_value) != self.cf.CFNumberGetTypeID():
            return None
        out = ctypes.c_int64(0)
        if self.cf.CFNumberGetValue(cf_value, _KCFNUM_SINT64,
                                    ctypes.byref(out)):
            return int(out.value)
        return None

    def cf_to_str(self, cf_value) -> str | None:
        """Convert a CFString to a Python str; None if not a string."""
        if not cf_value:
            return None
        if self.cf.CFGetTypeID(cf_value) != self.cf.CFStringGetTypeID():
            return None
        buf = ctypes.create_string_buffer(512)
        if self.cf.CFStringGetCString(cf_value, buf, len(buf), _KCFENC_UTF8):
            return buf.value.decode("utf-8", errors="replace")
        return None

    def read_int_prop(self, entry: int, key: str) -> int | None:
        """Read a numeric IOKit registry property for entry.

        Uses IORegistryEntrySearchCFProperty (instead of
        IORegistryEntryCreateCFProperty) so that the property is found even
        when it lives on a parent node, which is common on modern macOS.
        """
        cfkey = self.cfstr(key)
        try:
            val = self.iokit.IORegistryEntrySearchCFProperty(
                entry, b"IOService", cfkey, None, 0
            )
            result = self.cf_to_int(val)
            if val:
                self.cf.CFRelease(val)
            return result
        finally:
            if cfkey:
                self.cf.CFRelease(cfkey)

    def read_str_prop(self, entry: int, key: str) -> str | None:
        """Read a string IOKit registry property for entry.

        Uses IORegistryEntrySearchCFProperty for the same reason as
        read_int_prop: finds the property on a parent node when not present
        on the entry itself.
        """
        cfkey = self.cfstr(key)
        try:
            val = self.iokit.IORegistryEntrySearchCFProperty(
                entry, b"IOService", cfkey, None, 0
            )
            result = self.cf_to_str(val)
            if val:
                self.cf.CFRelease(val)
            return result
        finally:
            if cfkey:
                self.cf.CFRelease(cfkey)

    def iter_matching(self, class_name: bytes):
        """Iterate IOKit services matching the given class name.

        Yields io_object_t (int); the caller is responsible for releasing
        each one with IOObjectRelease.
        """
        matching = self.iokit.IOServiceMatching(class_name)
        if not matching:
            return
        it = ctypes.c_uint(0)
        # IOServiceGetMatchingServices consumes the matching reference.
        kr = self.iokit.IOServiceGetMatchingServices(
            0, matching, ctypes.byref(it)
        )
        if kr != _KERN_SUCCESS:
            return
        try:
            while True:
                entry = self.iokit.IOIteratorNext(it.value)
                if not entry:
                    break
                yield entry
        finally:
            self.iokit.IOObjectRelease(it.value)
