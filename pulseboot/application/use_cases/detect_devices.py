# -*- coding: utf-8 -*-
"""Use case: detect and classify all connected devices.

Queries usbmux and IOKit, merges both sources, and returns a DetectionResult
with the deduplicated list of physical devices and the status of each source.
Never raises when a source is down; reflects availability in SourceStatus.

Does not query lockdown (detection must stay cheap). Enriching with ProductType
and commercial name is the responsibility of DescribeDeviceUseCase.
"""
from __future__ import annotations

import logging

from pulseboot.application.ports import IBootSource, UsbmuxPort
from pulseboot.domain.entities import DetectionResult, SourceStatus
from pulseboot.domain.rules import merge_device_sources

_logger = logging.getLogger(__name__)

# Actionable messages for downed sources, filled by Application (not the adapter).
# Application owns the error-translation responsibility; adapters only signal
# availability; they do not produce user-facing text.
_DETAIL_USBMUX_DOWN = (
    "usbmuxd no respondió; verifica que el servicio esté corriendo "
    "(los dispositivos en modo Normal no se podrán detectar)."
)
_DETAIL_IOKIT_DOWN = (
    "IOKit no pudo enumerar los dispositivos en Recovery ni DFU; "
    "puede que los frameworks no estén disponibles en este entorno."
)


class DetectDevicesUseCase:
    """Queries usbmux and IOKit, deduplicates, and returns all connected devices.

    Receives ports by injection; never touches sockets or USB directly.
    Downed sources are represented as SourceStatus(available=False) with an
    actionable message; they are not propagated as exceptions.
    """

    def __init__(
        self,
        usbmux_port: UsbmuxPort,
        iboot_source: IBootSource,
    ) -> None:
        """Initializes the use case with the injected ports.

        Args:
            usbmux_port: port to usbmuxd for Normal-mode devices.
            iboot_source: port to IOKit for Recovery/DFU devices.
        """
        self._usbmux_port = usbmux_port
        self._iboot_source = iboot_source

    def execute(self) -> DetectionResult:
        """Detects all connected devices and returns the result.

        Queries both sources and merges data with the domain's merge_device_sources.
        When a source reports available=False, fills the SourceStatus detail field
        with an actionable message. Never raises.

        Returns:
            DetectionResult with the deduplicated PhysicalDevice list and a
            SourceStatus list (one per source, always two elements).
        """
        # Query usbmux (Normal-mode devices).
        usbmux_result = self._usbmux_port.list_connections()
        _logger.debug(
            "usbmux disponible=%s, conexiones=%d",
            usbmux_result.status.available,
            len(usbmux_result.connections),
        )

        # Query IOKit (Recovery / DFU devices).
        iokit_result = self._iboot_source.list_bootloader_devices()
        _logger.debug(
            "iokit disponible=%s, dispositivos=%d",
            iokit_result.status.available,
            len(iokit_result.devices),
        )

        # Merge and deduplicate (pure domain logic).
        devices = merge_device_sources(
            usbmux_result.connections,
            iokit_result.devices,
        )

        # Enrich status with actionable detail when a source did not respond.
        usbmux_status = _enrich_status(
            usbmux_result.status,
            detail_on_failure=_DETAIL_USBMUX_DOWN,
        )
        iokit_status = _enrich_status(
            iokit_result.status,
            detail_on_failure=_DETAIL_IOKIT_DOWN,
        )

        return DetectionResult(
            devices=devices,
            sources=[usbmux_status, iokit_status],
        )


def _enrich_status(
    status: SourceStatus,
    detail_on_failure: str,
) -> SourceStatus:
    """Returns the original SourceStatus or a new one with detail if available=False.

    Adapters collapse InfrastructureError to available=False without a detail
    message; Application is responsible for adding the actionable text.
    If detail is already set (future compatibility), it is preserved as-is.

    Args:
        status: source status as returned by the adapter.
        detail_on_failure: actionable message to fill when available=False.

    Returns:
        Identical SourceStatus if available=True or detail already has a value;
        new SourceStatus with detail filled if available=False and detail was None.
    """
    if status.available or status.detail is not None:
        return status
    return SourceStatus(
        name=status.name,
        available=False,
        detail=detail_on_failure,
    )
