# -*- coding: utf-8 -*-
"""Pruebas de ExitRecoveryUseCase (application/use_cases/exit_recovery.py).

Verifica Recovery exitoso, Recovery con distintos fallos (IoctlUnavailable,
RecoveryCommandError, UsbTransferError), DFU con reenumeracion exitosa y
fallida, DFU con location_id=None, y que Normal/Unknown lanza DeviceNotFoundError.

Verifica ademas que en DFU nunca se envian comandos de iBoot (A1 / MEDIA-3).

La firma canonica del caso de uso es:
    execute(device: PhysicalDevice) -> OperationResult

El llamador (CLI/TUI) es responsable de seleccionar el dispositivo correcto
con DetectDevicesUseCase + pick_device antes de invocar este caso de uso.

Sin hardware, sin sockets, sin dependencias externas.
"""
import unittest

from pulseboot.domain.entities import PhysicalDevice
from pulseboot.domain.enums import DeviceMode, DfuVariant
from pulseboot.domain.errors import DeviceNotFoundError
from pulseboot.application.errors import (
    IoctlUnavailableError,
    RecoveryCommandError,
    UsbTransferError,
)
from pulseboot.application.results import OperationResult
from tests.application.fakes.fake_iboot_gateway import FakeIBootGateway
from tests.application.fakes.fake_usb_enumerator import FakeUsbEnumerator

from pulseboot.application.use_cases.exit_recovery import ExitRecoveryUseCase


# ---------------------------------------------------------------------------
# Helpers para construir PhysicalDevice de prueba
# ---------------------------------------------------------------------------

def _recovery_device(location_id: int = 1000, product_id: int = 0x1281) -> PhysicalDevice:
    """Crea un PhysicalDevice en modo Recovery."""
    return PhysicalDevice(
        udid=None,
        mode=DeviceMode.RECOVERY,
        dfu_variant=None,
        product_id=product_id,
        location_id=location_id,
        device_id=None,
        connection_type=None,
        source="iokit",
        raw_connections=[],
    )


def _dfu_device(location_id: int = 2000, product_id: int = 0x1227) -> PhysicalDevice:
    """Crea un PhysicalDevice en modo DFU estandar."""
    return PhysicalDevice(
        udid=None,
        mode=DeviceMode.DFU,
        dfu_variant=DfuVariant.DFU,
        product_id=product_id,
        location_id=location_id,
        device_id=None,
        connection_type=None,
        source="iokit",
        raw_connections=[],
    )


def _normal_device() -> PhysicalDevice:
    """Crea un PhysicalDevice en modo Normal."""
    return PhysicalDevice(
        udid="NORMAL_001",
        mode=DeviceMode.NORMAL,
        dfu_variant=None,
        product_id=0x12A8,
        location_id=3000,
        device_id=1,
        connection_type="USB",
        source="usbmux",
        raw_connections=[],
    )


# ---------------------------------------------------------------------------
# Recovery: camino feliz
# ---------------------------------------------------------------------------

class TestExitRecoveryRecoverySuccess(unittest.TestCase):
    """ExitRecoveryUseCase en modo Recovery con IBootGateway exitoso."""

    def test_recovery_exitoso_devuelve_success_true(self):
        """IBootGateway envia comandos sin error -> result.success es True."""
        device = _recovery_device()
        gateway = FakeIBootGateway()
        uc = ExitRecoveryUseCase(
            iboot_gateway=gateway,
            usb_enumerator=FakeUsbEnumerator(reenumerate_result=False),
        )

        result = uc.execute(device=device)

        self.assertIsInstance(result, OperationResult)
        self.assertTrue(result.success)
        self.assertIsInstance(result.message_key, str)
        self.assertGreater(len(result.message_key), 0)

    def test_recovery_exitoso_llamo_send_commands(self):
        """Recovery exitoso: send_commands se invoco al menos una vez."""
        device = _recovery_device()
        gateway = FakeIBootGateway()
        uc = ExitRecoveryUseCase(
            iboot_gateway=gateway,
            usb_enumerator=FakeUsbEnumerator(reenumerate_result=False),
        )

        uc.execute(device=device)

        self.assertGreater(len(gateway.send_calls), 0)

    def test_recovery_send_commands_usa_location_id(self):
        """send_commands recibe el location_id del dispositivo Recovery."""
        device = _recovery_device(location_id=7777)
        gateway = FakeIBootGateway()
        uc = ExitRecoveryUseCase(
            iboot_gateway=gateway,
            usb_enumerator=FakeUsbEnumerator(reenumerate_result=False),
        )

        uc.execute(device=device)

        location_id_usado = gateway.send_calls[0][0]
        self.assertEqual(location_id_usado, 7777)

    def test_recovery_exitoso_clave_es_exit_recovery_ok(self):
        """Recovery exitoso: la clave del resultado es 'exit.recovery_ok'."""
        device = _recovery_device()
        uc = ExitRecoveryUseCase(
            iboot_gateway=FakeIBootGateway(),
            usb_enumerator=FakeUsbEnumerator(reenumerate_result=False),
        )

        result = uc.execute(device=device)

        self.assertEqual(result.message_key, "exit.recovery_ok")


# ---------------------------------------------------------------------------
# Recovery: ramas de error
# ---------------------------------------------------------------------------

class TestExitRecoveryRecoveryErrors(unittest.TestCase):
    """ExitRecoveryUseCase degrada correctamente ante fallos de IBootGateway."""

    def test_ioctl_unavailable_devuelve_success_false(self):
        """IoctlUnavailableError -> result.success=False con clave; no truena."""
        device = _recovery_device()
        gateway = FakeIBootGateway(
            raise_on_send=IoctlUnavailableError("IOKit no disponible en este entorno")
        )
        uc = ExitRecoveryUseCase(
            iboot_gateway=gateway,
            usb_enumerator=FakeUsbEnumerator(),
        )

        result = uc.execute(device=device)

        self.assertIsInstance(result, OperationResult)
        self.assertFalse(result.success)
        self.assertIsInstance(result.message_key, str)
        self.assertGreater(len(result.message_key), 0)

    def test_ioctl_unavailable_clave_es_exit_iokit_down(self):
        """IoctlUnavailableError -> clave 'exit.iokit_down'."""
        device = _recovery_device()
        gateway = FakeIBootGateway(
            raise_on_send=IoctlUnavailableError("IOKit no disponible")
        )
        uc = ExitRecoveryUseCase(
            iboot_gateway=gateway,
            usb_enumerator=FakeUsbEnumerator(),
        )

        result = uc.execute(device=device)

        self.assertEqual(result.message_key, "exit.iokit_down")

    def test_recovery_command_error_devuelve_success_false(self):
        """RecoveryCommandError -> result.success=False con clave; no truena."""
        device = _recovery_device()
        gateway = FakeIBootGateway(
            raise_on_send=RecoveryCommandError("fallo al enviar comando al iBoot")
        )
        uc = ExitRecoveryUseCase(
            iboot_gateway=gateway,
            usb_enumerator=FakeUsbEnumerator(),
        )

        result = uc.execute(device=device)

        self.assertFalse(result.success)
        self.assertIsInstance(result.message_key, str)

    def test_recovery_command_error_clave_y_params(self):
        """RecoveryCommandError -> clave 'exit.command_fail' con param 'exc'."""
        device = _recovery_device()
        gateway = FakeIBootGateway(
            raise_on_send=RecoveryCommandError("timeout en el iBoot")
        )
        uc = ExitRecoveryUseCase(
            iboot_gateway=gateway,
            usb_enumerator=FakeUsbEnumerator(),
        )

        result = uc.execute(device=device)

        self.assertEqual(result.message_key, "exit.command_fail")
        self.assertIn("exc", result.params)

    def test_usb_transfer_error_devuelve_success_false(self):
        """UsbTransferError -> result.success=False con clave; no truena."""
        device = _recovery_device()
        gateway = FakeIBootGateway(
            raise_on_send=UsbTransferError("fallo el control transfer USB")
        )
        uc = ExitRecoveryUseCase(
            iboot_gateway=gateway,
            usb_enumerator=FakeUsbEnumerator(),
        )

        result = uc.execute(device=device)

        self.assertFalse(result.success)
        self.assertIsInstance(result.message_key, str)


# ---------------------------------------------------------------------------
# DFU: best-effort via re-enumeracion (MEDIA-3 / A1)
# ---------------------------------------------------------------------------

class TestExitRecoveryDfuBestEffort(unittest.TestCase):
    """ExitRecoveryUseCase en modo DFU usa re-enumeracion USB, NO comandos de iBoot."""

    def test_dfu_reenumerate_true_devuelve_success_true(self):
        """DFU con reenumerate=True -> result.success=True; NO se enviaron comandos iBoot."""
        device = _dfu_device(location_id=2000)
        gateway = FakeIBootGateway()
        enumerator = FakeUsbEnumerator(reenumerate_result=True)
        uc = ExitRecoveryUseCase(iboot_gateway=gateway, usb_enumerator=enumerator)

        result = uc.execute(device=device)

        self.assertIsInstance(result, OperationResult)
        self.assertTrue(result.success)
        self.assertIsInstance(result.message_key, str)
        # Critico (A1): DFU nunca usa comandos de iBoot.
        self.assertEqual(len(gateway.send_calls), 0)
        # Reenumerate se llamo con el location_id correcto.
        self.assertIn(2000, enumerator.reenumerate_calls)

    def test_dfu_reenumerate_true_clave_es_exit_dfu_reenumerate_ok(self):
        """DFU con reenumerate=True -> clave 'exit.dfu_reenumerate_ok'."""
        device = _dfu_device(location_id=2000)
        uc = ExitRecoveryUseCase(
            iboot_gateway=FakeIBootGateway(),
            usb_enumerator=FakeUsbEnumerator(reenumerate_result=True),
        )

        result = uc.execute(device=device)

        self.assertEqual(result.message_key, "exit.dfu_reenumerate_ok")

    def test_dfu_reenumerate_false_devuelve_success_false(self):
        """DFU con reenumerate=False -> result.success=False; NO se enviaron comandos iBoot."""
        device = _dfu_device(location_id=2000)
        gateway = FakeIBootGateway()
        enumerator = FakeUsbEnumerator(reenumerate_result=False)
        uc = ExitRecoveryUseCase(iboot_gateway=gateway, usb_enumerator=enumerator)

        result = uc.execute(device=device)

        self.assertFalse(result.success)
        self.assertIsInstance(result.message_key, str)
        self.assertEqual(len(gateway.send_calls), 0)

    def test_dfu_location_id_none_devuelve_false_sin_reenumerate(self):
        """DFU con location_id=None -> result.success=False sin llamar reenumerate."""
        device = PhysicalDevice(
            udid=None,
            mode=DeviceMode.DFU,
            dfu_variant=DfuVariant.DFU,
            product_id=0x1227,
            location_id=None,
            device_id=None,
            connection_type=None,
            source="iokit",
            raw_connections=[],
        )
        enumerator = FakeUsbEnumerator(reenumerate_result=True)
        uc = ExitRecoveryUseCase(
            iboot_gateway=FakeIBootGateway(),
            usb_enumerator=enumerator,
        )

        result = uc.execute(device=device)

        self.assertFalse(result.success)
        # Con location_id=None no se debe intentar reenumerate.
        self.assertEqual(len(enumerator.reenumerate_calls), 0)

    def test_dfu_location_id_none_clave_es_exit_dfu_no_location(self):
        """DFU con location_id=None -> clave 'exit.dfu_no_location'."""
        device = PhysicalDevice(
            udid=None,
            mode=DeviceMode.DFU,
            dfu_variant=DfuVariant.DFU,
            product_id=0x1227,
            location_id=None,
            device_id=None,
            connection_type=None,
            source="iokit",
            raw_connections=[],
        )
        uc = ExitRecoveryUseCase(
            iboot_gateway=FakeIBootGateway(),
            usb_enumerator=FakeUsbEnumerator(reenumerate_result=True),
        )

        result = uc.execute(device=device)

        self.assertEqual(result.message_key, "exit.dfu_no_location")

    def test_dfu_no_envia_iboot_commands_en_ningun_escenario(self):
        """DFU con cualquier resultado de reenumerate nunca llama send_commands."""
        for reenumerate_result in (True, False):
            with self.subTest(reenumerate_result=reenumerate_result):
                device = _dfu_device()
                gateway = FakeIBootGateway()
                uc = ExitRecoveryUseCase(
                    iboot_gateway=gateway,
                    usb_enumerator=FakeUsbEnumerator(reenumerate_result=reenumerate_result),
                )
                uc.execute(device=device)
                self.assertEqual(len(gateway.send_calls), 0)


# ---------------------------------------------------------------------------
# Seleccion de dispositivo: solo Recovery/DFU aplican
# ---------------------------------------------------------------------------

class TestExitRecoveryDeviceValidation(unittest.TestCase):
    """ExitRecoveryUseCase solo acepta Recovery y DFU; Normal lanza DeviceNotFoundError."""

    def test_dispositivo_normal_lanza_device_not_found(self):
        """Dispositivo en modo Normal -> DeviceNotFoundError."""
        uc = ExitRecoveryUseCase(
            iboot_gateway=FakeIBootGateway(),
            usb_enumerator=FakeUsbEnumerator(),
        )

        with self.assertRaises(DeviceNotFoundError):
            uc.execute(device=_normal_device())

    def test_dispositivo_unknown_lanza_device_not_found(self):
        """Dispositivo en modo Unknown -> DeviceNotFoundError."""
        device = PhysicalDevice(
            udid=None,
            mode=DeviceMode.UNKNOWN,
            dfu_variant=None,
            product_id=0xBEEF,
            location_id=None,
            device_id=None,
            connection_type=None,
            source="iokit",
            raw_connections=[],
        )
        uc = ExitRecoveryUseCase(
            iboot_gateway=FakeIBootGateway(),
            usb_enumerator=FakeUsbEnumerator(),
        )

        with self.assertRaises(DeviceNotFoundError):
            uc.execute(device=device)


if __name__ == "__main__":
    unittest.main()
