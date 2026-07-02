# -*- coding: utf-8 -*-
"""macOS system clipboard adapter via the Objective-C runtime (ctypes).

MacClipboard implements ClipboardPort by messaging NSPasteboard through
libobjc (objc_getClass / sel_registerName / objc_msgSend). No external
binaries (pbcopy) and no third-party packages: only ctypes over system
frameworks, same policy as the IOKit layer.

Best-effort with honest uncertainty: NSPasteboard belongs to AppKit and
may be unavailable or non-functional in headless sessions (SSH without a
window server, CI). Every failure path degrades to False; this adapter
NEVER raises. Real validation requires a GUI session and is manual (see
tests/infrastructure/test_clipboard_adapter.py).
"""
from __future__ import annotations

import ctypes
import ctypes.util
import logging

_log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Fragile Objective-C runtime details (single point of adjustment).
# Class and selector names sent through the runtime as C strings. A typo
# here does not corrupt memory: objc_getClass returns NULL and the adapter
# degrades to False before any message is sent.
# ---------------------------------------------------------------------------
_CLS_NSPASTEBOARD: bytes = b"NSPasteboard"
_CLS_NSSTRING: bytes = b"NSString"
_SEL_GENERAL_PASTEBOARD: bytes = b"generalPasteboard"
_SEL_CLEAR_CONTENTS: bytes = b"clearContents"
_SEL_SET_STRING_FOR_TYPE: bytes = b"setString:forType:"
_SEL_STRING_WITH_UTF8: bytes = b"stringWithUTF8String:"

# Pasteboard type UTI for plain UTF-8 text. Same value as the AppKit
# constant NSPasteboardTypeString on macOS 10.6+; spelled out here to
# avoid dereferencing the exported NSString constant through ctypes.
_TYPE_UTF8_PLAIN_TEXT: bytes = b"public.utf8-plain-text"


class MacClipboard:
    """Write text to the macOS general pasteboard (implements ClipboardPort).

    Loads libobjc and AppKit once at construction time; if either fails to
    load, available=False and write_text always returns False. All messaging
    goes through objc_msgSend cast to exact per-call prototypes, which is
    required for correctness on arm64 (variadic misuse breaks the ABI).
    """

    def __init__(self) -> None:
        """Loads the runtime; sets available based on the outcome."""
        self.available: bool = False
        self._objc: ctypes.CDLL | None = None
        try:
            self._load_runtime()
            self.available = True
        except Exception as exc:
            # Without libobjc/AppKit there is no clipboard; the rest of the
            # tool keeps working and the copy action reports failure.
            _log.debug("portapapeles: runtime ObjC no disponible: %s", exc)
            self.available = False

    # -- runtime loading ----------------------------------------------------

    def _load_runtime(self) -> None:
        """Loads libobjc and AppKit and declares the messaging primitives."""
        objc_path = ctypes.util.find_library("objc")
        appkit_path = ctypes.util.find_library("AppKit")
        if not objc_path or not appkit_path:
            raise OSError("no se encontraron libobjc/AppKit")

        objc = ctypes.CDLL(objc_path)
        # Loading AppKit registers the NSPasteboard class with the runtime
        # (Foundation is pulled in as a dependency). The handle itself is
        # not needed afterwards.
        ctypes.CDLL(appkit_path)

        objc.objc_getClass.restype = ctypes.c_void_p
        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]
        # Autorelease pool so the NSStrings created below do not leak.
        objc.objc_autoreleasePoolPush.restype = ctypes.c_void_p
        objc.objc_autoreleasePoolPush.argtypes = []
        objc.objc_autoreleasePoolPop.restype = None
        objc.objc_autoreleasePoolPop.argtypes = [ctypes.c_void_p]

        self._objc = objc

    def _msg_send(self, restype: object, argtypes: list) -> object:
        """Casts objc_msgSend to an exact prototype for one call shape.

        objc_msgSend must be invoked with the precise C signature of the
        method it dispatches; declaring it once as variadic is undefined
        behavior on arm64. Each call site therefore builds its own cast.
        """
        prototype = ctypes.CFUNCTYPE(restype, *argtypes)
        address = ctypes.cast(self._objc.objc_msgSend, ctypes.c_void_p).value
        return prototype(address)

    # -- ClipboardPort ------------------------------------------------------

    def write_text(self, text: str) -> bool:
        """Writes text to the general pasteboard (implements ClipboardPort).

        Best-effort: returns False if the runtime is unavailable, the
        pasteboard cannot be obtained (headless session), or AppKit rejects
        the write. Never raises. The clipboard content is not logged.
        """
        if not self.available or self._objc is None:
            return False
        try:
            return self._write(text)
        except Exception as exc:
            _log.debug("portapapeles: fallo al escribir: %s", exc)
            return False

    # -- internal helpers ---------------------------------------------------

    def _write(self, text: str) -> bool:
        """Performs the NSPasteboard sequence: general -> clear -> setString.

        Runs inside an autorelease pool so the intermediate NSStrings are
        released. Any nil intermediate result degrades to False.
        """
        objc = self._objc
        sel = objc.sel_registerName

        pool = objc.objc_autoreleasePoolPush()
        try:
            pasteboard_class = objc.objc_getClass(_CLS_NSPASTEBOARD)
            string_class = objc.objc_getClass(_CLS_NSSTRING)
            if not pasteboard_class or not string_class:
                return False

            # id objc_msgSend(id, SEL) -- generalPasteboard.
            send_id = self._msg_send(
                ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p]
            )
            # id objc_msgSend(id, SEL, const char *) -- stringWithUTF8String:.
            send_utf8 = self._msg_send(
                ctypes.c_void_p,
                [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p],
            )
            # NSInteger objc_msgSend(id, SEL) -- clearContents (change count).
            send_long = self._msg_send(
                ctypes.c_long, [ctypes.c_void_p, ctypes.c_void_p]
            )
            # BOOL objc_msgSend(id, SEL, id, id) -- setString:forType:.
            send_set = self._msg_send(
                ctypes.c_bool,
                [ctypes.c_void_p, ctypes.c_void_p,
                 ctypes.c_void_p, ctypes.c_void_p],
            )

            pasteboard = send_id(
                pasteboard_class, sel(_SEL_GENERAL_PASTEBOARD)
            )
            if not pasteboard:
                # Headless session without a window server: generalPasteboard
                # may return nil. Degrade honestly instead of crashing.
                return False

            ns_text = send_utf8(
                string_class, sel(_SEL_STRING_WITH_UTF8), text.encode("utf-8")
            )
            ns_type = send_utf8(
                string_class, sel(_SEL_STRING_WITH_UTF8), _TYPE_UTF8_PLAIN_TEXT
            )
            if not ns_text or not ns_type:
                return False

            # AppKit contract: clearContents must precede setString:forType:.
            send_long(pasteboard, sel(_SEL_CLEAR_CONTENTS))
            return bool(
                send_set(pasteboard, sel(_SEL_SET_STRING_FOR_TYPE),
                         ns_text, ns_type)
            )
        finally:
            objc.objc_autoreleasePoolPop(pool)
