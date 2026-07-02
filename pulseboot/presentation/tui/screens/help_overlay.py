# -*- coding: utf-8 -*-
"""Help overlay for the TUI (triggered by [?]).

render_help_overlay draws a centered overlay over the current panels
with the full shortcut list. The background remains visible (the screen
is not cleared). The overlay is closed with [?] or Esc.

Text is fetched from the i18n catalog (catalog.py) to support both
es-MX (default) and en. The line list is rebuilt on each call to
render_help_overlay so it reflects the active language at render time.
"""
from __future__ import annotations

import curses

from pulseboot.presentation.i18n.catalog import t
from pulseboot.presentation.tui.colors import (
    color_pair,
    colors_available,
    PAIR_HIGHLIGHT,
    PAIR_SHORTCUT_KEY,
)

# Inner width of the overlay (excluding borders).
_INNER_W = 66
# Total width (with borders: _INNER_W + 2).
_TOTAL_W = _INNER_W + 2

# Unicode box-drawing characters.
_TL, _TR, _BL, _BR = "┌", "┐", "└", "┘"
_H, _V = "─", "│"


def _build_help_lines() -> list:
    """Builds the overlay line list in the active language.

    Called on each render to reflect the correct language. Empty lines
    and separators are the same in all languages.
    """
    sep = "  " + "─" * 60
    return [
        "",
        t("tui.help.nav_header"),
        sep,
        t("tui.help.nav_arrows"),
        t("tui.help.nav_jk"),
        t("tui.help.nav_tab"),
        t("tui.help.nav_lr"),
        t("tui.help.nav_click"),
        t("tui.help.nav_click_note"),
        "",
        t("tui.help.actions_header"),
        sep,
        t("tui.help.action_enter"),
        t("tui.help.action_e"),
        t("tui.help.action_x"),
        t("tui.help.action_d"),
        t("tui.help.action_c"),
        t("tui.help.action_k"),
        t("tui.help.action_k_note"),
        t("tui.help.action_r"),
        t("tui.help.action_l"),
        "",
        t("tui.help.general_header"),
        sep,
        t("tui.help.general_q"),
        t("tui.help.general_quit"),
        t("tui.help.general_ctrlc"),
        t("tui.help.general_esc"),
        "",
        t("tui.help.note"),
        t("tui.help.note2"),
        "",
        t("tui.help.close"),
        "",
        sep,
        t("tui.help.disclaimer1"),
        t("tui.help.disclaimer2"),
        "",
    ]


def render_help_overlay(stdscr: "curses.window") -> None:
    """Draws the help overlay centered on the screen.

    Does not clear the screen; overlays on the existing layout.
    If the terminal is too small for the full overlay, draws as many
    lines as fit without crashing.

    Args:
        stdscr: Root curses window.
    """
    max_y, max_x = stdscr.getmaxyx()

    help_lines = _build_help_lines()
    total_h = len(help_lines) + 2  # +2 for top and bottom borders

    # Center the overlay on screen.
    ov_h = min(total_h, max_y - 2)  # actual overlay height
    ov_w = min(_TOTAL_W, max_x - 2)  # actual overlay width
    start_row = max(0, (max_y - ov_h) // 2)
    start_col = max(0, (max_x - ov_w) // 2)

    inner_w = ov_w - 2  # width excluding borders

    # Border attribute: PAIR_HIGHLIGHT (black on white) or A_REVERSE in monochrome.
    if colors_available():
        border_attr = color_pair(PAIR_HIGHLIGHT)
        key_attr = color_pair(PAIR_SHORTCUT_KEY) | curses.A_BOLD
    else:
        border_attr = curses.A_REVERSE
        key_attr = curses.A_BOLD

    # Overlay row background (same as border attribute).
    content_attr = border_attr

    # --- Top border ---
    _draw_top_border(stdscr, start_row, start_col, ov_w, border_attr)

    # --- Content lines ---
    visible_lines = min(ov_h - 2, len(help_lines))
    for i in range(visible_lines):
        row = start_row + 1 + i
        line = help_lines[i]
        # Fill each row with spaces (borders + content).
        padded = _V + line[:inner_w].ljust(inner_w) + _V
        _s(stdscr, row, start_col, padded[:ov_w], content_attr)

    # --- Bottom border ---
    bottom_row = start_row + ov_h - 1
    if bottom_row < max_y:
        _draw_bottom_border(stdscr, bottom_row, start_col, ov_w, border_attr)


# ---------------------------------------------------------------------------
# Drawing helpers
# ---------------------------------------------------------------------------

def _draw_top_border(
    stdscr: "curses.window",
    row: int,
    col: int,
    width: int,
    attr: int,
) -> None:
    """Draws the top border of the overlay with the title centered."""
    if width < 4:
        return

    title = t("tui.help.title")
    inner = width - 2
    # Center the title in the top border.
    title_len = len(title)
    if title_len > inner:
        title = title[:inner]

    left_fill = (inner - title_len) // 2
    right_fill = inner - title_len - left_fill

    top_line = _TL + (_H * left_fill) + title + (_H * right_fill) + _TR
    _s(stdscr, row, col, top_line[:width], attr)


def _draw_bottom_border(
    stdscr: "curses.window",
    row: int,
    col: int,
    width: int,
    attr: int,
) -> None:
    """Draws the bottom border of the overlay."""
    if width < 2:
        return
    bottom_line = _BL + (_H * (width - 2)) + _BR
    try:
        stdscr.addstr(row, col, bottom_line[:width], attr)
    except curses.error:
        pass


def _s(
    win: "curses.window",
    row: int,
    col: int,
    text: str,
    attr: int = 0,
) -> None:
    """Writes text, silencing the last-cell curses error."""
    try:
        win.addstr(row, col, text, attr)
    except curses.error:
        pass
