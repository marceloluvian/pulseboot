# -*- coding: utf-8 -*-
"""Use case: attempt to take an iOS device out of Recovery or DFU.

For Recovery-mode devices, sends iBoot text commands through IBootGateway
(setenv/saveenv/reboot). For DFU-mode devices, iBoot text commands are NOT
sent (DFU does not accept them): a best-effort USB re-enumeration is attempted
via UsbEnumerator instead.

Returns an OperationResult with (success, message_key, params). Presentation
renders the message with t(result.message_key, **result.params) in the active
language. Application does NOT import the i18n catalog; it only transports the
key as an opaque string.

Exit codes for backward compatibility: True -> code 0; False -> code 2.
"""
from __future__ import annotations

import logging

from pulseboot.application.errors import (
    IoctlUnavailableError,
    RecoveryCommandError,
    UsbTransferError,
)
from pulseboot.application.ports import IBootGateway, UsbEnumerator
from pulseboot.application.results import OperationResult
from pulseboot.domain.constants import EXIT_RECOVERY_COMMANDS, RECOVERY_PRODUCTS
from pulseboot.domain.entities import PhysicalDevice
from pulseboot.domain.enums import DeviceMode
from pulseboot.domain.errors import DeviceNotFoundError

_logger = logging.getLogger(__name__)


class ExitRecoveryUseCase:
    """Attempts to take an iOS device out of Recovery or DFU.

    Receives IBootGateway and UsbEnumerator by injection. The device to act on
    is passed to execute() (already selected by the caller via DetectDevicesUseCase).

    Recovery path: iBoot text commands via IBootGateway.
    DFU path: USB re-enumeration via UsbEnumerator (best-effort). Honesty:
    returning True for DFU only means the USB attempt was emitted, not that the
    device actually left DFU.
    """

    def __init__(
        self,
        iboot_gateway: IBootGateway,
        usb_enumerator: UsbEnumerator,
    ) -> None:
        """Initializes the use case with the injected ports.

        Args:
            iboot_gateway:   port for sending iBoot text commands
                             (Recovery mode only).
            usb_enumerator:  port for low-level USB re-enumeration
                             (DFU best-effort and ForgetDevice).
        """
        self._iboot_gateway = iboot_gateway
        self._usb_enumerator = usb_enumerator

    def execute(self, device: PhysicalDevice) -> OperationResult:
        """Attempts to take the device out of Recovery or DFU.

        Checks the device mode and runs the appropriate path:
          - Recovery: iBoot commands. Success -> OperationResult(success=True, ...).
          - DFU: best-effort USB re-enumeration. Partial success -> OperationResult(success=True, ...).
          - Normal/Unknown: not applicable; raises DeviceNotFoundError.

        IBootGateway errors are converted to OperationResult(success=False, ...)
        rather than being propagated: Presentation decides whether to show the
        error detail or only the result message.

        Args:
            device: device in Recovery or DFU to act on. Must have been selected
                    by the caller; this use case does no internal detection.

        Returns:
            OperationResult with success, message_key and params. Presentation
            renders the message with t(result.message_key, **result.params).
              success=True  -> operation succeeded or attempt was emitted (code 0).
              success=False -> operation failed with an alternative key (code 2).

        Raises:
            DeviceNotFoundError: device is neither in Recovery nor DFU.
        """
        if device.mode == DeviceMode.RECOVERY:
            return self._exit_from_recovery(device)
        if device.mode == DeviceMode.DFU:
            return self._exit_from_dfu(device)
        raise DeviceNotFoundError(
            "El dispositivo no está en Recovery ni DFU "
            "(modo actual: {}); no se puede salir de recovery.".format(
                device.mode.value
            ),
            message_key="error.device_wrong_mode",
            params={"mode": device.mode.value},
        )

    # ------------------------------------------------------------------
    # Private routes per mode
    # ------------------------------------------------------------------

    def _exit_from_recovery(self, device: PhysicalDevice) -> OperationResult:
        """Sends iBoot text commands to exit Recovery mode.

        Uses EXIT_RECOVERY_COMMANDS (setenv auto-boot true / saveenv / reboot).
        The last command (reboot) is error-tolerant because the USB bus drops
        intentionally on reboot; IBootGateway handles this already.

        Args:
            device: device in Recovery mode.

        Returns:
            OperationResult(success=True, "exit.recovery_ok") if the gateway
            executed the commands without a fatal error.
            OperationResult(success=False, ...) if IOKit is unavailable or a
            failure occurred; the key includes the error detail when applicable.
        """
        try:
            self._iboot_gateway.send_commands(
                device.location_id,
                RECOVERY_PRODUCTS,
                list(EXIT_RECOVERY_COMMANDS),
            )
            _logger.info(
                "Comandos de salida de Recovery enviados; location_id=%s.",
                device.location_id,
            )
            return OperationResult(success=True, message_key="exit.recovery_ok")
        except IoctlUnavailableError:
            _logger.warning("IOKit no disponible al intentar salir de Recovery.")
            return OperationResult(success=False, message_key="exit.iokit_down")
        except (RecoveryCommandError, UsbTransferError) as exc:
            _logger.warning("Error al enviar comando de Recovery: %s", exc)
            return OperationResult(
                success=False,
                message_key="exit.command_fail",
                params={"exc": str(exc)},
            )

    def _exit_from_dfu(self, device: PhysicalDevice) -> OperationResult:
        """Attempts to exit DFU mode via USB re-enumeration (best-effort).

        A DFU-mode device does not accept iBoot text commands. The only
        software-level attempt is USB re-enumeration via UsbEnumerator; if
        not applicable or it fails, the caller should present the manual guide.
        Honesty: reenumerate returning True only means the attempt was emitted,
        not that the device left DFU.

        Args:
            device: device in DFU mode (any variant).

        Returns:
            OperationResult(success=True, "exit.dfu_reenumerate_ok") if the
            re-enumeration attempt was emitted.
            OperationResult(success=False, ...) if location_id is None or the
            attempt failed.
        """
        if device.location_id is None:
            _logger.warning(
                "DFU exit: location_id es None; no se puede re-enumerar."
            )
            return OperationResult(success=False, message_key="exit.dfu_no_location")

        reenumerated = self._usb_enumerator.reenumerate(device.location_id)
        if reenumerated:
            _logger.info(
                "Re-enumeración USB emitida para location_id=%s (DFU best-effort).",
                device.location_id,
            )
            return OperationResult(success=True, message_key="exit.dfu_reenumerate_ok")

        _logger.warning(
            "Re-enumeración USB no fue posible para location_id=%s.",
            device.location_id,
        )
        return OperationResult(success=False, message_key="exit.dfu_reenumerate_fail")
