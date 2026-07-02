# -*- coding: utf-8 -*-
"""Use case: put an iOS device into recovery mode via software.

Verifies the device is in Normal mode, that a valid pair record exists, opens
a lockdown tunnel over usbmux, and sends EnterRecovery through RecoveryGateway.
This operation reboots the device.

Errors propagated to the caller (Presentation):
  - DeviceNotPairedError:  no pair record (user never accepted Trust).
  - DeviceNotTrustedError: lockdownd rejected the HostID.
  - TlsHandshakeError:     TLS handshake failed (Python with LibreSSL).
  - EnterRecoveryError:    lockdownd rejected EnterRecovery or other failure.
  - DeviceNotFoundError:   no Normal-mode device matches the criterion.
  - AmbiguousDeviceError:  multiple devices present and --udid not specified.
"""
from __future__ import annotations

import logging

from pulseboot.application.errors import (
    ApplicationError,
    DeviceNotPairedError,
    EnterRecoveryError,
)
from pulseboot.application.ports import RecoveryGateway, UsbmuxPort
from pulseboot.domain.entities import PairRecord, PhysicalDevice
from pulseboot.domain.enums import DeviceMode
from pulseboot.domain.errors import DomainError
from pulseboot.domain.rules import merge_device_sources, pick_device

_logger = logging.getLogger(__name__)


class EnterRecoveryUseCase:
    """Puts a Normal-mode iOS device into recovery mode.

    Orchestrates: detection (usbmux only) -> selection -> pair record ->
    lockdown tunnel -> EnterRecovery. Never touches sockets or USB directly.

    Receives UsbmuxPort and RecoveryGateway by injection.
    """

    def __init__(
        self,
        usbmux_port: UsbmuxPort,
        recovery_gateway: RecoveryGateway,
    ) -> None:
        """Initializes the use case with the injected ports.

        Args:
            usbmux_port:       port to usbmuxd (connection listing, pair record,
                               and lockdown tunnel opening).
            recovery_gateway:  port that speaks lockdown and sends EnterRecovery.
        """
        self._usbmux_port = usbmux_port
        self._recovery_gateway = recovery_gateway

    def execute(self, udid: str | None = None) -> None:
        """Sends EnterRecovery to the selected device.

        Detects only usbmux connections (Normal-mode devices), picks the device
        by udid or the sole available one, verifies the pair record, and runs
        the lockdown+TLS handshake.

        Args:
            udid: UDID of the device to put into recovery. If None and exactly
                  one Normal-mode device is connected, that one is used. If
                  multiple are connected and udid is None, raises AmbiguousDeviceError.

        Raises:
            DeviceNotFoundError:   no Normal-mode device with that UDID.
            AmbiguousDeviceError:  multiple devices present and udid is None.
            DeviceNotPairedError:  no pair record exists for the device.
            EnterRecoveryError:    failed to open the tunnel or request recovery.
            DeviceNotTrustedError: lockdownd rejected the HostID.
            TlsHandshakeError:     TLS handshake with lockdownd failed.
        """
        device = self._select_normal_device(udid)
        pair_record = self._load_pair_record(device)
        tunnel_socket = self._open_tunnel(device)
        # enter_recovery raises DeviceNotTrustedError, TlsHandshakeError, or
        # EnterRecoveryError; let them propagate to the caller.
        self._recovery_gateway.enter_recovery(tunnel_socket, pair_record)
        _logger.info("EnterRecovery enviado al dispositivo UDID=%s.", device.udid)

    # ------------------------------------------------------------------
    # Private flow steps
    # ------------------------------------------------------------------

    def _select_normal_device(self, udid: str | None) -> PhysicalDevice:
        """Fetches usbmux connections and picks the Normal-mode device.

        Uses merge_device_sources with an empty IOKit list (EnterRecovery
        only applies to Normal-mode devices known to usbmux).

        Args:
            udid: desired device UDID, or None for the sole available one.

        Returns:
            The selected PhysicalDevice in Normal mode.

        Raises:
            DeviceNotFoundError:  no Normal-mode candidate found.
            AmbiguousDeviceError: multiple devices and udid is None.
        """
        usbmux_result = self._usbmux_port.list_connections()
        # Only Normal-mode devices needed; pass an empty IOKit list.
        devices = merge_device_sources(usbmux_result.connections, [])
        return pick_device(
            devices,
            udid=udid,
            want_modes={DeviceMode.NORMAL},
        )

    def _load_pair_record(self, device: PhysicalDevice) -> PairRecord:
        """Reads the pair record for the device; raises DeviceNotPairedError if absent.

        Args:
            device: device whose pair record is to be read.

        Returns:
            PairRecord with the host-device pairing credentials.

        Raises:
            DeviceNotPairedError: no pair record exists or UDID is None.
        """
        if device.udid is None:
            raise DeviceNotPairedError(
                "El dispositivo no expone un UDID reconocible; no se puede leer "
                "el pair record. Conecta el dispositivo y acepta 'Confiar'.",
                message_key="error.device_no_udid",
            )
        pair_record = self._usbmux_port.read_pair_record(device.udid)
        if pair_record is None:
            raise DeviceNotPairedError(
                "El dispositivo no esta emparejado con esta Mac. "
                "Conecta el dispositivo, desbloquea y acepta 'Confiar' cuando "
                "aparezca el dialogo en la pantalla del telefono, luego reintenta.",
                message_key="error.device_not_paired",
            )
        return pair_record

    def _open_tunnel(self, device: PhysicalDevice) -> object:
        """Opens the usbmux tunnel to lockdownd and returns the socket.

        Args:
            device: device to connect to.

        Returns:
            Raw socket ready to speak the lockdown protocol.

        Raises:
            EnterRecoveryError: usbmux rejected the connection or device_id is
                None (device has no usbmux-assigned ID).
        """
        if device.device_id is None:
            raise EnterRecoveryError(
                "El dispositivo no tiene un ID de usbmux asignado; "
                "no se puede abrir el canal con lockdownd.",
                message_key="error.no_device_id",
            )
        try:
            return self._usbmux_port.open_lockdown_tunnel(device.device_id)
        except (ApplicationError, DomainError):
            # Let domain/application errors pass through without wrapping them.
            raise
        except Exception as exc:
            # Infrastructure errors and unexpected port failures are translated
            # to an Application error. Application does not import
            # infrastructure.errors; catch via base Exception.
            raise EnterRecoveryError(
                "No se pudo establecer el canal con lockdownd: {}.".format(exc),
                message_key="error.tunnel_failed",
                params={"detail": str(exc)},
            ) from exc
