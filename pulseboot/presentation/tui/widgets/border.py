# -*- coding: utf-8 -*-
"""Titled box widget for the TUI.

Draws a rectangle with a Unicode box-drawing border on a curses window
(or sub-window). The title is placed in the top border, truncated with
'...' if it does not fit.

Produces no I/O outside curses; does not call use cases; does not
import Infrastructure. Pure render.

Box-drawing characters used:
    Corners:        ┌  ┐  └  ┘
    Horizontal:     ─
    Vertical:       │
    Junctions:      ├  ┤  ┬  ┴  ┼
"""
from __future__ import annotations

import curses
from typing import Optional


# ---------------------------------------------------------------------------
# Unicode box-drawing character constants
# ---------------------------------------------------------------------------

_CH_H = "─"   # horizontal
_CH_V = "│"   # vertical
_CH_TL = "┌"  # top-left corner
_CH_TR = "┐"  # top-right corner
_CH_BL = "└"  # bottom-left corner
_CH_BR = "┘"  # bottom-right corner
_CH_LT = "├"  # left junction (T pointing right)
_CH_RT = "┤"  # right junction (T pointing left)
_CH_TT = "┬"  # top junction (T pointing down)
_CH_BT = "┴"  # bottom junction (T pointing up)
_CH_CR = "┼"  # cross


def draw_border(
    win: "curses.window",
    title: str = "",
    title_attr: int = 0,
    border_attr: int = 0,
    focused: bool = False,
) -> None:
    """Draws a box border with an optional title on the given window.

    Fills the entire window (0,0 .. max_y-1, max_x-1). The title is
    placed in the top border, truncated with '...' if it does not fit.
    If the window is too small (fewer than 2 rows or 2 columns) nothing
    is drawn to avoid curses errors.

    Args:
        win:         curses window to draw on.
        title:       title text (may be empty).
        title_attr:  curses attribute for the title text.
        border_attr: curses attribute for the border characters.
        focused:     if True, applies A_BOLD to the border to signal focus.
    """
    max_y, max_x = win.getmaxyx()
    if max_y < 2 or max_x < 2:
        return

    if focused:
        border_attr = border_attr | curses.A_BOLD

    # --- Top border ---
    _safe_addstr(win, 0, 0, _CH_TL, border_attr)
    _safe_addstr(win, 0, max_x - 1, _CH_TR, border_attr)
    for col in range(1, max_x - 1):
        _safe_addstr(win, 0, col, _CH_H, border_attr)

    # Embed title in top border.
    if title:
        _draw_title_in_top_border(win, title, title_attr, border_attr, max_x)

    # --- Bottom border ---
    _safe_addstr(win, max_y - 1, 0, _CH_BL, border_attr)
    for col in range(1, max_x - 1):
        _safe_addstr(win, max_y - 1, col, _CH_H, border_attr)
    # Bottom-right corner: avoid the exception on the last cell.
    try:
        win.addstr(max_y - 1, max_x - 1, _CH_BR, border_attr)
    except curses.error:
        pass

    # --- Side borders ---
    for row in range(1, max_y - 1):
        _safe_addstr(win, row, 0, _CH_V, border_attr)
        _safe_addstr(win, row, max_x - 1, _CH_V, border_attr)


def draw_hline(
    win: "curses.window",
    row: int,
    attr: int = 0,
    left_char: str = _CH_LT,
    right_char: str = _CH_RT,
) -> None:
    """Draws a horizontal divider at the given row.

    Uses ├ and ┤ at the ends (junctions) and ─ inside. Useful for
    separating panel [B] Status from panel [C] Devices within the
    left column.
    """
    max_y, max_x = win.getmaxyx()
    if row <= 0 or row >= max_y - 1 or max_x < 2:
        return

    _safe_addstr(win, row, 0, left_char, attr)
    for col in range(1, max_x - 1):
        _safe_addstr(win, row, col, _CH_H, attr)
    _safe_addstr(win, row, max_x - 1, right_char, attr)


def draw_vline(
    win: "curses.window",
    col: int,
    start_row: int = 0,
    end_row: Optional[int] = None,
    attr: int = 0,
    top_char: str = _CH_TT,
    bottom_char: str = _CH_BT,
) -> None:
    """Draws a vertical line at the given column.

    Uses ┬ and ┴ at the ends and │ inside. Useful for separating the
    left column (panels B+C) from the right panel (D).
    """
    max_y, max_x = win.getmaxyx()
    if end_row is None:
        end_row = max_y - 1
    if col <= 0 or col >= max_x - 1:
        return

    if start_row == 0:
        _safe_addstr(win, start_row, col, top_char, attr)
    else:
        _safe_addstr(win, start_row, col, _CH_V, attr)

    for row in range(start_row + 1, end_row):
        _safe_addstr(win, row, col, _CH_V, attr)

    if end_row == max_y - 1:
        _safe_addstr(win, end_row, col, bottom_char, attr)
    else:
        _safe_addstr(win, end_row, col, _CH_V, attr)


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _safe_addstr(
    win: "curses.window",
    row: int,
    col: int,
    text: str,
    attr: int = 0,
) -> None:
    """Calls win.addstr, silencing the curses error on the last cell.

    curses raises curses.error when writing to the last cell (max_y-1,
    max_x-1) because it tries to move the cursor past it. Silenced here
    to avoid aborting the render.
    """
    try:
        win.addstr(row, col, text, attr)
    except curses.error:
        pass


def _truncate_title(title: str, max_len: int) -> str:
    """Truncates title to max_len characters, appending '...' if cut."""
    if max_len <= 0:
        return ""
    if len(title) <= max_len:
        return title
    if max_len <= 1:
        return title[:max_len]
    return title[: max_len - 1] + "…"


def _draw_title_in_top_border(
    win: "curses.window",
    title: str,
    title_attr: int,
    border_attr: int,
    max_x: int,
) -> None:
    """Embeds the title in the already-drawn top border.

    The title is placed at position (0, 2) with one space of padding on
    each side: " TITLE ". Available width is max_x - 4 (2 corners +
    2 padding spaces). If there is no space, the title is omitted.
    """
    available = max_x - 4  # corners (2) + padding spaces (2)
    if available <= 0:
        return

    truncated = _truncate_title(title, available)
    padded = " " + truncated + " "

    _safe_addstr(win, 0, 2, padded, title_attr)
