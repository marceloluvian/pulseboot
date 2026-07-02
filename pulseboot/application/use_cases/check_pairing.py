# -*- coding: utf-8 -*-
"""Use case: verify whether a pair record exists for a Normal-mode device.

Queries usbmuxd (via UsbmuxPort.read_pair_record) to determine whether the host
has stored pairing credentials for the device. Updates the 'paired' field of
PhysicalDevice additively (no other fields are touched).

Honest semantics:
  - True  = pair record exists in usbmuxd ("a prior Trust dialog may have occurred").
  - False = no pair record in usbmuxd.
  - None  = not applicable (Recovery/DFU, no UDID, or degraded query).
  "Pair record exists" != "trust is currently active".

This use case NEVER raises: any infrastructure error is caught and 'paired'
is left as None (best-effort; detection is never disrupted).
"""
from __future__ import annotations

import dataclasses
import logging

from pulseboot.application.ports import UsbmuxPort
from pulseboot.domain.entities import PhysicalDevice
from pulseboot.domain.enums import DeviceMode

_logger = logging.getLogger(__name__)


class CheckPairingUseCase:
    """Enriches a PhysicalDevice with its pairing state on demand.

    Kept separate from DetectDevicesUseCase intentionally: detection must stay
    cheap for polling (~1-2 s TUI cycle); reading a pair record per device on
    each cycle would be expensive. Invoked explicitly from the runner (--status)
    or from the TUI when a device is selected.

    Never raises. Receives UsbmuxPort by injection (no new port needed).
    """

    def __init__(self, usbmux_port: UsbmuxPort) -> None:
        """Initializes the use case with the injected port.

        Args:
            usbmux_port: port to usbmuxd; its read_pair_record method already
                         has a "never raises" contract (returns None on failure).
        """
        self._usbmux_port = usbmux_port

    def execute(self, device: PhysicalDevice) -> PhysicalDevice:
        """Enriches 'device' with the paired field and returns the updated copy.

        For Normal-mode devices with a known UDID, calls read_pair_record and
        sets paired=True/False. For Recovery, DFU, or no-UDID devices, leaves
        paired=None (not applicable). Never raises: if read_pair_record raises
        unexpectedly (contract violation), catches and leaves paired=None.

        Args:
            device: device to check. May be in any mode.

        Returns:
            Copy of device with the paired field updated. Never returns None.
        """
        # Only applies to Normal-mode devices with a known UDID.
        if device.mode != DeviceMode.NORMAL or device.udid is None:
            _logger.debug(
                "check_pairing: modo=%s udid=%s -> paired=None (no aplica)",
                device.mode.value,
                device.udid,
            )
            return dataclasses.replace(device, paired=None)

        # read_pair_record has a "never raises" contract; wrap defensively.
        try:
            record = self._usbmux_port.read_pair_record(device.udid)
        except Exception as exc:  # pragma: no cover
            # Port contract violation: degrade to None without propagating.
            _logger.debug(
                "check_pairing: read_pair_record levanto una excepcion "
                "(violacion de contrato); degradando a paired=None. exc=%s",
                exc,
            )
            return dataclasses.replace(device, paired=None)

        paired = record is not None
        _logger.debug(
            "check_pairing: udid=%s -> paired=%s",
            device.udid,
            paired,
        )
        return dataclasses.replace(device, paired=paired)
