# -*- coding: utf-8 -*-
"""TUI color palette by device mode.

Defines curses.init_pair indices, text attributes for each DeviceMode,
and graceful degradation to monochrome when the terminal does not support
color.

Typical usage:
    import curses
    from pulseboot.presentation.tui.colors import init_colors, attr_for_mode

    def main(stdscr):
        init_colors()
        attr = attr_for_mode(DeviceMode.RECOVERY)
        stdscr.addstr(0, 0, "REC", attr)
"""
from __future__ import annotations

import curses
from typing import Optional

from pulseboot.domain.enums import DeviceMode, DfuVariant

# ---------------------------------------------------------------------------
# Color pair indices for curses.init_pair.
# ---------------------------------------------------------------------------

PAIR_NORMAL: int = 1           # Green   — Normal mode
PAIR_RECOVERY: int = 2         # Yellow  — Recovery mode
PAIR_DFU: int = 3              # Red     — Standard DFU mode
PAIR_WTF: int = 4              # Magenta — WTF and PortDFU modes
PAIR_UNKNOWN: int = 5          # White   — Unknown mode
PAIR_STATUS_OK: int = 6        # Green   — status line: success
PAIR_STATUS_WARN: int = 7      # Yellow  — status line: warning
PAIR_STATUS_ERR: int = 8       # Red     — status line: error
PAIR_HIGHLIGHT: int = 9        # Black/White — dialog borders
PAIR_TITLE: int = 10           # Black on cyan — title bar
PAIR_SHORTCUT_KEY: int = 11    # Cyan    — key in shortcut bar
PAIR_SHORTCUT_LABEL: int = 12  # White   — label in shortcut bar
PAIR_DIM: int = 13             # White (+ A_DIM) — secondary dim text
PAIR_FOCUS: int = 14           # Amber   — focused panel border/header

# Session flag: True if init_colors() was called with has_colors()==True.
_colors_available: bool = False


def init_colors() -> bool:
    """Initializes curses color pairs if the terminal supports color.

    Calls curses.start_color() and defines pairs only if
    curses.has_colors() returns True. If color is not supported, does
    nothing (TUI operates in monochrome without errors). Returns True if
    colors were initialized, False if monochrome mode is in effect.

    Must be called after curses.initscr() and before any call to
    color_pair().
    """
    global _colors_available
    if not curses.has_colors():
        _colors_available = False
        return False

    curses.start_color()
    curses.use_default_colors()

    # Device mode color pairs.
    curses.init_pair(PAIR_NORMAL,   curses.COLOR_GREEN,   curses.COLOR_BLACK)
    curses.init_pair(PAIR_RECOVERY, curses.COLOR_YELLOW,  curses.COLOR_BLACK)
    curses.init_pair(PAIR_DFU,      curses.COLOR_RED,     curses.COLOR_BLACK)
    curses.init_pair(PAIR_WTF,      curses.COLOR_MAGENTA, curses.COLOR_BLACK)
    curses.init_pair(PAIR_UNKNOWN,  curses.COLOR_WHITE,   curses.COLOR_BLACK)

    # Status line [F] color pairs.
    curses.init_pair(PAIR_STATUS_OK,   curses.COLOR_GREEN,  curses.COLOR_BLACK)
    curses.init_pair(PAIR_STATUS_WARN, curses.COLOR_YELLOW, curses.COLOR_BLACK)
    curses.init_pair(PAIR_STATUS_ERR,  curses.COLOR_RED,    curses.COLOR_BLACK)

    # General UI color pairs.
    curses.init_pair(PAIR_HIGHLIGHT,      curses.COLOR_BLACK, curses.COLOR_WHITE)
    curses.init_pair(PAIR_TITLE,          curses.COLOR_BLACK, curses.COLOR_CYAN)
    curses.init_pair(PAIR_SHORTCUT_KEY,   curses.COLOR_CYAN,  curses.COLOR_BLACK)
    curses.init_pair(PAIR_SHORTCUT_LABEL, curses.COLOR_WHITE, curses.COLOR_BLACK)
    curses.init_pair(PAIR_DIM,            curses.COLOR_WHITE, curses.COLOR_BLACK)
    # Pair 14: amber for the focus chrome (focused panel border/header).
    # 256-color: index 172 (#d78700, amber). If it looks too dark on hardware,
    # try 208 (#ff8700, brighter amber). Both are in the xterm 256-color cube
    # and do not exist in 8-color terminals.
    # 8-color: COLOR_WHITE as base; actual focus distinction comes from
    # A_BOLD / A_REVERSE applied on top of the pair by the widget.
    # NOTE: curses.COLORS is only valid after start_color(), already called above.
    if curses.COLORS >= 256:
        curses.init_pair(PAIR_FOCUS, 172, curses.COLOR_BLACK)
    else:
        curses.init_pair(PAIR_FOCUS, curses.COLOR_WHITE, curses.COLOR_BLACK)

    _colors_available = True
    return True


def colors_available() -> bool:
    """Returns True if the terminal supports color and pairs were initialized."""
    return _colors_available


def color_pair(pair_id: int) -> int:
    """Returns the curses attribute for the given pair, or 0 in monochrome.

    Wraps curses.color_pair so that the rest of the code does not need
    to check _colors_available on every call.
    """
    if _colors_available:
        return curses.color_pair(pair_id)
    return 0


def attr_for_mode(
    mode: DeviceMode,
    dfu_variant: Optional[DfuVariant] = None,
) -> int:
    """Returns the curses attribute (color or monochrome) for a DeviceMode.

    In color: returns the color_pair for the mode.
    In monochrome: returns text attributes (A_BOLD, A_DIM, etc.).

    A_REVERSE for the selected item is applied on top by the caller
    with ``attr | curses.A_REVERSE``.
    """
    if _colors_available:
        return _color_attr_for_mode(mode, dfu_variant)
    return _mono_attr_for_mode(mode)


def _color_attr_for_mode(
    mode: DeviceMode,
    dfu_variant: Optional[DfuVariant],
) -> int:
    """Color attribute for the mode (only when has_colors() == True)."""
    if mode == DeviceMode.NORMAL:
        return curses.color_pair(PAIR_NORMAL)
    if mode == DeviceMode.RECOVERY:
        return curses.color_pair(PAIR_RECOVERY)
    if mode == DeviceMode.DFU:
        # WTF and PortDFU use PAIR_WTF; standard DFU uses PAIR_DFU.
        if dfu_variant in (DfuVariant.WTF, DfuVariant.PORT_DFU):
            return curses.color_pair(PAIR_WTF)
        return curses.color_pair(PAIR_DFU)
    if mode == DeviceMode.UNKNOWN:
        return curses.color_pair(PAIR_UNKNOWN)
    return 0


def _mono_attr_for_mode(mode: DeviceMode) -> int:
    """Text attribute for monochrome (when has_colors() == False).

    Attribute table:
      Normal   -> A_NORMAL
      Recovery -> A_BOLD
      DFU      -> A_BOLD  (+ A_BLINK if available; fallback A_BOLD)
      WTF      -> A_BOLD
      PortDFU  -> A_BOLD
      Unknown  -> A_DIM
    """
    if mode == DeviceMode.NORMAL:
        return curses.A_NORMAL
    if mode == DeviceMode.RECOVERY:
        return curses.A_BOLD
    if mode == DeviceMode.DFU:
        # A_BLINK may be ignored by some terminals, but the constant is
        # always exported by the curses module. Combined with A_BOLD as
        # a visual reinforcement even when blink is suppressed.
        return curses.A_BOLD | curses.A_BLINK
    if mode == DeviceMode.UNKNOWN:
        return curses.A_DIM
    return curses.A_NORMAL


def mode_indicator(
    mode: DeviceMode,
    dfu_variant: Optional[DfuVariant] = None,
) -> str:
    """Returns the 3-letter mode indicator label for the device list [C].

    Indicator table:
      Normal   -> NRM
      Recovery -> REC
      DFU      -> DFU  (WTF -> WTF, PortDFU -> PDU)
      Unknown  -> UNK
    """
    if mode == DeviceMode.NORMAL:
        return "NRM"
    if mode == DeviceMode.RECOVERY:
        return "REC"
    if mode == DeviceMode.DFU:
        if dfu_variant == DfuVariant.WTF:
            return "WTF"
        if dfu_variant == DfuVariant.PORT_DFU:
            return "PDU"
        return "DFU"
    if mode == DeviceMode.UNKNOWN:
        return "UNK"
    return "???"


def mono_prefix_for_mode(mode: DeviceMode) -> str:
    """Returns the text prefix for the device name in monochrome mode.

    Prefix table:
      Normal          -> ""    (no prefix)
      Recovery        -> "! "
      DFU/WTF/PortDFU -> "!! "
      Unknown         -> "? "

    Applied only when colors_available() is False.
    """
    if mode == DeviceMode.NORMAL:
        return ""
    if mode == DeviceMode.RECOVERY:
        return "! "
    if mode == DeviceMode.DFU:
        return "!! "
    if mode == DeviceMode.UNKNOWN:
        return "? "
    return ""


def status_attr(level: str) -> int:
    """Returns the curses attribute for the status line [F] based on level.

    Recognized levels: "ok", "warn", "err".
    In color: uses PAIR_STATUS_* pairs.
    In monochrome: A_BOLD for warn/err, A_NORMAL for ok.
    """
    if _colors_available:
        if level == "ok":
            return curses.color_pair(PAIR_STATUS_OK)
        if level == "warn":
            return curses.color_pair(PAIR_STATUS_WARN)
        if level == "err":
            return curses.color_pair(PAIR_STATUS_ERR)
        return 0

    # Monochrome fallback.
    if level in ("warn", "err"):
        return curses.A_BOLD
    return curses.A_NORMAL
