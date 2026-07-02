# -*- coding: utf-8 -*-
"""Use case: determine the model group for the DFU entry button guide.

Uses the pure domain function group_for_dfu_guide to classify the device model
into a DfuModelGroup (IPHONE_8_AND_LATER, IPHONE_7, or IPHONE_6S_AND_EARLIER).

The guide TEXT (step-by-step button instructions) is rendered by
presentation/guides.py; this use case only returns the model group.
Separating data from text lets the same group be displayed in both CLI and TUI
without duplicating copy.

No injected ports: classification is a pure domain function and requires no
hardware access or adapter.
"""
from __future__ import annotations

import logging

from pulseboot.domain.enums import DfuModelGroup
from pulseboot.domain.rules import group_for_dfu_guide

_logger = logging.getLogger(__name__)


class GuideDfuUseCase:
    """Determines the device model group for the DFU button guide.

    No injected ports: all logic is pure (domain). Classification is best-effort;
    if the product name is not recognized, returns IPHONE_8_AND_LATER as the
    safe default (most common in current devices).
    """

    def __init__(self) -> None:
        """Initializes the use case. No ports required."""

    def execute(self, product_name: str | None) -> DfuModelGroup:
        """Returns the model group for selecting the DFU button sequence.

        Delegates to domain.rules.group_for_dfu_guide. If product_name is None
        or the model is not recognized, returns IPHONE_8_AND_LATER.

        Args:
            product_name: commercial name of the device (e.g. "iPhone 15 Pro")
                          or None if unknown.

        Returns:
            DfuModelGroup indicating the button sequence to display.
        """
        group = group_for_dfu_guide(product_name)
        _logger.debug(
            "guide_dfu: product_name=%r -> grupo=%s",
            product_name,
            group.value,
        )
        return group
