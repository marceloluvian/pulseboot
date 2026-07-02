# -*- coding: utf-8 -*-
"""Text guides for the TUI Guide tab and CLI.

Pure functions that return strings with physical button instructions
grouped by device model. They produce no I/O, do not open curses, and
do not call use cases. Output is ready to render.

Text is fetched from the i18n catalog (catalog.py) to support both
es-MX (default) and en. Spanish output is byte-for-byte identical to
the pre-i18n version.
"""
from __future__ import annotations

from pulseboot.domain.enums import DfuModelGroup
from pulseboot.presentation.i18n.catalog import t


def dfu_enter_guide(group: DfuModelGroup | None = None) -> str:
    """Returns the physical guide text for entering DFU mode.

    If the model group (DfuModelGroup) is known, returns only that group.
    If group is None, returns all groups (iPhone and iPad) so the user
    can choose the one that matches their device.

    iPad groups (D and E) are best-effort with medium confidence: the
    button sequences are the same as their iPhone equivalents but have
    not been validated against real iPad hardware.

    Text comes from the i18n catalog in the active language.
    Produces no I/O; the caller decides how to render the result.
    """
    header = t("guide.dfu_enter.header")
    footer = t("guide.dfu_enter.footer")

    if group is None:
        # No known group: show all groups (iPhone + iPad).
        body = "\n\n".join([
            t("guide.dfu_enter.group_a"),
            t("guide.dfu_enter.group_b"),
            t("guide.dfu_enter.group_c"),
            t("guide.dfu_enter.group_d"),
            t("guide.dfu_enter.group_e"),
        ])
        return header + "\n" + body + footer

    # iPhone groups.
    if group == DfuModelGroup.IPHONE_8_AND_LATER:
        return header + "\n" + t("guide.dfu_enter.group_a") + "\n"
    if group == DfuModelGroup.IPHONE_7:
        return header + "\n" + t("guide.dfu_enter.group_b") + "\n"
    if group == DfuModelGroup.IPHONE_6S_AND_EARLIER:
        return header + "\n" + t("guide.dfu_enter.group_c") + "\n"

    # iPad groups (confidence: medium; not validated against iPad hardware).
    if group == DfuModelGroup.IPAD_FACE_ID:
        return header + "\n" + t("guide.dfu_enter.group_d") + "\n"
    # IPAD_HOME_BUTTON: explicit fallback for the last known group.
    return header + "\n" + t("guide.dfu_enter.group_e") + "\n"


def manual_exit_guide(group: DfuModelGroup | None = None) -> str:
    """Returns the manual exit guide text for leaving recovery or DFU mode.

    If the model group (DfuModelGroup) is known, returns only that group.
    If group is None, returns all groups (iPhone and iPad) so the user
    can choose the one that matches their device.

    iPad groups (D and E) are best-effort with medium confidence: not
    validated against real iPad hardware.

    Text comes from the i18n catalog in the active language.
    Produces no I/O; the caller decides how to render the result.
    """
    header = t("guide.exit.header")
    footer = t("guide.exit.footer")

    if group is None:
        # No known group: show all groups (iPhone + iPad).
        body = "\n\n".join([
            t("guide.exit.group_a"),
            t("guide.exit.group_b"),
            t("guide.exit.group_c"),
            t("guide.exit.group_d"),
            t("guide.exit.group_e"),
        ])
        return header + "\n" + body + footer

    # iPhone groups.
    if group == DfuModelGroup.IPHONE_8_AND_LATER:
        return header + "\n" + t("guide.exit.group_a") + footer
    if group == DfuModelGroup.IPHONE_7:
        return header + "\n" + t("guide.exit.group_b") + footer
    if group == DfuModelGroup.IPHONE_6S_AND_EARLIER:
        return header + "\n" + t("guide.exit.group_c") + footer

    # iPad groups (confidence: medium; not validated against iPad hardware).
    if group == DfuModelGroup.IPAD_FACE_ID:
        return header + "\n" + t("guide.exit.group_d") + footer
    # IPAD_HOME_BUTTON: explicit fallback for the last known group.
    return header + "\n" + t("guide.exit.group_e") + footer
