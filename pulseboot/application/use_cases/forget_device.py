# -*- coding: utf-8 -*-
"""Use case: attempt USB re-enumeration for a device (best-effort).

Attempts USB re-enumeration of the device by its locationID through
UsbEnumerator. This is a supplementary attempt that accompanies the
"forget" action in the TUI; cleaning the visual list is the responsibility
of Presentation, not of this use case.

Returns an OperationResult with (success, message_key, params). Presentation
renders the message with t(result.message_key, **result.params) in the active
language. Application does NOT import the i18n catalog; it only transports the
key as an opaque string.

Scope note: there is no --forget CLI flag; "forget" is a TUI-only action.
"""
from __future__ import annotations

import logging

from pulseboot.application.ports import UsbEnumerator
from pulseboot.application.results import OperationResult

_logger = logging.getLogger(__name__)


class ForgetDeviceUseCase:
    """Attempts USB re-enumeration of a device by its locationID.

    Only performs the protocol part (best-effort USB re-enumeration).
    Clearing view state is the responsibility of Presentation (TUI).

    Receives UsbEnumerator by injection. Never raises.
    """

    def __init__(self, usb_enumerator: UsbEnumerator) -> None:
        """Initializes the use case with the injected port.

        Args:
            usb_enumerator: port for low-level USB re-enumeration.
        """
        self._usb_enumerator = usb_enumerator

    def execute(self, location_id: int | None) -> OperationResult:
        """Attempts USB re-enumeration of the device.

        Calls reenumerate(location_id). If location_id is None there is nothing
        to attempt and OperationResult(success=False, ...) is returned.

        Args:
            location_id: USB locationID of the device, or None if unknown.

        Returns:
            OperationResult with success, message_key and params. Presentation
            renders the message with t(result.message_key, **result.params).
            Never raises.
              success=True  -> re-enumeration attempt was emitted.
              success=False -> attempt could not be made or was not possible.
        """
        if location_id is None:
            _logger.debug("forget_device: location_id es None; no se intenta re-enumerar.")
            return OperationResult(success=False, message_key="forget.no_location")

        reenumerated = self._usb_enumerator.reenumerate(location_id)
        if reenumerated:
            _logger.info(
                "forget_device: re-enumeración emitida para location_id=%s.",
                location_id,
            )
            return OperationResult(success=True, message_key="forget.ok")

        _logger.warning(
            "forget_device: re-enumeración no fue posible para location_id=%s.",
            location_id,
        )
        return OperationResult(success=False, message_key="forget.fail")
