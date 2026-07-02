# -*- coding: utf-8 -*-
"""Main Pulseboot TUI: curses event loop, lazydocker style.

TuiApp receives use-case instances from the composition root (main.py)
and presents the multi-panel terminal interface.

Fixed five-region layout:
    [A] Title bar       -- row 0
    [B] Status panel    -- left column (usbmux / iokit sources)
    [C] Devices panel   -- left column (navigable list)
    [D] Detail panel    -- right column (Detail/Guide/Log/Diagnose tabs)
    [E] Shortcut bar    -- second-to-last row
    [F] Status line     -- last row

Dependency injection:
    app = TuiApp(
        detect_uc   = DetectDevicesUseCase(...),
        describe_uc = DescribeDeviceUseCase(...),
        enter_uc    = EnterRecoveryUseCase(...),
        exit_uc     = ExitRecoveryUseCase(...),
        guide_uc    = GuideDfuUseCase(),
        forget_uc   = ForgetDeviceUseCase(...),
    )
    exit_code = app.run()

The TUI never imports Infrastructure and contains no business logic.
Every action delegates to the appropriate use case.
"""
from __future__ import annotations

import curses
import dataclasses
import datetime
import locale
import sys
from typing import Any, Dict, List, Optional, Tuple

from pulseboot.domain.entities import DetectionResult, DeviceDiagnostics, PhysicalDevice, SourceStatus
from pulseboot.domain.enums import DeviceMode
from pulseboot.domain.errors import (
    AmbiguousDeviceError,
    DeviceNotFoundError,
)
from pulseboot.application.errors import (
    DeviceNotPairedError,
    DeviceNotTrustedError,
    TlsHandshakeError,
)
from pulseboot.presentation.cli.formatters import APP_VERSION, APP_NAME
from pulseboot.presentation.guides import dfu_enter_guide, manual_exit_guide
from pulseboot.presentation.i18n.catalog import t, set_lang, get_lang, render_error
from pulseboot.presentation.tui.colors import (
    init_colors,
    colors_available,
    color_pair,
    status_attr,
    PAIR_TITLE,
    PAIR_STATUS_OK,
    PAIR_STATUS_WARN,
    PAIR_STATUS_ERR,
    PAIR_SHORTCUT_KEY,
    PAIR_SHORTCUT_LABEL,
    PAIR_HIGHLIGHT,
    PAIR_FOCUS,
)
from pulseboot.presentation.tui.widgets.status_bar import render_status_bar
from pulseboot.presentation.tui.screens.device_list import (
    render_status_panel,
    render_device_list,
)
from pulseboot.presentation.tui.screens.device_detail import render_detail_panel
from pulseboot.presentation.tui.screens.help_overlay import render_help_overlay
from pulseboot.presentation.tui.screens.device_actions import (
    build_actions,
    first_enabled_index,
    next_enabled_index,
)
# ---------------------------------------------------------------------------
# Layout and behavior constants
# ---------------------------------------------------------------------------

MIN_COLS: int = 80    # minimum supported terminal width
MIN_ROWS: int = 24    # minimum supported terminal height

REFRESH_INTERVAL_MS: int = 1500  # polling interval in milliseconds

# Fixed row count for panel [B] Status (header + usbmux + iokit).
_STATUS_CONTENT_ROWS: int = 3

# Unicode box-drawing characters.
_TL, _TR, _BL, _BR = "┌", "┐", "└", "┘"
_H, _V, _LT, _RT, _TT, _BT, _CR = "─", "│", "├", "┤", "┬", "┴", "┼"


# ---------------------------------------------------------------------------
# TuiApp
# ---------------------------------------------------------------------------

class TuiApp:
    """Pulseboot TUI application with the main curses event loop.

    Receives injected use cases and manages all view state (selection,
    focus, tabs, log, dialogs). Contains no business logic: every action
    delegates to the appropriate use case.
    """

    def __init__(
        self,
        detect_uc: Any,
        describe_uc: Any,
        enter_uc: Any,
        exit_uc: Any,
        guide_uc: Any,
        forget_uc: Any,
        check_pairing_uc: Optional[Any] = None,
        diagnose_uc: Optional[Any] = None,
        copy_udid_uc: Optional[Any] = None,
    ) -> None:
        """Initializes the app with the injected use cases.

        Args:
            detect_uc:        Built DetectDevicesUseCase.
            describe_uc:      Built DescribeDeviceUseCase.
            enter_uc:         Built EnterRecoveryUseCase.
            exit_uc:          Built ExitRecoveryUseCase.
            guide_uc:         Built GuideDfuUseCase.
            forget_uc:        Built ForgetDeviceUseCase.
            check_pairing_uc: Built CheckPairingUseCase.
                              None = disabled (backward compatibility).
            diagnose_uc:      Built DiagnoseDeviceUseCase.
                              None = disabled (backward compatibility).
            copy_udid_uc:     Built CopyUdidUseCase.
                              None = disabled (backward compatibility).
        """
        self._detect_uc = detect_uc
        self._describe_uc = describe_uc
        self._enter_uc = enter_uc
        self._exit_uc = exit_uc
        self._guide_uc = guide_uc
        self._forget_uc = forget_uc
        self._check_pairing_uc = check_pairing_uc
        self._diagnose_uc = diagnose_uc
        self._copy_udid_uc = copy_udid_uc

        # View state (mutable; reset on each session).
        self._devices: List[PhysicalDevice] = []
        self._sources: List[SourceStatus] = []
        self._selected_idx: int = 0
        self._focus: str = "list"         # "list" | "detail"
        self._active_tab: str = "actions" # "actions" | "detail" | "guide" | "log" | "diagnose"
        self._action_idx: int = 0         # highlighted row in the Actions tab
        self._log: List[str] = []
        self._status_msg: str = t("tui.status.initializing")
        self._status_level: str = "ok"
        self._operation_active: bool = False
        self._operation_resets: bool = False   # [q] safety guard while a reset-device op is running
        self._quit_confirm_pending: bool = False
        self._show_help: bool = False
        self._dialog: Optional[Dict] = None    # confirmation dialog state
        self._guide_text: str = ""             # current guide text
        # Cache udid -> (product_type, product_name, paired) to avoid re-enriching on every poll.
        self._enriched_cache: Dict[str, Tuple[Optional[str], Optional[str], Optional[bool]]] = {}
        # Cache udid -> DeviceDiagnostics (or None on failure) to avoid re-querying on every poll.
        self._diagnostics_cache: Dict[str, Optional[DeviceDiagnostics]] = {}
        # Diagnostics for the currently selected device (filled when the tab is opened).
        self._current_diagnostics: Optional[DeviceDiagnostics] = None
        # Device keys (UDID or str(location_id)) that the user explicitly forgot
        # this session. Auto-refresh skips these until [r] is pressed or the device
        # physically disconnects.
        self._excluded_set: set = set()

    # ------------------------------------------------------------------
    # Punto de entrada
    # ------------------------------------------------------------------

    def run(self) -> int:
        """Runs the TUI and returns the exit code.

        Calls curses.wrapper, which handles initscr/endwin and restores
        the terminal if an exception occurs.

        Returns:
            0 on clean exit, 130 on Ctrl-C, 1 on unexpected error.
        """
        # Ensure curses can display Unicode on macOS.
        try:
            locale.setlocale(locale.LC_ALL, "")
        except locale.Error:
            pass  # If this fails, curses still works in ASCII.

        try:
            curses.wrapper(self._main)
            return 0
        except KeyboardInterrupt:
            return 130
        except Exception as exc:
            # curses.wrapper already restored the terminal at this point.
            # Print a human-readable description before returning so the
            # caller is not left with a silent exit code 1.
            print(render_error(exc), file=sys.stderr)
            return 1

    # ------------------------------------------------------------------
    # Bucle principal
    # ------------------------------------------------------------------

    def _main(self, stdscr: "curses.window") -> None:
        """Main loop function passed to curses.wrapper.

        Responsibilities:
        - Initialize colors and curses options.
        - Detect devices on startup.
        - Event cycle: draw -> getch -> process -> repeat.
        - Handle KEY_RESIZE without crashing.
        - Exit cleanly on [q] or when _running = False.
        """
        init_colors()
        curses.curs_set(0)
        curses.noecho()
        curses.cbreak()
        stdscr.keypad(True)
        stdscr.timeout(REFRESH_INTERVAL_MS)

        # Enable mouse support (optional; not all terminals support it).
        try:
            curses.mousemask(curses.ALL_MOUSE_EVENTS | curses.REPORT_MOUSE_POSITION)
        except Exception:
            pass

        # Initial device detection.
        self._auto_refresh()

        running = True
        while running:
            max_y, max_x = stdscr.getmaxyx()

            if max_y < MIN_ROWS or max_x < MIN_COLS:
                stdscr.erase()
                self._draw_too_small(stdscr, max_y, max_x)
                stdscr.refresh()
                key = stdscr.getch()
                if key in (ord("q"), 27):
                    running = False
                elif key == curses.KEY_RESIZE:
                    stdscr.erase()
                continue

            layout = _compute_layout(max_y, max_x)

            stdscr.erase()
            self._draw_all(stdscr, layout)
            stdscr.refresh()

            key = stdscr.getch()

            if key == -1:
                # Polling timeout: silent auto-refresh.
                self._auto_refresh()
                continue

            if key == curses.KEY_RESIZE:
                stdscr.erase()
                continue

            # Mouse events.
            if key == curses.KEY_MOUSE:
                try:
                    _, mx, my, _, bstate = curses.getmouse()
                    self._handle_mouse(mx, my, bstate, layout)
                except Exception:
                    pass
                continue

            # If a dialog is open, only process dialog keys.
            if self._dialog is not None:
                running = self._handle_dialog_key(key, stdscr, layout)
                continue

            # If the help overlay is visible, only Esc / ? closes it.
            if self._show_help:
                if key in (ord("?"), 27):
                    self._show_help = False
                continue

            # Normal key processing.
            running = self._handle_key(key, stdscr, layout)

    # ------------------------------------------------------------------
    # Dibujo
    # ------------------------------------------------------------------

    def _draw_all(self, stdscr: "curses.window", layout: Dict) -> None:
        """Draws all panels and regions of the TUI."""
        max_y, max_x = stdscr.getmaxyx()

        # [A] Title bar.
        self._draw_title_bar(stdscr, max_x)

        # Outer frame and dividers.
        self._draw_frame(stdscr, layout)

        # [B] Status panel.
        render_status_panel(
            stdscr, layout, self._sources,
            focused=(self._focus == "list"),
        )

        # [C] Devices panel.
        render_device_list(
            stdscr, layout,
            self._devices, self._selected_idx,
            focused=(self._focus == "list"),
        )

        # [D] Detail panel.
        device = self._selected_device()
        render_detail_panel(
            stdscr, layout,
            device, self._active_tab,
            self._log, self._guide_text,
            focused=(self._focus == "detail"),
            diagnostics=self._current_diagnostics,
            action_idx=self._action_idx,
            operation_active=self._operation_active,
            diagnose_available=self._diagnose_uc is not None,
            copy_available=self._copy_udid_uc is not None,
        )

        # [E] Shortcut bar.
        self._draw_shortcuts_bar(stdscr, layout)

        # [F] Status line.
        self._draw_status_line(stdscr, layout)

        # Help overlay (drawn on top of everything else).
        if self._show_help:
            render_help_overlay(stdscr)

        # Confirmation dialog (drawn on top of everything else).
        if self._dialog is not None:
            self._draw_dialog(stdscr, layout)

    def _draw_title_bar(self, stdscr: "curses.window", max_x: int) -> None:
        """Draws the title bar [A] (row 0): app name left, version+date right."""
        today = datetime.date.today().isoformat()
        version_str = f"v{APP_VERSION}  {today}"
        left = f" {APP_NAME}"
        # Fill the gap between name and version.
        gap = max_x - len(left) - len(version_str) - 1
        if gap < 1:
            gap = 1
        title = left + " " * gap + version_str

        if colors_available():
            attr = color_pair(PAIR_TITLE)
        else:
            attr = curses.A_REVERSE

        # Fill the entire row.
        _s(stdscr, 0, 0, title[:max_x].ljust(max_x - 1), attr)

    def _draw_frame(self, stdscr: "curses.window", layout: Dict) -> None:
        """Draws the outer frame, the vertical divider, and internal dividers.

        The FULL border of the focused panel (col 0 for "list"; col max_x-1
        for "detail") is drawn in PAIR_FOCUS (cyan) to signal focus visually.
        The inactive panel border and the central divider stay neutral (attr 0).
        In monochrome, A_BOLD replaces cyan.

        Coloring rules:
          - Focused vertical border (|):    focused_attr
          - Corners on the focused side:    focused_attr
          - Junctions on the focused side:  focused_attr
            (|-left for "list"; -| right for "detail")
          - Inactive vertical border (|):   0
          - Central vertical divider (|):   0
          - Shared horizontal lines:        0  (ceiling/floor are shared)
          - Internal horizontal lines:      0  (only the focused-side ends
            carry the attr; horizontal content is neutral)
        """
        ft = layout["frame_top"]
        fb = layout["frame_bottom"]
        dc = layout["divider_col"]
        max_x = layout["max_x"]
        ldr = layout["left_divider_row"]
        rdr = layout["right_divider_row"]

        focus_list = (self._focus == "list")

        # Determine focused vs. unfocused attributes for each side.
        if colors_available():
            left_attr = color_pair(PAIR_FOCUS) if focus_list else 0
            right_attr = 0 if focus_list else color_pair(PAIR_FOCUS)
        else:
            left_attr = curses.A_BOLD if focus_list else 0
            right_attr = 0 if focus_list else curses.A_BOLD

        # ------------------------------------------------------------------
        # Top border (shared ceiling -- horizontal chars neutral; corners
        # belong to the focused side and carry its attribute).
        # ------------------------------------------------------------------
        _s(stdscr, ft, 0, _TL, left_attr)
        for c in range(1, dc):
            _s(stdscr, ft, c, _H)
        _s(stdscr, ft, dc, _TT)          # central junction -- neutral
        for c in range(dc + 1, max_x - 1):
            _s(stdscr, ft, c, _H)
        _s(stdscr, ft, max_x - 1, _TR, right_attr)

        # ------------------------------------------------------------------
        # Bottom border (shared floor -- same logic as the top).
        # ------------------------------------------------------------------
        _s(stdscr, fb, 0, _BL, left_attr)
        for c in range(1, dc):
            _s(stdscr, fb, c, _H)
        _s(stdscr, fb, dc, _BT)          # central junction -- neutral
        for c in range(dc + 1, max_x - 1):
            _s(stdscr, fb, c, _H)
        try:
            stdscr.addstr(fb, max_x - 1, _BR, right_attr)
        except curses.error:
            pass

        # ------------------------------------------------------------------
        # Side borders and the central vertical divider.
        # The central divider (col dc) is always neutral.
        # ------------------------------------------------------------------
        for r in range(ft + 1, fb):
            _s(stdscr, r, 0, _V, left_attr)
            _s(stdscr, r, max_x - 1, _V, right_attr)
            _s(stdscr, r, dc, _V)             # central divider -- neutral

        # ------------------------------------------------------------------
        # Internal horizontal divider for right panel [D].
        # Junction at col dc is neutral (shared center).
        # Junction at col max_x-1 belongs to the right border -> right_attr.
        # ------------------------------------------------------------------
        _s(stdscr, rdr, dc, _LT)             # |- at central column -- neutral
        for c in range(dc + 1, max_x - 1):
            _s(stdscr, rdr, c, _H)
        _s(stdscr, rdr, max_x - 1, _RT, right_attr)   # -| right border

        # ------------------------------------------------------------------
        # Internal horizontal divider for left panels [B]/[C].
        # Junction at col 0 belongs to the left border -> left_attr.
        # Junction at col dc is neutral (shared center).
        # ------------------------------------------------------------------
        _s(stdscr, ldr, 0, _LT, left_attr)   # |- left border
        for c in range(1, dc):
            _s(stdscr, ldr, c, _H)
        _s(stdscr, ldr, dc, _RT)              # -| at central column -- neutral

    def _draw_shortcuts_bar(self, stdscr: "curses.window", layout: Dict) -> None:
        """Draws the shortcut bar [E] with context for the selected device."""
        row = layout["shortcuts_row"]
        max_x = layout["max_x"]
        device = self._selected_device()
        mode = device.mode if device else None
        dfu_var = device.dfu_variant if device else None

        if colors_available():
            key_attr = color_pair(PAIR_SHORTCUT_KEY)
            label_attr = color_pair(PAIR_SHORTCUT_LABEL)
        else:
            key_attr = curses.A_BOLD
            label_attr = curses.A_NORMAL

        render_status_bar(
            stdscr, row, mode, dfu_var,
            operation_active=self._operation_active,
            key_attr=key_attr,
            label_attr=label_attr,
            focus=self._focus,
            active_tab=self._active_tab,
        )

    def _draw_status_line(self, stdscr: "curses.window", layout: Dict) -> None:
        """Draws the status line [F] with the current message."""
        row = layout["status_row"]
        max_x = layout["max_x"]

        # Clear the row.
        try:
            stdscr.move(row, 0)
            stdscr.clrtoeol()
        except curses.error:
            pass

        if not self._status_msg:
            return

        attr = status_attr(self._status_level)
        msg = " " + self._status_msg
        _s(stdscr, row, 0, msg[: max_x - 1], attr)

    # ------------------------------------------------------------------
    # Diálogo de confirmación
    # ------------------------------------------------------------------

    def _draw_dialog(self, stdscr: "curses.window", layout: Dict) -> None:
        """Draws the confirmation dialog centered on the screen."""
        dlg = self._dialog
        max_y = layout["max_y"]
        max_x = layout["max_x"]

        body_lines: List[str] = dlg["body"]
        title = dlg["title"]
        btn_focus = dlg["button_focus"]  # 0=Cancel, 1=Confirm

        # Dialog dimensions.
        # Real rows: top border (1) + empty (1) + body (N) + empty (1)
        #            + buttons (1) + bottom border (1) = N + 5.
        inner_w = min(68, max_x - 4)
        total_h = len(body_lines) + 5
        total_h = min(total_h, max_y - 4)
        total_w = inner_w + 2

        start_row = max(1, (max_y - total_h) // 2)
        start_col = max(0, (max_x - total_w) // 2)

        if colors_available():
            border_attr = color_pair(PAIR_STATUS_WARN)
            content_attr = curses.A_NORMAL
            btn_normal = curses.A_NORMAL
            btn_focused = curses.A_REVERSE
        else:
            border_attr = curses.A_BOLD
            content_attr = curses.A_NORMAL
            btn_normal = curses.A_NORMAL
            btn_focused = curses.A_REVERSE

        # Top border.
        title_str = f" {title} "
        left_fill = (inner_w - len(title_str)) // 2
        right_fill = inner_w - len(title_str) - left_fill
        top_line = _TL + _H * left_fill + title_str + _H * right_fill + _TR
        _s(stdscr, start_row, start_col, top_line[:total_w], border_attr)

        # Content lines.
        current_row = start_row + 1
        _s(stdscr, current_row, start_col, _V + " " * inner_w + _V, content_attr)
        current_row += 1

        visible_body = body_lines[: total_h - 5]
        for line in visible_body:
            if current_row >= start_row + total_h - 1:
                break
            padded = _V + f" {line}"[:inner_w].ljust(inner_w) + _V
            _s(stdscr, current_row, start_col, padded[:total_w], content_attr)
            current_row += 1

        _s(stdscr, current_row, start_col, _V + " " * inner_w + _V, content_attr)
        current_row += 1

        # Button row.
        cancel_label = t("tui.dialog.cancel")
        confirm_label = t("tui.dialog.confirm")
        cancel_attr = btn_focused if btn_focus == 0 else btn_normal
        confirm_attr = btn_focused if btn_focus == 1 else btn_normal

        # Center the buttons within the dialog.
        btn_gap = "    "
        btns_str = cancel_label + btn_gap + confirm_label
        btn_pad = max(0, (inner_w - len(btns_str)) // 2)

        if current_row < start_row + total_h - 1:
            _s(stdscr, current_row, start_col, _V, content_attr)
            col_offset = start_col + 1 + btn_pad
            _s(stdscr, current_row, col_offset, cancel_label, cancel_attr)
            col_offset += len(cancel_label) + len(btn_gap)
            _s(stdscr, current_row, col_offset, confirm_label, confirm_attr)
            _s(stdscr, current_row, start_col + inner_w + 1, _V, content_attr)
            current_row += 1

        # Bottom border.
        bottom_line = _BL + _H * inner_w + _BR
        try:
            stdscr.addstr(current_row, start_col, bottom_line[:total_w], border_attr)
        except curses.error:
            pass

    # ------------------------------------------------------------------
    # Terminal-too-small screen
    # ------------------------------------------------------------------

    def _draw_too_small(
        self, stdscr: "curses.window", max_y: int, max_x: int
    ) -> None:
        """Draws the terminal-too-small message."""
        lines = [
            "",
            t("tui.too_small.line1"),
            t("tui.too_small.line2"),
            "",
            t("tui.too_small.minimum"),
            t("tui.too_small.size", cols=MIN_COLS, rows=MIN_ROWS),
            "",
            t("tui.too_small.actual", cols=max_x, rows=max_y),
            "",
            t("tui.too_small.resize"),
            t("tui.too_small.resize2"),
            "",
            t("tui.too_small.quit"),
            "",
        ]
        box_w = min(34, max(10, max_x))
        box_h = min(len(lines) + 2, max(4, max_y))

        start_row = 0
        start_col = 0

        attr = curses.A_BOLD if not colors_available() else color_pair(PAIR_STATUS_WARN)

        # Top border.
        _s(stdscr, start_row, start_col, _TL + _H * (box_w - 2) + _TR, attr)
        # Content lines.
        for i in range(1, box_h - 1):
            line_idx = i - 1
            content = lines[line_idx] if line_idx < len(lines) else ""
            padded = _V + content[: box_w - 2].ljust(box_w - 2) + _V
            _s(stdscr, i, start_col, padded[: box_w], 0)
        # Bottom border.
        try:
            stdscr.addstr(
                box_h - 1, start_col,
                _BL + _H * (box_w - 2) + _BR, attr,
            )
        except curses.error:
            pass

    # ------------------------------------------------------------------
    # Manejo de teclas
    # ------------------------------------------------------------------

    def _handle_key(
        self,
        key: int,
        stdscr: "curses.window",
        layout: Dict,
    ) -> bool:
        """Processes a key in normal state (no dialog or overlay open).

        Returns:
            False to exit the loop, True to continue.
        """
        # Reset the quit-confirm flag on any key other than [q].
        if key != ord("q"):
            self._quit_confirm_pending = False

        # [q] quit.
        if key == ord("q"):
            if self._operation_active and self._operation_resets:
                if self._quit_confirm_pending:
                    return False  # Segunda pulsación: salir.
                self._quit_confirm_pending = True
                self._set_status(t("tui.status.quit_confirm"), "warn")
                return True
            return False

        # [?] help.
        if key == ord("?"):
            self._show_help = True
            return True

        # [l] switch language.
        if key == ord("l"):
            new_lang = "en" if get_lang() == "es" else "es"
            set_lang(new_lang)
            self._set_status(t("tui.status.lang_changed"), "ok")
            return True

        # [r] refresh.
        if key == ord("r"):
            self._set_status(t("tui.status.refreshing"), "warn")
            # Clear the excluded set so forgotten devices reappear on manual refresh.
            self._excluded_set.clear()
            # Invalidate both caches: stale data (e.g. paired=False after the user
            # accepted Trust) must not persist across an explicit refresh.
            self._enriched_cache.clear()
            self._diagnostics_cache.clear()
            self._auto_refresh()
            return True

        # [Tab] toggle focus.
        if key == ord("\t"):
            self._toggle_focus()
            return True

        # [Esc] return focus to the device list when in the detail panel.
        if key == 27:
            if self._focus == "detail":
                self._focus = "list"
            return True

        # [Enter] navigate list -> actions tab, or dispatch the highlighted action.
        if key in (curses.KEY_ENTER, ord("\n"), ord("\r")):
            if self._focus == "list":
                device = self._selected_device()
                if device is not None:
                    actions = build_actions(
                        mode=device.mode,
                        dfu_variant=device.dfu_variant,
                        has_device=True,
                        diagnose_available=self._diagnose_uc is not None,
                        has_udid=device.udid is not None,
                        copy_available=self._copy_udid_uc is not None,
                    )
                    self._focus = "detail"
                    self._active_tab = "actions"
                    self._action_idx = first_enabled_index(actions)
                return True
            if (
                self._focus == "detail"
                and self._active_tab == "actions"
                and not self._operation_active
            ):
                device = self._selected_device()
                actions = build_actions(
                    mode=device.mode if device else None,
                    dfu_variant=device.dfu_variant if device else None,
                    has_device=device is not None,
                    diagnose_available=self._diagnose_uc is not None,
                    has_udid=(device.udid is not None) if device else False,
                    copy_available=self._copy_udid_uc is not None,
                )
                if 0 <= self._action_idx < len(actions):
                    action = actions[self._action_idx]
                    if action.enabled:
                        self._dispatch_action(action.id, stdscr, layout)
            return True

        # Navigation in the left panel [C].
        if self._focus == "list":
            if key in (curses.KEY_UP, ord("k")):
                self._move_selection(-1)
                self._enrich_selected()
                return True
            if key in (curses.KEY_DOWN, ord("j")):
                self._move_selection(1)
                self._enrich_selected()
                return True

        # Actions menu navigation in the right panel [D] — actions tab only.
        if self._focus == "detail" and self._active_tab == "actions":
            if key in (curses.KEY_UP, ord("k")):
                device = self._selected_device()
                actions = build_actions(
                    mode=device.mode if device else None,
                    dfu_variant=device.dfu_variant if device else None,
                    has_device=device is not None,
                    diagnose_available=self._diagnose_uc is not None,
                    has_udid=(device.udid is not None) if device else False,
                    copy_available=self._copy_udid_uc is not None,
                )
                self._action_idx = next_enabled_index(actions, self._action_idx, -1)
                return True
            if key in (curses.KEY_DOWN, ord("j")):
                device = self._selected_device()
                actions = build_actions(
                    mode=device.mode if device else None,
                    dfu_variant=device.dfu_variant if device else None,
                    has_device=device is not None,
                    diagnose_available=self._diagnose_uc is not None,
                    has_udid=(device.udid is not None) if device else False,
                    copy_available=self._copy_udid_uc is not None,
                )
                self._action_idx = next_enabled_index(actions, self._action_idx, 1)
                return True

        # Tab navigation in the right panel [D].
        if self._focus == "detail":
            if key == curses.KEY_LEFT:
                self._prev_tab()
                return True
            if key == curses.KEY_RIGHT:
                self._next_tab()
                return True

        # Device actions (available regardless of focus panel).
        if not self._operation_active:
            # [e] enter recovery.
            if key == ord("e"):
                device = self._selected_device()
                if device and device.mode == DeviceMode.NORMAL:
                    self._open_dialog_enter(device, stdscr, layout)
                return True

            # [x] exit recovery / DFU.
            if key == ord("x"):
                device = self._selected_device()
                if device and device.mode in (DeviceMode.RECOVERY, DeviceMode.DFU):
                    self._open_dialog_exit(device, stdscr, layout)
                return True

            # [o] forget device (rebound from [k] to avoid conflict with
            # vim-style navigation which already uses k for move-up).
            if key == ord("o"):
                device = self._selected_device()
                if device:
                    self._do_forget(device, stdscr, layout)
                return True

            # [c] copy UDID to the clipboard (any mode; requires a UDID).
            if key == ord("c"):
                device = self._selected_device()
                if device and self._copy_udid_uc is not None:
                    self._do_copy_udid(device)
                return True

        # [d] activate Guide tab.
        if key == ord("d"):
            self._focus = "detail"
            self._active_tab = "guide"
            device = self._selected_device()
            product_name = device.product_name if device else None
            group = self._guide_uc.execute(product_name)
            self._guide_text = dfu_enter_guide(group)
            return True

        return True

    # ------------------------------------------------------------------
    # Manejo del diálogo de confirmación
    # ------------------------------------------------------------------

    def _handle_dialog_key(
        self,
        key: int,
        stdscr: "curses.window",
        layout: Dict,
    ) -> bool:
        """Processes keys inside the confirmation dialog.

        Returns:
            False to exit the loop, True to continue.
        """
        dlg = self._dialog
        if dlg is None:
            return True

        # Esc or [q] cancels the dialog.
        if key in (27, ord("q")):
            self._dialog = None
            return True

        # Tab, left/right arrows: move focus between buttons.
        if key in (ord("\t"), curses.KEY_LEFT, curses.KEY_RIGHT):
            dlg["button_focus"] = 1 - dlg["button_focus"]  # toggle 0/1
            return True

        # Enter: activate the focused button.
        if key in (curses.KEY_ENTER, ord("\n"), ord("\r")):
            btn = dlg["button_focus"]
            callback = dlg.get("on_confirm")
            self._dialog = None
            if btn == 1 and callback is not None:
                # Confirmed: execute the operation.
                callback(stdscr, layout)
            return True

        return True

    # ------------------------------------------------------------------
    # Manejo del ratón
    # ------------------------------------------------------------------

    def _handle_mouse(
        self,
        mx: int,
        my: int,
        bstate: int,
        layout: Dict,
    ) -> None:
        """Handles mouse events for device selection and tab clicks."""
        if not (bstate & curses.BUTTON1_CLICKED):
            return

        list_start = layout["devices_list_start"]
        list_end = layout["devices_list_end"]
        dc = layout["divider_col"]
        tab_row = layout["tab_bar_row"]

        # Click inside the device list [C].
        if list_start <= my <= list_end and 0 <= mx < dc:
            visible_rows = list_end - list_start + 1
            from pulseboot.presentation.tui.screens.device_list import compute_scroll
            scroll = compute_scroll(self._selected_idx, len(self._devices), visible_rows)
            clicked_idx = scroll + (my - list_start)
            if 0 <= clicked_idx < len(self._devices):
                self._selected_idx = clicked_idx
                self._focus = "list"
                self._enrich_selected()

        # Click on the tab bar [D].
        elif my == tab_row and mx > dc:
            rc = layout["right_content_col"]
            # Approximate hit-testing for five tabs with reduced inactive padding.
            # Widths at 80 cols (es-MX, reduced inactive padding):
            #   Actions~10  Detail~9  Guide~6  Bitacora~10  Diagnostico~13
            # These offsets are approximate; keyboard is the primary input.
            col_offset = mx - rc
            if col_offset < 11:
                self._set_active_tab("actions")
            elif col_offset < 21:
                self._set_active_tab("detail")
            elif col_offset < 28:
                self._set_active_tab("guide")
            elif col_offset < 39:
                self._set_active_tab("log")
            else:
                self._set_active_tab("diagnose")
            self._focus = "detail"

    # ------------------------------------------------------------------
    # Actions menu dispatch
    # ------------------------------------------------------------------

    def _dispatch_action(
        self,
        action_id: str,
        stdscr: "curses.window",
        layout: Dict,
    ) -> None:
        """Dispatches the selected action from the Actions menu.

        Maps action IDs from build_actions() to the appropriate handler.
        Only calls Presentation-layer methods (_open_dialog_*, _do_*,
        _set_active_tab); never touches Infrastructure directly.

        Args:
            action_id: Identifier string from Action.id.
            stdscr:    Root curses window (forwarded to dialog/do methods).
            layout:    Geometry dict (forwarded to dialog/do methods).
        """
        device = self._selected_device()

        if action_id == "enter_recovery":
            if device and device.mode == DeviceMode.NORMAL:
                self._open_dialog_enter(device, stdscr, layout)

        elif action_id in ("exit_recovery", "exit_dfu"):
            if device and device.mode in (DeviceMode.RECOVERY, DeviceMode.DFU):
                self._open_dialog_exit(device, stdscr, layout)

        elif action_id == "guide":
            self._focus = "detail"
            self._set_active_tab("guide")

        elif action_id == "diagnose":
            self._focus = "detail"
            self._set_active_tab("diagnose")

        elif action_id == "forget":
            if device:
                self._do_forget(device, stdscr, layout)

        elif action_id == "copy_udid":
            if device:
                self._do_copy_udid(device)

        elif action_id == "refresh":
            self._set_status(t("tui.status.refreshing"), "warn")
            self._excluded_set.clear()
            self._enriched_cache.clear()
            self._diagnostics_cache.clear()
            self._auto_refresh()

    # ------------------------------------------------------------------
    # Diálogos de operaciones que reinician
    # ------------------------------------------------------------------

    def _open_dialog_enter(
        self,
        device: PhysicalDevice,
        stdscr: "curses.window",
        layout: Dict,
    ) -> None:
        """Opens the confirmation dialog for entering recovery mode."""
        mode_attr_label = device.mode.value
        device_name = _device_display_name(device)

        body = t("tui.dialog.enter.body").splitlines()
        body += ["", t("tui.dialog.device_line", name=device_name, mode=mode_attr_label)]

        def on_confirm(stdscr_: "curses.window", layout_: Dict) -> None:
            self._do_enter_recovery(device, stdscr_, layout_)

        self._dialog = {
            "title": t("tui.dialog.title"),
            "body": body,
            "button_focus": 0,   # default focus on Cancel (safer default for destructive ops)
            "on_confirm": on_confirm,
        }

    def _open_dialog_exit(
        self,
        device: PhysicalDevice,
        stdscr: "curses.window",
        layout: Dict,
    ) -> None:
        """Opens the confirmation dialog for exiting recovery or DFU mode."""
        device_name = _device_display_name(device)
        mode_label = device.mode.value

        if device.mode == DeviceMode.RECOVERY:
            op_desc = t("tui.dialog.exit_recovery.desc")
            warning = t("tui.dialog.exit_recovery.warning")
        else:
            dfu_var = device.dfu_variant.value if device.dfu_variant else "DFU"
            op_desc = t("tui.dialog.exit_dfu.desc")
            warning = t("tui.dialog.exit_dfu.warning")
            mode_label = f"DFU — {dfu_var}"

        body = [op_desc, ""]
        body += warning.splitlines()
        body += ["", t("tui.dialog.device_line", name=device_name, mode=mode_label)]

        def on_confirm(stdscr_: "curses.window", layout_: Dict) -> None:
            self._do_exit_recovery(device, stdscr_, layout_)

        self._dialog = {
            "title": t("tui.dialog.title"),
            "body": body,
            "button_focus": 0,  # default focus on Cancel
            "on_confirm": on_confirm,
        }

    # ------------------------------------------------------------------
    # Ejecución de operaciones
    # ------------------------------------------------------------------

    def _do_enter_recovery(
        self,
        device: PhysicalDevice,
        stdscr: "curses.window",
        layout: Dict,
    ) -> None:
        """Runs EnterRecoveryUseCase with progress state in the TUI."""
        self._set_status(t("tui.op.enter.progress"), "warn")
        self._operation_active = True
        self._operation_resets = True

        # Redraw to show progress before blocking.
        stdscr.erase()
        self._draw_all(stdscr, layout)
        stdscr.refresh()

        now = datetime.datetime.now().strftime("%H:%M:%S")
        try:
            self._enter_uc.execute(udid=device.udid)
            self._set_status(t("tui.op.enter.success"), "ok")
            self._log_add(t("tui.op.enter.log_ok", time=now))
        except DeviceNotPairedError as exc:
            self._set_status(t("tui.op.enter.error.not_paired_status"), "err")
            self._log_add(t("tui.op.enter.error.not_paired_log", time=now))
        except DeviceNotTrustedError:
            self._set_status(t("tui.op.enter.error.not_trusted_status"), "err")
            self._log_add(t("tui.op.enter.error.not_trusted_log", time=now))
        except TlsHandshakeError:
            self._set_status(t("tui.op.enter.error.tls_status"), "err")
            self._log_add(t("tui.op.enter.error.tls_log", time=now))
        except Exception as exc:
            # Translate via message_key if the error carries one; otherwise use str(exc).
            self._set_status(f"Error: {render_error(exc)}", "err")
            self._log_add(t("tui.op.enter.error.generic_log", time=now, exc=exc))
        finally:
            self._operation_active = False
            self._operation_resets = False

        # Post-operation auto-refresh.
        # Save the operation result before refreshing so that error messages
        # are not silenced by the poll status update.
        op_msg = self._status_msg
        op_level = self._status_level
        self._auto_refresh()
        if op_level in ("err", "warn"):
            self._set_status(op_msg, op_level)

    def _do_exit_recovery(
        self,
        device: PhysicalDevice,
        stdscr: "curses.window",
        layout: Dict,
    ) -> None:
        """Runs ExitRecoveryUseCase with progress state in the TUI."""
        is_dfu = device.mode == DeviceMode.DFU
        if is_dfu:
            progress_msg = t("tui.op.exit.progress_dfu")
            # For DFU: activate the Guide tab immediately so the user sees
            # manual exit steps while the use case attempts the software exit.
            group = self._guide_uc.execute(device.product_name)
            self._guide_text = manual_exit_guide(group)
            self._active_tab = "guide"
            self._focus = "detail"
        else:
            progress_msg = t("tui.op.exit.progress_recovery")

        self._set_status(progress_msg, "warn")
        self._operation_active = True
        self._operation_resets = True

        # Redraw before blocking.
        stdscr.erase()
        self._draw_all(stdscr, layout)
        stdscr.refresh()

        now = datetime.datetime.now().strftime("%H:%M:%S")
        try:
            exit_result = self._exit_uc.execute(device)
            # Render the result message in the active language.
            msg = t(exit_result.message_key, **exit_result.params)
            if exit_result.success:
                if is_dfu:
                    self._set_status(t("tui.op.exit.success_dfu_status"), "ok")
                    self._log_add(t("tui.op.exit.log_ok_dfu", time=now))
                else:
                    self._set_status(t("tui.op.exit.success_recovery_status"), "ok")
                    self._log_add(t("tui.op.exit.log_ok_recovery", time=now))
            else:
                self._set_status(t("tui.op.exit.error_status"), "err")
                mode_label = "DFU" if is_dfu else "recovery"
                self._log_add(t("tui.op.exit.log_fail", time=now, mode=mode_label, msg=msg))
                # Show manual exit guide when the software attempt failed.
                group = self._guide_uc.execute(device.product_name)
                self._guide_text = manual_exit_guide(group)
                self._active_tab = "guide"
                self._focus = "detail"
        except Exception as exc:
            # Translate via message_key if the error carries one; otherwise use str(exc).
            self._set_status(f"Error: {render_error(exc)}", "err")
            self._log_add(t("tui.op.exit.log_error", time=now, exc=exc))
        finally:
            self._operation_active = False
            self._operation_resets = False

        # Preserve the operation result message across the auto-refresh.
        op_msg = self._status_msg
        op_level = self._status_level
        self._auto_refresh()
        if op_level in ("err", "warn"):
            self._set_status(op_msg, op_level)

    def _do_forget(
        self,
        device: PhysicalDevice,
        stdscr: "curses.window",
        layout: Dict,
    ) -> None:
        """Runs ForgetDeviceUseCase: removes the device from the view."""
        self._set_status(t("tui.op.forget.progress"), "warn")

        # Register the device in the excluded set BEFORE removing it from the
        # list so that the next auto-poll does not re-add it to the view.
        key = _device_key(device)
        if key is not None:
            self._excluded_set.add(key)

        # Remove immediately from the view list.
        device_name = _device_display_name(device)
        if self._selected_idx < len(self._devices):
            self._devices.pop(self._selected_idx)
        # Adjust selection.
        if self._devices:
            self._selected_idx = min(self._selected_idx, len(self._devices) - 1)
        else:
            self._selected_idx = 0

        now = datetime.datetime.now().strftime("%H:%M:%S")
        forget_result = self._forget_uc.execute(device.location_id)
        # Render the result message in the active language.
        msg = t(forget_result.message_key, **forget_result.params)

        if forget_result.success:
            self._set_status(t("tui.op.forget.success_status"), "ok")
            self._log_add(t("tui.op.forget.success_log", time=now, name=device_name))
        else:
            self._set_status(t("tui.op.forget.warn_status"), "warn")
            self._log_add(t("tui.op.forget.warn_log", time=now, name=device_name, msg=msg))

        # If the list is now empty, switch to the detail tab to show the empty state.
        if not self._devices:
            self._active_tab = "detail"

    def _do_copy_udid(self, device: PhysicalDevice) -> None:
        """Runs CopyUdidUseCase and reports the outcome in the status line.

        Instant action: no dialog, no reboot, no blocking progress state.
        The use case never raises; a missing UDID or clipboard failure is
        reported as an error status message.
        """
        if self._copy_udid_uc is None:
            self._set_status(t("tui.status.copy_failed"), "err")
            return

        if self._copy_udid_uc.execute(device):
            self._set_status(t("tui.status.udid_copied"), "ok")
        else:
            self._set_status(t("tui.status.copy_failed"), "err")

    # ------------------------------------------------------------------
    # Auto-refresco y enriquecimiento
    # ------------------------------------------------------------------

    def _auto_refresh(self) -> None:
        """Runs DetectDevicesUseCase and updates the view state.

        If the device list changes from the previous cycle, updates the
        status line. Applies the enrichment cache to avoid losing
        product_type/product_name across polls. Never raises: detection
        errors degrade the view without crashing.
        """
        try:
            result = self._detect_uc.execute()
        except Exception:
            self._set_status(t("tui.status.error_detect"), "err")
            return

        new_devices = list(result.devices)
        new_sources = list(result.sources)

        # Maintain the excluded set: drop keys that are no longer physically
        # detected. When a device disconnects, its key leaves the set so that
        # re-plugging it will show the device again without requiring [r].
        detected_keys: set = {_device_key(d) for d in new_devices}
        detected_keys.discard(None)
        self._excluded_set.intersection_update(detected_keys)

        # Filter out devices the user explicitly forgot this session.
        new_devices = [d for d in new_devices if _device_key(d) not in self._excluded_set]

        # Re-apply enrichment cache.
        new_devices = self._apply_enrichment_cache(new_devices)

        # Adjust selection if the list changed.
        if self._devices and self._selected_idx < len(self._devices):
            old_selected_udid = self._devices[self._selected_idx].udid
        else:
            old_selected_udid = None

        self._devices = new_devices
        self._sources = new_sources

        # Keep the selection on the same device if it is still in the list.
        if old_selected_udid and new_devices:
            for i, d in enumerate(new_devices):
                if d.udid == old_selected_udid:
                    self._selected_idx = i
                    break
            else:
                # The previously selected device disappeared.
                self._selected_idx = max(0, min(self._selected_idx, len(new_devices) - 1))
        elif new_devices:
            self._selected_idx = max(0, min(self._selected_idx, len(new_devices) - 1))
        else:
            self._selected_idx = 0

        # Update the status line from the detection result.
        if not self._operation_active:
            self._update_status_from_result(result)

        # Enrich the newly selected device if applicable.
        self._enrich_selected()

    def _apply_enrichment_cache(
        self, devices: List[PhysicalDevice]
    ) -> List[PhysicalDevice]:
        """Re-applies the enrichment cache to a fresh device list.

        Restores product_type, product_name, and paired from the cache
        to avoid losing enriched data when periodic detection returns a
        new list of objects.
        """
        result = []
        for d in devices:
            if d.udid and d.udid in self._enriched_cache:
                pt, pn, paired = self._enriched_cache[d.udid]
                result.append(dataclasses.replace(
                    d, product_type=pt, product_name=pn, paired=paired,
                ))
            else:
                result.append(d)
        return result

    def _enrich_selected(self) -> None:
        """Enriches the selected device if it is Normal and not yet cached.

        Calls DescribeDeviceUseCase (product/type) and, if available,
        CheckPairingUseCase (pair record). The result is stored in the
        cache to avoid repeating the query on every polling cycle.
        """
        device = self._selected_device()
        if device is None:
            return
        if device.mode != DeviceMode.NORMAL:
            return
        if device.udid is None:
            return
        if device.udid in self._enriched_cache:
            return  # Already enriched.

        enriched = self._describe_uc.execute(device)
        # Check the pair record if the use case is available.
        if self._check_pairing_uc is not None:
            enriched = self._check_pairing_uc.execute(enriched)
        self._enriched_cache[enriched.udid] = (
            enriched.product_type,
            enriched.product_name,
            enriched.paired,
        )
        # Update the device in the list.
        if 0 <= self._selected_idx < len(self._devices):
            self._devices[self._selected_idx] = enriched

        # Refresh the guide text if the Guide tab is active.
        if self._active_tab == "guide":
            group = self._guide_uc.execute(enriched.product_name)
            self._guide_text = dfu_enter_guide(group)

    def _update_status_from_result(self, result: DetectionResult) -> None:
        """Updates the status line [F] from a DetectionResult."""
        # Check if any source is down (takes priority over device count messages).
        downed = [s for s in result.sources if not s.available]
        if downed:
            name = downed[0].name
            if name == "usbmux":
                self._set_status(t("tui.status.warn_usbmux"), "warn")
            else:
                self._set_status(t("tui.status.warn_iokit"), "warn")
            return

        n = len(result.devices)
        if n == 0:
            self._set_status(t("tui.status.no_devices"), "ok")
        elif n == 1:
            self._set_status(t("tui.status.one_device"), "ok")
        else:
            idx = self._selected_idx + 1
            self._set_status(t("tui.status.nth_device", idx=idx, n=n), "ok")

    # ------------------------------------------------------------------
    # Helpers de navegación
    # ------------------------------------------------------------------

    def _toggle_focus(self) -> None:
        """Toggles focus between panels [C] and [D]."""
        if self._focus == "list":
            self._focus = "detail"
        else:
            self._focus = "list"

    def _move_selection(self, delta: int) -> None:
        """Moves the selection in the list by +-delta positions.

        When the device changes, updates _current_diagnostics from the
        cache if the Diagnose tab is active.
        """
        if not self._devices:
            return
        self._selected_idx = (self._selected_idx + delta) % len(self._devices)
        # Update the status line with the new index.
        n = len(self._devices)
        if n > 1:
            self._set_status(
                t("tui.status.nth_device", idx=self._selected_idx + 1, n=n), "ok"
            )
        # Refresh diagnostics if the Diagnose tab is active.
        if self._active_tab == "diagnose":
            self._load_diagnostics_for_selected()

    def _prev_tab(self) -> None:
        """Switches to the previous tab (cycles through 5 tabs)."""
        tabs = ("actions", "detail", "guide", "log", "diagnose")
        idx = tabs.index(self._active_tab) if self._active_tab in tabs else 0
        self._set_active_tab(tabs[(idx - 1) % len(tabs)])

    def _next_tab(self) -> None:
        """Switches to the next tab (cycles through 5 tabs)."""
        tabs = ("actions", "detail", "guide", "log", "diagnose")
        idx = tabs.index(self._active_tab) if self._active_tab in tabs else 0
        self._set_active_tab(tabs[(idx + 1) % len(tabs)])

    def _set_active_tab(self, tab: str) -> None:
        """Sets the active tab and updates derived data if needed.

        For "guide": recomputes the guide text for the current device.
        For "diagnose": loads diagnostics on demand (cached by UDID).
        """
        self._active_tab = tab
        if tab == "guide":
            device = self._selected_device()
            product_name = device.product_name if device else None
            group = self._guide_uc.execute(product_name)
            if device and device.mode in (DeviceMode.RECOVERY, DeviceMode.DFU):
                self._guide_text = manual_exit_guide(group)
            else:
                self._guide_text = dfu_enter_guide(group)
        elif tab == "diagnose":
            self._load_diagnostics_for_selected()

    def _load_diagnostics_for_selected(self) -> None:
        """Loads diagnostics for the selected device on demand.

        Checks the cache (_diagnostics_cache) first to avoid re-calling
        lockdown if diagnostics were already fetched this session.
        If diagnose_uc is unavailable or the device is not Normal, sets
        _current_diagnostics = None (the tab renders an appropriate notice
        without calling the use case unnecessarily).
        """
        device = self._selected_device()
        if device is None or device.mode != DeviceMode.NORMAL or device.udid is None:
            self._current_diagnostics = None
            return
        if self._diagnose_uc is None:
            self._current_diagnostics = None
            return
        udid = device.udid
        if udid in self._diagnostics_cache:
            self._current_diagnostics = self._diagnostics_cache[udid]
            return
        # Real use-case call (blocking but bounded; best-effort).
        diagnostics = self._diagnose_uc.execute(device)
        self._diagnostics_cache[udid] = diagnostics
        self._current_diagnostics = diagnostics

    # ------------------------------------------------------------------
    # Helpers de estado
    # ------------------------------------------------------------------

    def _selected_device(self) -> Optional[PhysicalDevice]:
        """Returns the selected PhysicalDevice, or None if the list is empty."""
        if not self._devices or self._selected_idx < 0:
            return None
        if self._selected_idx >= len(self._devices):
            return None
        return self._devices[self._selected_idx]

    def _set_status(self, msg: str, level: str) -> None:
        """Updates the message and level of the status line [F]."""
        self._status_msg = msg
        self._status_level = level

    def _log_add(self, entry: str) -> None:
        """Appends an entry to the Log tab history."""
        self._log.append(entry)


# ---------------------------------------------------------------------------
# Funciones de layout y utilidades del módulo
# ---------------------------------------------------------------------------

def _compute_layout(max_y: int, max_x: int) -> Dict:
    """Computes layout coordinates for the given terminal dimensions.

    Assumes max_y >= MIN_ROWS and max_x >= MIN_COLS. If called with
    smaller values, some fields may be negative (the caller must check
    the size before calling).
    """
    # Left column width: ~28% clamped to 20..28 columns.
    left_w = max(20, min(28, max_x * 28 // 100))

    frame_bottom = max_y - 3
    shortcuts_row = max_y - 2
    status_row = max_y - 1

    # Panel [B] Status rows (content inside the frame).
    status_header_row = 2   # "STATUS"
    status_usbmux_row = 3   # "usbmux: ..."
    status_iokit_row = 4    # "iokit:  ..."

    # Internal dividers.
    left_divider_row = 5    # |----|  separates [B] from [C]
    devices_header_row = 6  # "DEVICES"
    devices_list_start = 7  # first list item row
    devices_list_end = frame_bottom - 1  # last visible list item row

    # Panel [D].
    right_divider_row = 4   # |----| inside the right panel (below tab bar)
    tab_bar_row = 2          # tab bar row
    detail_top = 5           # first content row of the detail panel
    detail_bottom = frame_bottom - 1

    # Content dimensions.
    left_content_col = 1
    left_content_width = left_w - 1

    right_content_col = left_w + 1
    right_content_width = max_x - left_w - 2

    return {
        "max_y": max_y,
        "max_x": max_x,
        "frame_top": 1,
        "frame_bottom": frame_bottom,
        "shortcuts_row": shortcuts_row,
        "status_row": status_row,
        "divider_col": left_w,
        # Panel B
        "status_header_row": status_header_row,
        "status_usbmux_row": status_usbmux_row,
        "status_iokit_row": status_iokit_row,
        # Panel C
        "left_divider_row": left_divider_row,
        "devices_header_row": devices_header_row,
        "devices_list_start": devices_list_start,
        "devices_list_end": devices_list_end,
        # Panel D
        "right_divider_row": right_divider_row,
        "tab_bar_row": tab_bar_row,
        "detail_top": detail_top,
        "detail_bottom": detail_bottom,
        # Left content
        "left_content_col": left_content_col,
        "left_content_width": left_content_width,
        # Right content
        "right_content_col": right_content_col,
        "right_content_width": right_content_width,
    }


def _device_display_name(device: PhysicalDevice) -> str:
    """Returns the display name of a device for use in dialogs."""
    if device.product_name:
        return device.product_name
    if device.product_type:
        return device.product_type
    if device.udid and len(device.udid) > 10:
        return device.udid[:8] + "..."
    if device.udid:
        return device.udid
    return t("tui.device.name_fallback")


def _device_key(device: PhysicalDevice) -> "Optional[str]":
    """Returns the exclusion-set key for a device.

    Prefers the UDID (stable across polls). Falls back to str(location_id)
    for Recovery/DFU devices that do not expose a UDID. Returns None if
    neither field is available (device cannot be tracked for exclusion).
    """
    if device.udid:
        return device.udid
    if device.location_id is not None:
        return str(device.location_id)
    return None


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
