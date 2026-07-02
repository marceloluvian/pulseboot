# -*- coding: utf-8 -*-
"""Contextual shortcut bar [E] for the TUI.

Generates shortcut bar text based on the device mode, focus panel, and active
tab. Produces no I/O; returns strings ready to render.

Bar selection rules (checked in order):

1. operation_active=True:
      "Operation in progress...   [?] help   [q] quit"

2. mode is None (no device):
      "[Tab] panel  [r] refresh  [?] help  [l] lang  [q] quit"

3. focus == "list" (device present):
      "[Enter] actions  [Tab] panel  [r]  [?]  [q]"
      (navigation-centric; global accelerators still work via _handle_key)

4. focus == "detail" and active_tab == "actions":
      "[Enter] execute  [Tab] panel  [Left/Right] tabs  [?]  [q]"

5. focus == "detail" and active_tab != "actions" (legacy device bar):
      [primary action]  [d] guide  [o] forget  [Tab] panel  [r]  [?]  [q]

6. Items that do not fit are replaced by "  ..."; lower-priority segments
   are dropped first.

Segment text is fetched from the i18n catalog (catalog.py).
"""
from __future__ import annotations

from typing import Optional

from pulseboot.domain.enums import DeviceMode, DfuVariant
from pulseboot.presentation.i18n.catalog import t


# Separator between segments in the bar.
_SEP = "  "


def build_status_bar(
    mode: Optional[DeviceMode],
    dfu_variant: Optional[DfuVariant],
    width: int,
    operation_active: bool = False,
    focus: str = "list",
    active_tab: str = "actions",
) -> str:
    """Builds the shortcut bar text for the given width.

    Args:
        mode:             Mode of the selected device; None if no device.
        dfu_variant:      DFU variant of the device; None in other modes.
        width:            Available terminal width (columns).
        operation_active: True while a use case is running; reduces the
                         bar to progress + [?] + [q] only.
        focus:            Current focus panel: "list" or "detail".
        active_tab:       Active tab in panel [D] when focus is "detail".

    Returns a plain text string (no curses attributes). The caller applies
    color with addstr. The string may be shorter than width if all segments
    do not fit. Never raises; degrades to empty string if width <= 0.
    """
    if width <= 0:
        return ""

    if operation_active:
        return _build_operation_bar(width)

    if mode is None:
        return _build_no_device_bar(width)

    # Navigation-centric bars for the actions menu workflow.
    if focus == "list":
        return _build_device_list_bar(width)

    if focus == "detail" and active_tab == "actions":
        return _build_actions_menu_bar(width)

    # Legacy device bar for other detail tabs.
    return _build_device_bar(mode, dfu_variant, width)


def _build_operation_bar(width: int) -> str:
    """Bar during an active operation: only progress, [?] and [q]."""
    segments = [t("tui.bar.in_progress"), t("tui.bar.help_long"), t("tui.bar.quit_long")]
    return _fit_segments(segments, width)


def _build_no_device_bar(width: int) -> str:
    """Bar with no device selected."""
    segments = [
        t("tui.bar.tab"),
        t("tui.bar.refresh_long"),
        t("tui.bar.help_long"),
        t("tui.bar.lang"),
        t("tui.bar.quit_long"),
    ]
    return _fit_segments(segments, width)


def _build_device_list_bar(width: int) -> str:
    """Navigation bar shown when focus is on the device list with a device present."""
    segments = [
        t("tui.bar.actions"),
        t("tui.bar.tab"),
        t("tui.bar.refresh_short"),
        t("tui.bar.help_short"),
        t("tui.bar.quit_short"),
    ]
    return _fit_segments(segments, width)


def _build_actions_menu_bar(width: int) -> str:
    """Navigation bar shown when focus is on the Actions tab in panel [D]."""
    segments = [
        t("tui.bar.execute"),
        t("tui.bar.tab"),
        t("tui.bar.tabs_lr"),
        t("tui.bar.help_short"),
        t("tui.bar.quit_short"),
    ]
    return _fit_segments(segments, width)


def _build_device_bar(
    mode: DeviceMode,
    dfu_variant: Optional[DfuVariant],
    width: int,
) -> str:
    """Bar with a selected device, adapted to its mode."""
    primary = _primary_action(mode, dfu_variant, width)
    tail = [
        t("tui.bar.guide"),
        t("tui.bar.forget"),
        t("tui.bar.tab"),
        t("tui.bar.refresh_short"),
        t("tui.bar.help_short"),
        t("tui.bar.quit_short"),
    ]

    # Unknown mode has no [e] or [x]: guide is the primary action.
    if mode == DeviceMode.UNKNOWN:
        segments = [
            t("tui.bar.guide"),
            t("tui.bar.forget"),
            t("tui.bar.tab"),
            t("tui.bar.refresh_short"),
            t("tui.bar.help_short"),
            t("tui.bar.quit_short"),
        ]
    elif primary:
        segments = [primary] + tail
    else:
        segments = tail

    return _fit_segments(segments, width)


def _primary_action(
    mode: DeviceMode,
    dfu_variant: Optional[DfuVariant],
    width: int,
) -> Optional[str]:
    """Returns the primary action segment for the given mode.

    For Recovery/DFU, picks the [x] label variant based on available
    width. For Normal, returns [e] enter recovery. For Unknown, returns
    None (no restart action).
    """
    if mode == DeviceMode.NORMAL:
        return t("tui.bar.enter")

    if mode == DeviceMode.RECOVERY:
        return _choose_exit_label(
            width,
            t("tui.bar.exit_long"),
            t("tui.bar.exit_mid"),
            t("tui.bar.exit_short"),
        )

    if mode == DeviceMode.DFU:
        return _choose_exit_label(
            width,
            t("tui.bar.exit_dfu_long"),
            t("tui.bar.exit_dfu_mid"),
            t("tui.bar.exit_dfu_short"),
        )

    return None


def _choose_exit_label(
    width: int,
    long_label: str,
    mid_label: str,
    short_label: str,
) -> str:
    """Chooses the [x] label variant based on available width.

    Width thresholds:
      >= 22 -> long version   (e.g. "[x] exit (attempt)")
      >= 10 -> medium version (e.g. "[x] exit*")
      >=  4 -> short version  (e.g. "[x]")
    """
    if width >= 22:
        return long_label
    if width >= 10:
        return mid_label
    return short_label


def _fit_segments(segments: list[str], width: int) -> str:
    """Joins segments with _SEP and drops/truncates those that do not fit.

    Segments are dropped from right to left (lowest priority first).
    When the last visible item does not fit completely, it is replaced
    by "  ...". A leading space margin is added on the left.

    Returns the string adjusted to the maximum width or less.
    """
    if not segments:
        return ""

    # Left margin.
    prefix = " "
    available = width - len(prefix)
    if available <= 0:
        return ""

    result_segments: list[str] = []
    used = 0

    for i, seg in enumerate(segments):
        sep = _SEP if result_segments else ""
        needed = len(sep) + len(seg)

        if used + needed <= available:
            result_segments.append(sep + seg)
            used += needed
        else:
            # Does not fit: check if "  ..." fits instead.
            ellipsis = _SEP + "..."
            if used + len(ellipsis) <= available and result_segments:
                result_segments.append(ellipsis)
            # Stop adding segments.
            break

    return prefix + "".join(result_segments)


# ---------------------------------------------------------------------------
# Render helper for curses color pairs
# ---------------------------------------------------------------------------

def render_status_bar(
    win: "curses.window",  # type: ignore[name-defined]
    row: int,
    mode: Optional[DeviceMode],
    dfu_variant: Optional[DfuVariant],
    operation_active: bool = False,
    key_attr: int = 0,
    label_attr: int = 0,
    focus: str = "list",
    active_tab: str = "actions",
) -> None:
    """Renders the shortcut bar on the given row of the curses window.

    Paints keys (e.g. "[Enter]") with key_attr and labels with label_attr,
    so in color mode keys appear cyan and labels appear white.

    Args:
        win:              Root curses window.
        row:              Row to draw on.
        mode:             Mode of the selected device; None if no device.
        dfu_variant:      DFU variant; None in other modes.
        operation_active: True while a blocking use case is running.
        key_attr:         Curses attribute for key tokens (e.g. "[Enter]").
        label_attr:       Curses attribute for label text.
        focus:            Current focus panel: "list" or "detail".
        active_tab:       Active tab in panel [D].
    """
    import curses as _curses

    max_y, max_x = win.getmaxyx()
    if row < 0 or row >= max_y or max_x <= 0:
        return

    # Clear the row.
    try:
        win.move(row, 0)
        win.clrtoeol()
    except _curses.error:
        pass

    width = max_x
    text = build_status_bar(mode, dfu_variant, width, operation_active, focus, active_tab)

    if not text:
        return

    # Simple render: one color per key vs. label segment.
    # Parse the text looking for "[KEY] label" patterns.
    col = 0
    i = 0
    while i < len(text) and col < max_x - 1:
        ch = text[i]
        if ch == "[":
            # Find the closing "]".
            j = text.find("]", i)
            if j != -1:
                key_text = text[i : j + 1]
                try:
                    win.addstr(row, col, key_text, key_attr)
                except _curses.error:
                    pass
                col += len(key_text)
                i = j + 1
                continue
        # Normal character (label or separator).
        try:
            win.addstr(row, col, ch, label_attr)
        except _curses.error:
            pass
        col += 1
        i += 1
