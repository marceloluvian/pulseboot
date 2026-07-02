# -*- coding: utf-8 -*-
"""Render of the right panel [D] of the TUI: Actions, Detail, Guide, Log, Diagnostics.

Public function:
    render_detail_panel -- draws the full [D] panel with its tab bar.

The panel has five tabs (in order):
    Actions     -- interactive action menu for the selected device.
    Detail      -- fields of the selected PhysicalDevice.
    Guide       -- contextual instructions (GuideDfuUseCase + guides.py).
    Log         -- session operation history.
    Diagnostics -- lockdown GetValue fields (read-only).

The active tab is wrapped in [ brackets ] in the tab bar; inactive tabs use
single-space padding to fit all five tabs at 80 columns. Short-form labels
are used as a fallback when the computed width still exceeds the available area.
Focus on panel [D] is indicated by A_BOLD on the tab bar.
"""
from __future__ import annotations

import curses
from typing import Optional

from pulseboot.domain.entities import DeviceDiagnostics, PhysicalDevice
from pulseboot.domain.enums import DeviceMode, DfuVariant, DfuModelGroup
from pulseboot.presentation.tui.colors import (
    attr_for_mode,
    colors_available,
    color_pair,
    PAIR_DIM,
    PAIR_SHORTCUT_KEY,
    PAIR_FOCUS,
)
from pulseboot.presentation.cli.formatters import display_product, format_battery, format_storage
from pulseboot.presentation.i18n.catalog import t

# Tab names (fixed order; "actions" is the first and default tab).
_TABS = ("actions", "detail", "guide", "log", "diagnose")
# Tab labels are fetched from the i18n catalog at render time.

# Label column width for detail fields (e.g. "Mode:          ").
_FIELD_COL_WIDTH = 14


def render_detail_panel(
    stdscr: "curses.window",
    layout: dict,
    device: Optional[PhysicalDevice],
    active_tab: str,
    log_entries: list,
    guide_text: str,
    focused: bool,
    diagnostics: Optional[DeviceDiagnostics] = None,
    action_idx: int = 0,
    operation_active: bool = False,
    diagnose_available: bool = False,
    copy_available: bool = False,
) -> None:
    """Draws the full [D] panel (tab bar + active tab content).

    Args:
        stdscr:            Root curses window.
        layout:            Geometry dict from _compute_layout().
        device:            Selected device, or None if none is selected.
        active_tab:        "actions" | "detail" | "guide" | "log" | "diagnose".
        log_entries:       list[str] with the session operation history.
        guide_text:        Guide text from presentation/guides.py.
        focused:           True if focus is on panel [D].
        diagnostics:       DeviceDiagnostics from DiagnoseDeviceUseCase,
                           or None if not yet available.
        action_idx:        Index of the highlighted action in the Actions tab.
        operation_active:  True while a blocking use-case is running.
        diagnose_available: True when DiagnoseDeviceUseCase is wired up.
        copy_available:    True when CopyUdidUseCase is wired up.
    """
    rc = layout["right_content_col"]     # content start column
    rw = layout["right_content_width"]   # right content width
    tab_row = layout["tab_bar_row"]
    detail_top = layout["detail_top"]
    detail_bottom = layout["detail_bottom"]

    # Tab bar.
    _render_tab_bar(stdscr, tab_row, rc, rw, active_tab, focused)

    # Content area: clear before drawing.
    for r in range(detail_top, detail_bottom + 1):
        _s(stdscr, r, rc, " " * rw, 0)

    # Draw content for the active tab.
    if active_tab == "actions":
        from pulseboot.presentation.tui.screens.device_actions import (
            build_actions,
            render_actions_tab,
        )
        actions = build_actions(
            mode=device.mode if device else None,
            dfu_variant=device.dfu_variant if device else None,
            has_device=device is not None,
            diagnose_available=diagnose_available,
            has_udid=(device.udid is not None) if device else False,
            copy_available=copy_available,
        )
        dev_name = display_product(device) if device else None
        mode_label = device.mode.value if device else ""
        render_actions_tab(
            stdscr, layout, actions, action_idx, focused, operation_active,
            device_name=dev_name, mode_label=mode_label,
        )
    elif active_tab == "detail":
        _render_detail_tab(stdscr, layout, device)
    elif active_tab == "guide":
        _render_guide_tab(stdscr, layout, guide_text)
    elif active_tab == "log":
        _render_log_tab(stdscr, layout, log_entries)
    elif active_tab == "diagnose":
        _render_diagnose_tab(stdscr, layout, device, diagnostics)


# ---------------------------------------------------------------------------
# Tab bar — attribute helper (pure logic, testable without curses)
# ---------------------------------------------------------------------------

def _tab_attr(is_active: bool, focused: bool) -> int:
    """Returns the attribute for a tab based on active state and panel focus.

    Attribute table:
      active + panel focused:      PAIR_FOCUS | A_BOLD  (mono: A_REVERSE)
      active + panel NOT focused:  A_BOLD
      inactive + panel focused:    A_NORMAL
      inactive + panel NOT focused: A_DIM
    """
    if is_active:
        if focused:
            if colors_available():
                return color_pair(PAIR_FOCUS) | curses.A_BOLD
            return curses.A_REVERSE
        return curses.A_BOLD
    if focused:
        return curses.A_NORMAL
    return curses.A_DIM


# ---------------------------------------------------------------------------
# Tab bar
# ---------------------------------------------------------------------------

def _render_tab_bar(
    stdscr: "curses.window",
    row: int,
    col: int,
    width: int,
    active_tab: str,
    focused: bool,
) -> None:
    """Draws the tab bar: Actions / Detail / Guide / Log / Diagnostics.

    Each tab reflects its active/inactive state and panel focus.
    The active tab is wrapped in [ brackets ]; inactive tabs use single-space
    padding (" Label ") to keep all five tabs within 80 columns.

    If the total computed width still exceeds the available area (e.g. with
    very long translated labels), short-form keys from the catalog are tried
    as a fallback before falling back to simple truncation.

    Tab format:
      active:   "[ Label ]"   (4 + len(label) chars)
      inactive: " Label "     (2 + len(label) chars)
    Tabs are separated by a single space.
    """
    # Clear the full row before drawing.
    _s(stdscr, row, col, " " * width, 0)

    # Fetch full labels in the active language.
    tab_labels = {
        "actions": t("tui.tab.actions"),
        "detail":  t("tui.tab.detail"),
        "guide":   t("tui.tab.guide"),
        "log":     t("tui.tab.log"),
        "diagnose": t("tui.tab.diagnose"),
    }

    def _total_width(labels: dict, active: str) -> int:
        """Computes total tab bar width for the given label dict."""
        total = 1  # left margin
        for j, tb in enumerate(_TABS):
            if j > 0:
                total += 1  # separator
            lbl = labels[tb]
            total += (4 + len(lbl)) if tb == active else (2 + len(lbl))
        return total

    # Fall back to short-form labels when the bar does not fit.
    if _total_width(tab_labels, active_tab) > width:
        short_labels = {
            "actions":  t("tui.tab.actions_short"),
            "detail":   t("tui.tab.detail_short"),
            "guide":    t("tui.tab.guide_short"),
            "log":      t("tui.tab.log_short"),
            "diagnose": t("tui.tab.diagnose_short"),
        }
        tab_labels = short_labels

    current_col = col + 1  # left margin of 1 character

    for i, tab in enumerate(_TABS):
        if current_col >= col + width:
            break

        # Tab separator.
        if i > 0:
            remaining = (col + width) - current_col
            if remaining > 0:
                _s(stdscr, row, current_col, " ", 0)
            current_col += 1
            if current_col >= col + width:
                break

        label = tab_labels[tab]
        is_active = (tab == active_tab)
        text = f"[ {label} ]" if is_active else f" {label} "
        attr = _tab_attr(is_active, focused)

        remaining = (col + width) - current_col
        if remaining <= 0:
            break
        clipped = text[:remaining]
        _s(stdscr, row, current_col, clipped, attr)
        current_col += len(text)


# ---------------------------------------------------------------------------
# Detail tab
# ---------------------------------------------------------------------------

def _render_detail_tab(
    stdscr: "curses.window",
    layout: dict,
    device: Optional[PhysicalDevice],
) -> None:
    """Draws device fields in the Detail tab.

    Fields shown:
        Mode, DFU Variant, UDID, Product, Connection, Source.

    If no device is selected, shows the welcome hint text.
    """
    rc = layout["right_content_col"]
    rw = layout["right_content_width"]
    top = layout["detail_top"]

    if device is None:
        _s(stdscr, top, rc, _clip(t("tui.detail.no_device"), rw), curses.A_DIM)
        hint = t("tui.detail.hint1")
        hint2 = t("tui.detail.hint2")
        if top + 2 <= layout["detail_bottom"]:
            _s(stdscr, top + 2, rc, _clip(hint, rw), curses.A_DIM)
        if top + 3 <= layout["detail_bottom"]:
            _s(stdscr, top + 3, rc, _clip(hint2, rw), curses.A_DIM)
        return

    mode_attr = attr_for_mode(device.mode, device.dfu_variant)
    dim_attr = curses.A_DIM if not colors_available() else curses.A_NORMAL

    # Field values.
    mode_str = device.mode.value  # "Normal" | "Recovery" | "DFU" | "Unknown"
    variant_str = _variant_display(device)
    udid_str = device.udid or "-"
    product_str = display_product(device)
    conn_str = device.connection_type or "-"
    source_str = device.source
    paired_str = _paired_display(device)

    rows_available = layout["detail_bottom"] - top + 1
    fields = [
        (t("tui.detail.field.mode"),       mode_str,    mode_attr),
        (t("tui.detail.field.variant"),    variant_str, mode_attr if device.mode == DeviceMode.DFU else curses.A_NORMAL),
        (t("tui.detail.field.udid"),       udid_str,    curses.A_NORMAL),
        (t("tui.detail.field.product"),    product_str, mode_attr if device.mode == DeviceMode.NORMAL else curses.A_NORMAL),
        (t("tui.detail.field.connection"), conn_str,    curses.A_NORMAL),
        (t("tui.detail.field.source"),     source_str,  curses.A_NORMAL),
        # Pairing status field. Only meaningful in Normal mode.
        (t("tui.detail.field.paired"),     paired_str,  curses.A_NORMAL),
    ]

    for i, (label, value, val_attr) in enumerate(fields):
        if i >= rows_available:
            break
        row = top + i
        label_str = f" {label:<{_FIELD_COL_WIDTH}}"
        # Draw dim label.
        _s(stdscr, row, rc, _clip(label_str, rw), dim_attr)
        # Draw value with its color attribute.
        label_len = len(label_str)
        remaining = rw - label_len
        if remaining > 0:
            _s(stdscr, row, rc + label_len, _clip(value, remaining), val_attr)


def _variant_display(device: PhysicalDevice) -> str:
    """Returns the DFU variant text for the Detail tab."""
    if device.mode != DeviceMode.DFU:
        return "-"
    if device.dfu_variant is None:
        return "-"
    # e.g. "DFU  (idProduct 0x1227)"
    variant_name = device.dfu_variant.value
    if device.product_id is not None:
        return f"{variant_name}  (idProduct 0x{device.product_id:04X})"
    return variant_name


def _paired_display(device: PhysicalDevice) -> str:
    """Returns the pairing status text for the Detail tab.

    Shows 'yes (pair record)' / 'no' / '-' based on the paired field.
    None (not applicable: Recovery/DFU, no UDID) shows '-'.
    The '(pair record)' note makes clear this is not a guarantee of
    active trust.
    """
    if device.paired is True:
        return t("tui.detail.value.paired_yes")
    if device.paired is False:
        return t("tui.detail.value.paired_no")
    return t("tui.detail.value.paired_na")


# ---------------------------------------------------------------------------
# Guide tab
# ---------------------------------------------------------------------------

def _render_guide_tab(
    stdscr: "curses.window",
    layout: dict,
    guide_text: str,
) -> None:
    """Draws the guide text in the Guide tab.

    The text is already formatted by presentation/guides.py. It is
    displayed line by line; lines that exceed the area are truncated.
    """
    rc = layout["right_content_col"]
    rw = layout["right_content_width"]
    top = layout["detail_top"]
    bottom = layout["detail_bottom"]

    if not guide_text:
        _s(stdscr, top, rc, _clip(t("tui.guide.empty"), rw), curses.A_DIM)
        return

    lines = guide_text.splitlines()
    for i, line in enumerate(lines):
        row = top + i
        if row > bottom:
            break
        # Bold group header lines (both languages).
        stripped = line.strip()
        attr = curses.A_BOLD if (
            stripped.startswith("Grupo") or stripped.startswith("Group")
        ) else curses.A_NORMAL
        _s(stdscr, row, rc, _clip(line, rw), attr)


# ---------------------------------------------------------------------------
# Log tab
# ---------------------------------------------------------------------------

def _render_log_tab(
    stdscr: "curses.window",
    layout: dict,
    log_entries: list,
) -> None:
    """Draws the operation history in the Log tab.

    Entries are shown in chronological order (most recent at the bottom).
    If the list is empty, shows the no-activity message.
    """
    rc = layout["right_content_col"]
    rw = layout["right_content_width"]
    top = layout["detail_top"]
    bottom = layout["detail_bottom"]
    rows_available = bottom - top + 1

    if not log_entries:
        _s(
            stdscr,
            top,
            rc,
            _clip(t("tui.log.empty"), rw),
            curses.A_DIM,
        )
        return

    # Expand multi-line entries.
    all_lines: list[str] = []
    for entry in log_entries:
        all_lines.extend(entry.splitlines())

    # Show the last rows_available lines (most recent at bottom).
    visible = all_lines[-rows_available:] if len(all_lines) > rows_available else all_lines
    for i, line in enumerate(visible):
        row = top + i
        if row > bottom:
            break
        _s(stdscr, row, rc, _clip(line, rw), curses.A_NORMAL)


# ---------------------------------------------------------------------------
# Diagnostics tab
# ---------------------------------------------------------------------------

def _render_diagnose_tab(
    stdscr: "curses.window",
    layout: dict,
    device: Optional[PhysicalDevice],
    diagnostics: Optional[DeviceDiagnostics],
) -> None:
    """Draws diagnostics fields in the Diagnostics tab (read-only).

    Shows fields from DiagnoseDeviceUseCase via lockdown GetValue.
    Unavailable fields show "not available". If the device is not in
    Normal mode, shows an explanatory notice. If data is not yet loaded,
    shows a loading message.

    Field confidence levels (informational; not shown on screen):
        HIGH:             product_version, device_class, unique_device_id
        MEDIUM:           product_type, build_version, hardware_model, serial_number
        HARDWARE-PENDING: battery, storage, ecid, activation_state (always None)
    """
    rc = layout["right_content_col"]
    rw = layout["right_content_width"]
    top = layout["detail_top"]
    bottom = layout["detail_bottom"]

    if device is None:
        _s(stdscr, top, rc, _clip(t("tui.diagnose.no_device"), rw), curses.A_DIM)
        return

    if device.mode != DeviceMode.NORMAL:
        mode_str = device.mode.value  # "Recovery" | "DFU" | "Unknown"
        _s(stdscr, top, rc, _clip(t("tui.diagnose.not_normal", mode=mode_str), rw), curses.A_DIM)
        return

    if diagnostics is None:
        _s(stdscr, top, rc, _clip(t("tui.diagnose.loading"), rw), curses.A_DIM)
        return

    dim_attr = curses.A_DIM if not colors_available() else curses.A_NORMAL
    n_a = t("tui.diagnose.not_available")

    def _field_row(row_offset: int, label_key: str, value: Optional[str]) -> None:
        """Draws a label:value row in the diagnostics tab."""
        row = top + row_offset
        if row > bottom:
            return
        label = t(label_key)
        val = value if value is not None else n_a
        label_str = f" {label:<{_FIELD_COL_WIDTH}}"
        _s(stdscr, row, rc, _clip(label_str, rw), dim_attr)
        label_len = len(label_str)
        remaining = rw - label_len
        if remaining > 0:
            _s(stdscr, row, rc + label_len, _clip(val, remaining), curses.A_NORMAL)

    _field_row(0, "tui.diagnose.field.ios_version",    diagnostics.product_version)
    _field_row(1, "tui.diagnose.field.build",          diagnostics.build_version)
    _field_row(2, "tui.diagnose.field.device_class",   diagnostics.device_class)
    _field_row(3, "tui.diagnose.field.product_type",   diagnostics.product_type)
    _field_row(4, "tui.diagnose.field.hardware_model", diagnostics.hardware_model)
    _field_row(5, "tui.diagnose.field.serial_number",  diagnostics.serial_number)
    _field_row(6, "tui.diagnose.field.udid",           diagnostics.unique_device_id)
    # Empty separator before hardware-pending fields.
    _field_row(8, "tui.diagnose.field.battery",
        format_battery(diagnostics.battery_level, diagnostics.is_charging))
    _field_row(9, "tui.diagnose.field.storage",
        format_storage(diagnostics.storage_total_bytes, diagnostics.storage_used_bytes))
    _field_row(10, "tui.diagnose.field.ecid",           diagnostics.ecid)
    _field_row(11, "tui.diagnose.field.activation_state", diagnostics.activation_state)


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _clip(text: str, max_len: int) -> str:
    """Truncates text to max_len characters."""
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
