# -*- coding: utf-8 -*-
"""Pruebas unitarias para DiagnoseDeviceUseCase (P7, RF-12).

Cubre todos los casos definidos en el plan:
    - Dispositivo Normal + gateway devuelve DeviceDiagnostics -> retorna el VO.
    - Dispositivo Normal + gateway devuelve None -> retorna None.
    - Dispositivo en Recovery -> retorna None sin llamar al gateway.
    - Dispositivo en DFU -> retorna None sin llamar al gateway.
    - Dispositivo con udid=None -> retorna None sin llamar al gateway.
    - Gateway lanza excepcion -> retorna None (best-effort; no propaga).
    - Campos best-effort (battery/storage/ecid/activation_state) pueden venir
      None o con valor segun lo que entregue el gateway.

No hay hardware ni sockets: usa FakeDeviceInfoGateway.
"""
from __future__ import annotations

import unittest

from pulseboot.domain.entities import DeviceDiagnostics, PhysicalDevice
from pulseboot.domain.enums import DeviceMode
from pulseboot.application.use_cases.diagnose_device import DiagnoseDeviceUseCase
from tests.application.fakes.fake_device_info_gateway import FakeDeviceInfoGateway


def _make_device(
    mode: DeviceMode,
    udid: str | None = "FAKE-UDID-001",
) -> PhysicalDevice:
    """Construye un PhysicalDevice mínimo para las pruebas."""
    return PhysicalDevice(
        mode=mode,
        udid=udid,
        dfu_variant=None,
        product_id=None,
        location_id=None,
        device_id=None,
        connection_type=None,
        source="usbmux",
        raw_connections=[],
    )


def _make_diagnostics(**kwargs) -> DeviceDiagnostics:
    """Construye un DeviceDiagnostics con valores de prueba."""
    defaults = {
        "product_version": "17.5",
        "device_class": "iPhone",
        "unique_device_id": "FAKE-UDID-001",
        "product_type": "iPhone14,2",
        "build_version": "21F79",
        "hardware_model": "D17AP",
        "serial_number": "ABCD1234",
        "battery_level": None,
        "is_charging": None,
        "storage_used_bytes": None,
        "storage_total_bytes": None,
        "ecid": None,
        "activation_state": None,
    }
    defaults.update(kwargs)
    return DeviceDiagnostics(**defaults)


class TestDiagnoseDeviceUseCase(unittest.TestCase):
    """Pruebas de DiagnoseDeviceUseCase con FakeDeviceInfoGateway."""

    def test_normal_device_returns_diagnostics(self) -> None:
        """Normal + gateway con datos -> retorna el DeviceDiagnostics."""
        expected = _make_diagnostics()
        gateway = FakeDeviceInfoGateway(
            diagnostics={"FAKE-UDID-001": expected},
        )
        uc = DiagnoseDeviceUseCase(device_info_gateway=gateway)
        device = _make_device(DeviceMode.NORMAL)

        result = uc.execute(device)

        self.assertIsNotNone(result)
        self.assertEqual(result, expected)
        self.assertIn("FAKE-UDID-001", gateway.diagnose_calls)

    def test_normal_device_gateway_returns_none(self) -> None:
        """Normal + gateway devuelve None -> el use case devuelve None."""
        gateway = FakeDeviceInfoGateway(diagnostics={})
        uc = DiagnoseDeviceUseCase(device_info_gateway=gateway)
        device = _make_device(DeviceMode.NORMAL)

        result = uc.execute(device)

        self.assertIsNone(result)
        self.assertIn("FAKE-UDID-001", gateway.diagnose_calls)

    def test_recovery_mode_returns_none_without_calling_gateway(self) -> None:
        """Dispositivo en Recovery -> retorna None sin llamar al gateway."""
        gateway = FakeDeviceInfoGateway(
            diagnostics={"FAKE-UDID-001": _make_diagnostics()},
        )
        uc = DiagnoseDeviceUseCase(device_info_gateway=gateway)
        device = _make_device(DeviceMode.RECOVERY)

        result = uc.execute(device)

        self.assertIsNone(result)
        self.assertEqual(gateway.diagnose_calls, [])

    def test_dfu_mode_returns_none_without_calling_gateway(self) -> None:
        """Dispositivo en DFU -> retorna None sin llamar al gateway."""
        gateway = FakeDeviceInfoGateway(
            diagnostics={"FAKE-UDID-001": _make_diagnostics()},
        )
        uc = DiagnoseDeviceUseCase(device_info_gateway=gateway)
        device = _make_device(DeviceMode.DFU)

        result = uc.execute(device)

        self.assertIsNone(result)
        self.assertEqual(gateway.diagnose_calls, [])

    def test_no_udid_returns_none_without_calling_gateway(self) -> None:
        """Dispositivo Normal sin UDID -> retorna None sin llamar al gateway."""
        gateway = FakeDeviceInfoGateway(
            diagnostics={},
        )
        uc = DiagnoseDeviceUseCase(device_info_gateway=gateway)
        device = _make_device(DeviceMode.NORMAL, udid=None)

        result = uc.execute(device)

        self.assertIsNone(result)
        self.assertEqual(gateway.diagnose_calls, [])

    def test_gateway_raises_returns_none(self) -> None:
        """Gateway lanza excepcion -> el use case captura y retorna None (best-effort)."""
        gateway = FakeDeviceInfoGateway(raise_on_diagnose=True)
        uc = DiagnoseDeviceUseCase(device_info_gateway=gateway)
        device = _make_device(DeviceMode.NORMAL)

        # No debe propagar la excepcion.
        result = uc.execute(device)

        self.assertIsNone(result)

    def test_best_effort_fields_can_be_none(self) -> None:
        """battery_level/storage/ecid/activation_state son best-effort: pueden venir None."""
        diag = _make_diagnostics(
            battery_level=None, is_charging=None,
            storage_used_bytes=None, storage_total_bytes=None,
            ecid=None, activation_state=None,
        )
        gateway = FakeDeviceInfoGateway(
            diagnostics={"FAKE-UDID-001": diag},
        )
        uc = DiagnoseDeviceUseCase(device_info_gateway=gateway)
        device = _make_device(DeviceMode.NORMAL)

        result = uc.execute(device)

        self.assertIsNotNone(result)
        self.assertIsNone(result.battery_level)
        self.assertIsNone(result.is_charging)
        self.assertIsNone(result.storage_used_bytes)
        self.assertIsNone(result.storage_total_bytes)
        self.assertIsNone(result.ecid)
        self.assertIsNone(result.activation_state)

    def test_battery_and_storage_can_be_non_none(self) -> None:
        """battery_level y storage_total_bytes pueden venir del gateway (sesion lockdown best-effort)."""
        diag = _make_diagnostics(
            battery_level=72,
            is_charging=True,
            storage_used_bytes=28_000_000_000,
            storage_total_bytes=128_000_000_000,
        )
        gateway = FakeDeviceInfoGateway(
            diagnostics={"FAKE-UDID-001": diag},
        )
        uc = DiagnoseDeviceUseCase(device_info_gateway=gateway)
        device = _make_device(DeviceMode.NORMAL)

        result = uc.execute(device)

        self.assertIsNotNone(result)
        self.assertEqual(result.battery_level, 72)
        self.assertIs(result.is_charging, True)
        self.assertEqual(result.storage_used_bytes, 28_000_000_000)
        self.assertEqual(result.storage_total_bytes, 128_000_000_000)

    def test_ecid_and_activation_state_can_be_non_none(self) -> None:
        """ecid y activation_state pueden ser no-None (best-effort/INCIERTO, Paso A)."""
        diag = _make_diagnostics(
            ecid="0x1A2B3C4D5E6F0011",
            activation_state="Activated",
        )
        gateway = FakeDeviceInfoGateway(
            diagnostics={"FAKE-UDID-001": diag},
        )
        uc = DiagnoseDeviceUseCase(device_info_gateway=gateway)
        device = _make_device(DeviceMode.NORMAL)

        result = uc.execute(device)

        self.assertIsNotNone(result)
        self.assertEqual(result.ecid, "0x1A2B3C4D5E6F0011")
        self.assertEqual(result.activation_state, "Activated")

    def test_alta_confidence_fields_present(self) -> None:
        """Los campos de confianza ALTA estan presentes cuando el gateway los devuelve."""
        diag = _make_diagnostics(
            product_version="17.5",
            device_class="iPhone",
            unique_device_id="FAKE-UDID-001",
        )
        gateway = FakeDeviceInfoGateway(
            diagnostics={"FAKE-UDID-001": diag},
        )
        uc = DiagnoseDeviceUseCase(device_info_gateway=gateway)
        device = _make_device(DeviceMode.NORMAL)

        result = uc.execute(device)

        self.assertIsNotNone(result)
        self.assertEqual(result.product_version, "17.5")
        self.assertEqual(result.device_class, "iPhone")
        self.assertEqual(result.unique_device_id, "FAKE-UDID-001")


if __name__ == "__main__":
    unittest.main()
