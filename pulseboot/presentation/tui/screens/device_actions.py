# -*- coding: utf-8 -*-
"""Pure action descriptors and renderer for the Actions tab of panel [D].

Public API:
    Action              -- immutable descriptor for one menu entry.
    build_actions       -- pure function; builds the action list for a device state.
    first_enabled_index -- index of the first enabled action (no curses).
    next_enabled_index  -- next enabled index with wrap and skip-disabled (no curses).
    render_actions_tab  -- draws the Actions tab content in the curses window.

The split mirrors status_bar.py: pure logic in build_* / index helpers,
curses rendering only in render_actions_tab.
"""
from __future__ import annotations

import curses
import dataclasses
from typing import List, Optional

from pulseboot.domain.enums import DeviceMode, DfuVariant
from pulseboot.presentation.i18n.catalog import t
from pulseboot.presentation.tui.colors import (
    colors_available,
    color_pair,
    PAIR_FOCUS,
    PAIR_STATUS_WARN,
)


# ---------------------------------------------------------------------------
# Action descriptor
# ---------------------------------------------------------------------------

@dataclasses.dataclass(frozen=True)
class Action:
    """Immutable descriptor for one entry in the actions menu.

    Attributes:
        id:          Internal identifier used by _dispatch_action in TuiApp.
        label_key:   i18n catalog key for the display label.
        enabled:     Whether the action can be executed right now.
        resets:      True if executing this action restarts the device.
        best_effort: True if success is not guaranteed.
        accel:       Single accelerator letter shown as a hint; empty = no shortcut.
    """
    id: str
    label_key: str
    enabled: bool
    resets: bool
    best_effort: bool
    accel: str


# ---------------------------------------------------------------------------
# Pure logic
# ---------------------------------------------------------------------------

def build_actions(
    mode: Optional[DeviceMode],
    dfu_variant: Optional[DfuVariant],
    has_device: bool,
    diagnose_available: bool,
    has_udid: bool = False,
    copy_available: bool = False,
) -> List[Action]:
    """Builds the ordered action list for the current device state.

    Context-sensitive: enabled/disabled status and which actions appear
    depend on mode. Disabled actions are included so the user sees why
    they are unavailable. No curses; safe to call without a terminal.

    Args:
        mode:               Device mode, or None if no device is selected.
        dfu_variant:        DFU sub-variant when mode is DFU; otherwise ignored.
        has_device:         True if a device is currently in the list.
        diagnose_available: True when DiagnoseDeviceUseCase is wired up.
        has_udid:           True when the selected device exposes a UDID.
        copy_available:     True when CopyUdidUseCase is wired up.

    Returns:
        Ordered list of Action descriptors ready for rendering and dispatch.
    """
    if not has_device:
        return [
            Action("refresh", "tui.actions.refresh", True, False, False, "r"),
        ]

    # Copy UDID: offered in every mode; enabled only when the device exposes
    # a UDID (Recovery/DFU may not) and the use case is wired up. Does not
    # reset the device and is not best-effort (the write either lands in the
    # clipboard or the status line reports failure).
    copy_action = Action(
        "copy_udid", "tui.actions.copy_udid",
        has_udid and copy_available, False, False, "c",
    )

    if mode == DeviceMode.NORMAL:
        return [
            Action("enter_recovery", "tui.actions.enter_recovery", True,  True,  False, "e"),
            Action("guide",          "tui.actions.guide",          True,  False, False, "d"),
            Action("diagnose",       "tui.actions.diagnose",       diagnose_available, False, False, ""),
            copy_action,
            Action("forget",         "tui.actions.forget",         True,  False, False, "o"),
            Action("refresh",        "tui.actions.refresh",        True,  False, False, "r"),
        ]

    if mode == DeviceMode.RECOVERY:
        return [
            Action("exit_recovery", "tui.actions.exit_recovery", True,  True, True,  "x"),
            Action("guide",         "tui.actions.guide",         True,  False, False, "d"),
            Action("diagnose",      "tui.actions.diagnose",      False, False, False, ""),
            copy_action,
            Action("forget",        "tui.actions.forget",        True,  False, False, "o"),
            Action("refresh",       "tui.actions.refresh",       True,  False, False, "r"),
        ]

    if mode == DeviceMode.DFU:
        return [
            Action("exit_dfu",  "tui.actions.exit_dfu",  True,  True, True,  "x"),
            Action("guide",     "tui.actions.guide",     True,  False, False, "d"),
            Action("diagnose",  "tui.actions.diagnose",  False, False, False, ""),
            copy_action,
            Action("forget",    "tui.actions.forget",    True,  False, False, "o"),
            Action("refresh",   "tui.actions.refresh",   True,  False, False, "r"),
        ]

    # UNKNOWN mode: no enter/exit/diagnose.
    return [
        Action("guide",   "tui.actions.guide",   True, False, False, "d"),
        copy_action,
        Action("forget",  "tui.actions.forget",  True, False, False, "o"),
        Action("refresh", "tui.actions.refresh", True, False, False, "r"),
    ]


def first_enabled_index(actions: List[Action]) -> int:
    """Returns the index of the first enabled action.

    Falls back to 0 if the list is empty or all actions are disabled.
    No curses; pure logic.
    """
    for i, action in enumerate(actions):
        if action.enabled:
            return i
    return 0


def next_enabled_index(actions: List[Action], idx: int, delta: int) -> int:
    """Returns the next enabled index in the given direction with wraparound.

    Skips disabled entries. If no enabled entry exists, returns idx unchanged.
    No curses; pure logic.

    Args:
        actions: Ordered action list.
        idx:     Current highlighted index.
        delta:   +1 to move down, -1 to move up.

    Returns:
        Index of the next enabled action.
    """
    n = len(actions)
    if n == 0:
        return 0
    current = (idx + delta) % n
    for _ in range(n):
        if actions[current].enabled:
            return current
        current = (current + delta) % n
    return idx  # All disabled: keep position.


# ---------------------------------------------------------------------------
# Renderer
# ---------------------------------------------------------------------------

def render_actions_tab(
    stdscr: "curses.window",
    layout: dict,
    actions: List[Action],
    action_idx: int,
    focused: bool,
    operation_active: bool,
    device_name: Optional[str] = None,
    mode_label: Optional[str] = None,
) -> None:
    """Draws the Actions tab content in the right panel [D].

    Layout per row:
      "> label [best-effort suffix]  [disabled suffix]"   [accel]
    - The focused row carries a ">" caret (shape-based indicator) and
      A_REVERSE + PAIR_FOCUS when focus is on panel [D].
    - best_effort rows include the suffix from tui.actions.best_effort_suffix
      and render in PAIR_STATUS_WARN.
    - Disabled rows include a textual suffix and render in A_DIM.
    - Accelerator hints are right-aligned in A_DIM.
    - A best-effort footnote occupies the last available row.
    - When operation_active=True everything is dimmed and not interactive.

    Args:
        stdscr:           Root curses window.
        layout:           Geometry dict from _compute_layout().
        actions:          Ordered list of Action descriptors from build_actions().
        action_idx:       Index of the highlighted action.
        focused:          True if panel [D] has keyboard focus.
        operation_active: True while a blocking use-case is running.
        device_name:      Display name for the header line, or None.
        mode_label:       Device mode string for the header, or None.
    """
    rc = layout["right_content_col"]
    rw = layout["right_content_width"]
    top = layout["detail_top"]
    bottom = layout["detail_bottom"]

    if not actions:
        _s(stdscr, top, rc, _clip(t("tui.actions.hint_focus_list"), rw), curses.A_DIM)
        return

    # Optional header row: "ACCIONES — Name (Mode)".
    row_offset = 0
    if device_name:
        header = t("tui.actions.header", name=device_name, mode=mode_label or "")
        h_attr = curses.A_DIM if operation_active else curses.A_BOLD
        _s(stdscr, top + row_offset, rc, _clip(header, rw), h_attr)
        row_offset += 1

    # Reserve the last row for the best-effort footnote when needed.
    has_best_effort = any(a.best_effort for a in actions)
    content_bottom = bottom - 1 if has_best_effort else bottom

    suffix_be       = " " + t("tui.actions.best_effort_suffix")
    suffix_diag_dis = " " + t("tui.actions.disabled_diagnose")
    suffix_gen_dis  = " " + t("tui.actions.disabled_generic")

    for i, action in enumerate(actions):
        row = top + row_offset + i
        if row > content_bottom:
            break

        is_row_focused = focused and (i == action_idx) and not operation_active

        # Build the display label with suffixes.
        label = t(action.label_key)
        if action.best_effort:
            label += suffix_be
        if not action.enabled:
            if action.id == "diagnose":
                label += suffix_diag_dis
            else:
                label += suffix_gen_dis

        # Caret: shape-based focus (accessible in monochrome).
        caret = "> " if is_row_focused else "  "
        line = caret + label

        # Right-aligned accelerator hint.
        hint = f"[{action.accel}]" if action.accel else ""
        hint_len = len(hint)
        # Gap between label area and hint.
        gap = 1 if hint else 0
        max_line_len = rw - hint_len - gap

        # Choose the row attribute.
        if operation_active:
            attr = curses.A_DIM
        elif is_row_focused:
            if colors_available():
                attr = color_pair(PAIR_FOCUS) | curses.A_REVERSE
            else:
                attr = curses.A_REVERSE
        elif not action.enabled:
            attr = curses.A_DIM
        elif action.best_effort:
            if colors_available():
                attr = color_pair(PAIR_STATUS_WARN)
            else:
                attr = curses.A_NORMAL
        else:
            attr = curses.A_NORMAL

        # Draw label.
        _s(stdscr, row, rc, _clip(line, max(0, max_line_len)), attr)

        # Draw accelerator hint right-aligned.
        if hint and rw >= hint_len:
            _s(stdscr, row, rc + rw - hint_len, hint, curses.A_DIM)

    # Best-effort footnote on the last row.
    if has_best_effort and bottom <= layout["detail_bottom"]:
        fn_text = t("tui.actions.best_effort_footnote")
        if colors_available():
            fn_attr = color_pair(PAIR_STATUS_WARN)
        else:
            fn_attr = curses.A_DIM
        _s(stdscr, bottom, rc, _clip(fn_text, rw), fn_attr)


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
