# -*- coding: utf-8 -*-
"""Render of the left panel of the TUI: [B] Status and [C] Devices.

Public functions:
    render_status_panel   -- draws panel [B] with source availability.
    render_device_list    -- draws panel [C] with the navigable list.

These functions receive layout coordinates and domain entities;
they do not call use cases or open sockets. Pure Presentation render.
"""
from __future__ import annotations

import curses
from typing import Optional

from pulseboot.domain.entities import PhysicalDevice, SourceStatus
from pulseboot.domain.enums import DeviceMode, DfuVariant
from pulseboot.presentation.i18n.catalog import t
from pulseboot.presentation.tui.colors import (
    attr_for_mode,
    colors_available,
    color_pair,
    mode_indicator,
    mono_prefix_for_mode,
    PAIR_NORMAL,
    PAIR_RECOVERY,
    PAIR_DFU,
    PAIR_WTF,
    PAIR_UNKNOWN,
    PAIR_STATUS_WARN,
    PAIR_STATUS_OK,
    PAIR_FOCUS,
)


def render_status_panel(
    stdscr: "curses.window",
    layout: dict,
    sources: list,
    focused: bool = False,
) -> None:
    """Draws panel [B] Status with source availability.

    Shows "STATUS" as header (bold when focused) and one line per
    source (usbmux, iokit) with its state ("available" or "UNAVAIL").
    In color: OK in green, unavailable in yellow.
    In monochrome: A_BOLD for problems.

    Args:
        stdscr:  Root curses window.
        layout:  Geometry dict from _compute_layout().
        sources: list[SourceStatus] from the latest DetectionResult.
        focused: True if the left panel has focus (A_BOLD on header).
    """
    lc = layout["left_content_col"]   # content start column
    lw = layout["left_content_width"]  # content width
    header_row = layout["status_header_row"]
    usbmux_row = layout["status_usbmux_row"]
    iokit_row = layout["status_iokit_row"]

    header_attr = _header_attr(focused)
    _s(stdscr, header_row, lc, _clip(t("tui.panel.status_header"), lw), header_attr)

    # Build availability map from SourceStatus list.
    avail: dict[str, bool] = {}
    for src in sources:
        avail[src.name] = src.available

    usbmux_ok = avail.get("usbmux", True)
    iokit_ok = avail.get("iokit", True)

    _render_source_line(stdscr, usbmux_row, lc, lw, "usbmux", usbmux_ok)
    _render_source_line(stdscr, iokit_row, lc, lw, "iokit ", iokit_ok)


def render_device_list(
    stdscr: "curses.window",
    layout: dict,
    devices: list,
    selected_idx: int,
    focused: bool,
) -> None:
    """Draws panel [C] Devices with the navigable list.

    Each item shows:
        > [Name] IND      (selected: A_REVERSE + mode color)
          [Name] IND      (unfocused)
        ~ [Name] IND      (out of visible area: scroll indicator)

    In color: the indicator and name receive the mode color pair.
    In monochrome: the indicator and a text prefix distinguish modes.

    Supports vertical scroll: '^' / 'v' indicators when the list
    exceeds the visible area.

    Args:
        stdscr:       Root curses window.
        layout:       Geometry dict from _compute_layout().
        devices:      list[PhysicalDevice] to display.
        selected_idx: Index of the selected device (can be -1).
        focused:      True if this panel has active focus.
    """
    lc = layout["left_content_col"]
    lw = layout["left_content_width"]
    header_row = layout["devices_header_row"]
    list_start = layout["devices_list_start"]
    list_end = layout["devices_list_end"]

    # "DEVICES" header with focus attribute (cyan accent when focused).
    header_attr = _header_attr(focused)
    _s(stdscr, header_row, lc, _clip(t("tui.panel.devices_header"), lw), header_attr)

    if not devices:
        _s(stdscr, list_start, lc, _clip(t("tui.panel.no_devices"), lw), curses.A_DIM)
        return

    visible_rows = list_end - list_start + 1  # visible row count

    # Calculate scroll offset to keep the selected item visible.
    scroll_offset = compute_scroll(
        selected_idx, len(devices), visible_rows
    )

    for row_idx in range(visible_rows):
        dev_idx = scroll_offset + row_idx
        row = list_start + row_idx

        if dev_idx >= len(devices):
            # Empty row.
            _s(stdscr, row, lc, " " * lw, 0)
            continue

        device = devices[dev_idx]
        is_selected = (dev_idx == selected_idx)

        # Scroll indicator (^ if items above, v if items below).
        scroll_prefix = " "
        if row_idx == 0 and scroll_offset > 0:
            scroll_prefix = "^"
        elif row_idx == visible_rows - 1 and scroll_offset + visible_rows < len(devices):
            scroll_prefix = "v"

        _render_device_item(
            stdscr, row, lc, lw,
            device, is_selected, focused, scroll_prefix,
        )


# ---------------------------------------------------------------------------
# Focus attribute helpers (pure logic, testable without curses)
# ---------------------------------------------------------------------------

def _header_attr(focused: bool) -> int:
    """Returns the panel header attribute based on focus state.

    With color: cyan+bold when focused (navigation accent).
    In monochrome: A_BOLD | A_REVERSE when focused.
    Without focus: A_DIM to avoid competing with the active panel.
    """
    if focused:
        if colors_available():
            return color_pair(PAIR_FOCUS) | curses.A_BOLD
        return curses.A_BOLD | curses.A_REVERSE
    return curses.A_DIM


def _item_attr_for(is_selected: bool, list_focused: bool, mode_attr: int) -> int:
    """Returns the attribute for a list item based on selection and focus.

    Attribute table:
      selected + panel focused:      mode_attr | A_REVERSE  (high visibility)
      selected + panel NOT focused:  mode_attr | A_BOLD     (visible, no focus steal)
      not selected + panel focused:  mode_attr              (visible in active panel)
      not selected + panel NOT focused: mode_attr | A_DIM   (dim in inactive panel)
    The '>' prefix for selected items is always applied in text, independent of attr.
    """
    if is_selected and list_focused:
        return mode_attr | curses.A_REVERSE
    if is_selected:
        return mode_attr | curses.A_BOLD
    if list_focused:
        return mode_attr
    return mode_attr | curses.A_DIM


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _render_source_line(
    stdscr: "curses.window",
    row: int,
    col: int,
    width: int,
    name: str,
    available: bool,
) -> None:
    """Renders a single source status line (usbmux or iokit)."""
    if available:
        label = t("tui.source.available")
        if colors_available():
            val_attr = color_pair(PAIR_STATUS_OK)
        else:
            val_attr = curses.A_NORMAL
    else:
        label = t("tui.source.unavailable")
        if colors_available():
            val_attr = color_pair(PAIR_STATUS_WARN)
        else:
            val_attr = curses.A_BOLD

    prefix = f" {name}: "
    # Draw prefix.
    _s(stdscr, row, col, _clip(prefix, width), curses.A_NORMAL)
    # Draw value (available / UNAVAIL) with its color.
    label_col = col + len(prefix)
    remaining = width - len(prefix)
    if remaining > 0:
        _s(stdscr, row, label_col, _clip(label, remaining), val_attr)


def _render_device_item(
    stdscr: "curses.window",
    row: int,
    col: int,
    width: int,
    device: PhysicalDevice,
    is_selected: bool,
    list_focused: bool,
    scroll_prefix: str,
) -> None:
    """Renders a single device list item."""
    mode_attr = attr_for_mode(device.mode, device.dfu_variant)
    indicator = mode_indicator(device.mode, device.dfu_variant)
    name = _device_display_name(device)

    # Monochrome mode prefix (additional visual reinforcement).
    if not colors_available():
        mono_pfx = mono_prefix_for_mode(device.mode)
    else:
        mono_pfx = ""

    # Selection marker: '>' if selected, ' ' otherwise.
    selector = ">" if is_selected else " "

    # Build full item text.
    # Format: "[scroll] [sel] [mono_pfx][name]   [IND]"
    item_text = f"{scroll_prefix}{selector} {mono_pfx}{name}"
    ind_text = f" {indicator}"

    # Calculate space available for the name.
    ind_len = len(ind_text)
    max_name_len = width - ind_len - 1  # -1 for margin
    if max_name_len < 1:
        max_name_len = 1
    item_text = _clip(item_text, max_name_len)
    # Pad to the indicator position.
    item_text = item_text.ljust(max_name_len)
    full_text = item_text + ind_text

    # Attribute based on selection and focus (cyan navigation accent).
    attr = _item_attr_for(is_selected, list_focused, mode_attr)

    _s(stdscr, row, col, _clip(full_text, width), attr)


def _device_display_name(device: PhysicalDevice) -> str:
    """Returns the display name for a device in list [C].

    Fallback chain: product_name -> product_type -> short udid -> "Device".
    """
    if device.product_name:
        return device.product_name
    if device.product_type:
        return device.product_type
    if device.udid and len(device.udid) > 10:
        return device.udid[:8] + "..."
    if device.udid:
        return device.udid
    return t("tui.device.name_fallback")


def compute_scroll(selected: int, total: int, visible: int) -> int:
    """Calculates the scroll offset to keep the selected item visible."""
    if visible <= 0 or total <= visible or selected < 0:
        return 0
    # Attempt to center the selected item.
    offset = selected - visible // 2
    # Clamp to valid range.
    max_offset = total - visible
    return max(0, min(offset, max_offset))


def _clip(text: str, max_len: int) -> str:
    """Truncates text to max_len characters (no ellipsis; for table cells)."""
    if max_len <= 0:
        return ""
    return text[:max_len]


def _s(
    win: "curses.window",
    row: int,
    col: int,
    text: str,
    attr: int = 0,
) -> None:
    """Writes text at (row, col), silencing the last-cell curses error."""
    try:
        win.addstr(row, col, text, attr)
    except curses.error:
        pass
