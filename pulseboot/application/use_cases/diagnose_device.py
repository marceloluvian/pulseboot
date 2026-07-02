# -*- coding: utf-8 -*-
"""Use case: obtain a read-only diagnostic snapshot of a device.

DiagnoseDeviceUseCase is the Application orchestration point for the
Diagnostics panel. Delegates key reading to DeviceInfoGateway and returns
a DeviceDiagnostics domain entity.

Honest capability scope:
  - Only operates on Normal-mode devices with a known UDID.
  - In Recovery/DFU, lockdown is not accessible: returns None honestly.
  - Never raises: any gateway error degrades to None (best-effort).

The use case contains no protocol logic; that lives in the adapter.
"""
from __future__ import annotations

import logging
from typing import Optional

from pulseboot.domain.entities import DeviceDiagnostics, PhysicalDevice
from pulseboot.domain.enums import DeviceMode
from pulseboot.application.ports import DeviceInfoGateway

_log = logging.getLogger(__name__)


class DiagnoseDeviceUseCase:
    """Obtains a read-only diagnostic snapshot of an iOS device.

    Receives DeviceInfoGateway (the same port used by DescribeDeviceUseCase)
    because diagnostics is a natural extension of "read public lockdownd
    properties". No new port is introduced.
    """

    def __init__(self, device_info_gateway: DeviceInfoGateway) -> None:
        """Initializes the use case with the device info gateway.

        Args:
            device_info_gateway: DeviceInfoGateway implementation injected
                                 by the composition root.
        """
        self._gateway = device_info_gateway

    def execute(self, device: PhysicalDevice) -> Optional[DeviceDiagnostics]:
        """Reads the diagnostic snapshot for the given device.

        Only operates when the device is in Normal mode and has a known UDID.
        In any other case (Recovery, DFU, udid=None) returns None honestly:
        lockdown is not available in those modes.

        Never raises: gateway errors degrade to None here.

        Args:
            device: the PhysicalDevice to diagnose.

        Returns:
            DeviceDiagnostics with the fields lockdownd responded to, or None
            if the mode is not Normal, the UDID is unknown, or the gateway fails.
        """
        if device.mode != DeviceMode.NORMAL or device.udid is None:
            _log.debug(
                "DiagnoseDeviceUseCase.execute: no aplica para modo=%s udid=%s.",
                device.mode,
                device.udid,
            )
            return None

        try:
            return self._gateway.get_diagnostics(device.udid)
        except Exception as exc:
            # Defensive: get_diagnostics should never raise (port contract);
            # if it does, degrade to None without propagating.
            _log.debug(
                "DiagnoseDeviceUseCase.execute falló para udid=%s: %s",
                device.udid,
                exc,
            )
            return None
