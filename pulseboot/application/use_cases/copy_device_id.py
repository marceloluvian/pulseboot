# -*- coding: utf-8 -*-
"""Use case: copy the UDID of a device to the system clipboard.

Delegates the actual write to ClipboardPort. Pure convenience action: it
does not touch the device, does not reboot anything, and has no side
effects beyond the host clipboard.

This use case NEVER raises: a missing device/UDID or any port failure
degrades to False (best-effort, same contract as CheckPairingUseCase).
"""
from __future__ import annotations

import logging
from typing import Optional

from pulseboot.application.ports import ClipboardPort
from pulseboot.domain.entities import PhysicalDevice

_logger = logging.getLogger(__name__)


class CopyUdidUseCase:
    """Copies the UDID of the selected device to the clipboard.

    Applies to any device mode as long as the UDID is known (Recovery/DFU
    devices may expose no serial, in which case there is nothing to copy).

    Never raises. Receives ClipboardPort by injection.
    """

    def __init__(self, clipboard_port: ClipboardPort) -> None:
        """Initializes the use case with the injected port.

        Args:
            clipboard_port: clipboard writer; its write_text method already
                            has a "never raises" contract (returns False).
        """
        self._clipboard_port = clipboard_port

    def execute(self, device: Optional[PhysicalDevice]) -> bool:
        """Copies device.udid to the clipboard and reports the outcome.

        Args:
            device: selected device, in any mode. May be None.

        Returns:
            True if the UDID was written to the clipboard; False when there
            is no device, the UDID is unknown, or the write failed.
        """
        if device is None or device.udid is None:
            _logger.debug("copy_udid: sin dispositivo o sin UDID; nada que copiar")
            return False

        # write_text has a "never raises" contract; wrap defensively anyway
        # so a port contract violation cannot crash the caller.
        try:
            ok = bool(self._clipboard_port.write_text(device.udid))
        except Exception as exc:
            _logger.debug(
                "copy_udid: write_text levanto una excepcion "
                "(violacion de contrato); degradando a False. exc=%s",
                exc,
            )
            return False

        _logger.debug("copy_udid: udid=%s -> ok=%s", device.udid, ok)
        return ok
