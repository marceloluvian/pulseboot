# -*- coding: utf-8 -*-
"""Use case: enrich a PhysicalDevice with its ProductType and commercial name.

For Normal-mode devices, queries lockdown GetValue (no session/TLS/pairing)
through DeviceInfoGateway and resolves the commercial name from the domain table.
This is an ON-DEMAND query (not part of periodic detection).

For Recovery or DFU devices, lockdown is unavailable; product_type and
product_name stay None without attempting the query (honest; nothing is invented).

This use case NEVER raises: a missing commercial name is an expected degradation
(best-effort), not an operation error.
"""
from __future__ import annotations

import dataclasses
import logging

from pulseboot.application.ports import DeviceInfoGateway
from pulseboot.domain.entities import PhysicalDevice
from pulseboot.domain.enums import DeviceMode
from pulseboot.domain.product_names import commercial_name

_logger = logging.getLogger(__name__)


class DescribeDeviceUseCase:
    """Enriches a PhysicalDevice with product_type and product_name on demand.

    Kept separate from DetectDevicesUseCase intentionally: detection is cheap
    and runs on polling (~1-2 s TUI cycle); performing a lockdown handshake per
    device on each cycle would be too costly.

    Receives DeviceInfoGateway by injection. Never raises.
    """

    def __init__(self, device_info_gateway: DeviceInfoGateway) -> None:
        """Initializes the use case with the injected port.

        Args:
            device_info_gateway: read-only port for querying public lockdownd
                properties (no pairing or TLS required).
        """
        self._device_info_gateway = device_info_gateway

    def execute(self, device: PhysicalDevice) -> PhysicalDevice:
        """Enriches the device with ProductType and commercial name.

        For Normal-mode devices calls the gateway with the device UDID. Maps the
        result to a commercial name using the domain table. For Recovery and DFU
        returns the device unchanged (product_type=None, product_name=None).

        Never raises: if the query fails or the model is not in the table, the
        affected field is left as None and display falls back to raw ProductType
        or hex idProduct (Presentation responsibility).

        Args:
            device: device to enrich. May be in any mode.

        Returns:
            PhysicalDevice with product_type and product_name updated when mode
            is Normal and the query succeeded; otherwise identical to the input.
            Never returns None.
        """
        # Recovery/DFU: no lockdown available. Return unchanged; do not guess the name.
        if device.mode != DeviceMode.NORMAL:
            _logger.debug(
                "describe_device: modo %s no es Normal; no se consulta lockdown.",
                device.mode.value,
            )
            return device

        # Without a UDID the gateway cannot be queried.
        if device.udid is None:
            _logger.debug(
                "describe_device: UDID es None; no se consulta lockdown."
            )
            return device

        # Best-effort query: the gateway never raises.
        product_type = self._device_info_gateway.get_product_type(device.udid)
        product_name = commercial_name(product_type)

        _logger.debug(
            "describe_device: udid=%s product_type=%s product_name=%s",
            device.udid,
            product_type,
            product_name,
        )

        # Return a copy with the updated fields; dataclasses.replace preserves
        # all other fields, including raw_connections.
        return dataclasses.replace(
            device,
            product_type=product_type,
            product_name=product_name,
        )
