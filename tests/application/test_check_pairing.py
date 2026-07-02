# -*- coding: utf-8 -*-
"""Pruebas de CheckPairingUseCase (application/use_cases/check_pairing.py).

Verifica que el caso de uso enriquece correctamente el campo 'paired' segun
el modo del dispositivo y la presencia de par record en usbmuxd (simulado por
FakeUsbmuxPort). Tambien verifica que DetectDevicesUseCase nunca llama a
read_pair_record (la deteccion y el emparejamiento son casos de uso separados).

Sin hardware, sin sockets, sin dependencias externas.
"""
from __future__ import annotations

import dataclasses
import unittest

from pulseboot.domain.entities import (
    PhysicalDevice,
    PairRecord,
    UsbConnection,
    UsbmuxConnections,
    SourceStatus,
)
from pulseboot.domain.enums import DeviceMode, DfuVariant

from tests.application.fakes.fake_usbmux_port import FakeUsbmuxPort
from tests.application.fakes.fake_iboot_source import FakeIBootSource

from pulseboot.application.use_cases.check_pairing import CheckPairingUseCase
from pulseboot.application.use_cases.detect_devices import DetectDevicesUseCase


# ---------------------------------------------------------------------------
# Helpers para construir objetos de prueba
# ---------------------------------------------------------------------------

def _normal_device(udid: str = "UDID-NORMAL-001") -> PhysicalDevice:
    """Crea un PhysicalDevice en modo Normal con UDID valido."""
    return PhysicalDevice(
        udid=udid,
        mode=DeviceMode.NORMAL,
        dfu_variant=None,
        product_id=0x12A8,
        location_id=0x0,
        device_id=1,
        connection_type="USB",
        source="usbmux",
        raw_connections=[],
    )


def _recovery_device() -> PhysicalDevice:
    """Crea un PhysicalDevice en modo Recovery."""
    return PhysicalDevice(
        udid=None,
        mode=DeviceMode.RECOVERY,
        dfu_variant=None,
        product_id=0x1281,
        location_id=0x0,
        device_id=None,
        connection_type=None,
        source="iokit",
        raw_connections=[],
    )


def _dfu_device() -> PhysicalDevice:
    """Crea un PhysicalDevice en modo DFU."""
    return PhysicalDevice(
        udid=None,
        mode=DeviceMode.DFU,
        dfu_variant=DfuVariant.DFU,
        product_id=0x1227,
        location_id=0x0,
        device_id=None,
        connection_type=None,
        source="iokit",
        raw_connections=[],
    )


def _normal_device_no_udid() -> PhysicalDevice:
    """Crea un PhysicalDevice en modo Normal sin UDID (caso de degradacion)."""
    return PhysicalDevice(
        udid=None,
        mode=DeviceMode.NORMAL,
        dfu_variant=None,
        product_id=0x12A8,
        location_id=0x0,
        device_id=4,
        connection_type="USB",
        source="usbmux",
        raw_connections=[],
    )


def _fake_pair_record() -> PairRecord:
    """Crea un PairRecord minimo valido para pruebas."""
    return PairRecord(
        host_id="HOST-ID-001",
        system_buid="BUID-001",
        host_certificate=b"hostcert",
        host_private_key=b"privkey",
    )


# ---------------------------------------------------------------------------
# Suite principal: CheckPairingUseCase
# ---------------------------------------------------------------------------

class TestCheckPairingNormalConPairRecord(unittest.TestCase):
    """Dispositivo Normal + par record existente -> paired=True."""

    def setUp(self) -> None:
        udid = "UDID-NORMAL-001"
        self.device = _normal_device(udid=udid)
        pair_record = _fake_pair_record()
        self.port = FakeUsbmuxPort(pair_records={udid: pair_record})
        self.uc = CheckPairingUseCase(usbmux_port=self.port)

    def test_paired_es_true(self):
        """Modo Normal + par record en usbmuxd -> paired=True."""
        result = self.uc.execute(self.device)
        self.assertTrue(result.paired)

    def test_paired_es_bool_true(self):
        """El valor de paired es exactamente el bool True, no un truthy."""
        result = self.uc.execute(self.device)
        self.assertIs(result.paired, True)

    def test_otros_campos_no_cambian(self):
        """execute() no altera ningun campo distinto a 'paired'."""
        result = self.uc.execute(self.device)
        self.assertEqual(result.udid, self.device.udid)
        self.assertEqual(result.mode, self.device.mode)
        self.assertEqual(result.device_id, self.device.device_id)
        self.assertEqual(result.product_id, self.device.product_id)

    def test_devuelve_copia_no_la_misma_instancia(self):
        """execute() devuelve una nueva instancia (dataclasses.replace), no muta."""
        result = self.uc.execute(self.device)
        self.assertIsNot(result, self.device)


class TestCheckPairingNormalSinPairRecord(unittest.TestCase):
    """Dispositivo Normal sin par record en usbmuxd -> paired=False."""

    def setUp(self) -> None:
        self.device = _normal_device(udid="UDID-NORMAL-002")
        # pair_records vacio: read_pair_record devolvera None para cualquier UDID.
        self.port = FakeUsbmuxPort(pair_records={})
        self.uc = CheckPairingUseCase(usbmux_port=self.port)

    def test_paired_es_false(self):
        """Modo Normal + sin par record en usbmuxd -> paired=False."""
        result = self.uc.execute(self.device)
        self.assertFalse(result.paired)

    def test_paired_es_bool_false(self):
        """El valor de paired es exactamente el bool False, no un falsy."""
        result = self.uc.execute(self.device)
        self.assertIs(result.paired, False)


class TestCheckPairingModoRecovery(unittest.TestCase):
    """Dispositivo en modo Recovery -> paired=None (no aplica)."""

    def setUp(self) -> None:
        self.device = _recovery_device()
        # El port no deberia consultarse para Recovery.
        self.port = FakeUsbmuxPort(pair_records={"UDID-NORMAL-001": _fake_pair_record()})
        self.uc = CheckPairingUseCase(usbmux_port=self.port)

    def test_paired_es_none(self):
        """Recovery no tiene UDID conocido -> paired=None."""
        result = self.uc.execute(self.device)
        self.assertIsNone(result.paired)

    def test_mode_no_cambia(self):
        """El campo 'mode' sigue siendo RECOVERY despues de execute()."""
        result = self.uc.execute(self.device)
        self.assertEqual(result.mode, DeviceMode.RECOVERY)


class TestCheckPairingModoDfu(unittest.TestCase):
    """Dispositivo en modo DFU -> paired=None (no aplica)."""

    def setUp(self) -> None:
        self.device = _dfu_device()
        self.port = FakeUsbmuxPort(pair_records={})
        self.uc = CheckPairingUseCase(usbmux_port=self.port)

    def test_paired_es_none(self):
        """DFU no tiene UDID conocido -> paired=None."""
        result = self.uc.execute(self.device)
        self.assertIsNone(result.paired)


class TestCheckPairingNormalSinUdid(unittest.TestCase):
    """Dispositivo Normal sin UDID (degradacion) -> paired=None."""

    def setUp(self) -> None:
        self.device = _normal_device_no_udid()
        self.port = FakeUsbmuxPort(pair_records={"OTRO-UDID": _fake_pair_record()})
        self.uc = CheckPairingUseCase(usbmux_port=self.port)

    def test_paired_es_none_sin_udid(self):
        """Normal sin UDID -> paired=None (no se puede consultar sin identificador)."""
        result = self.uc.execute(self.device)
        self.assertIsNone(result.paired)


class TestCheckPairingNuncaLanza(unittest.TestCase):
    """CheckPairingUseCase nunca propaga excepciones (contrato best-effort)."""

    def test_resultado_no_none(self):
        """execute() siempre devuelve un PhysicalDevice, nunca None ni lanza."""
        device = _normal_device()
        port = FakeUsbmuxPort(pair_records={device.udid: _fake_pair_record()})
        uc = CheckPairingUseCase(usbmux_port=port)
        result = uc.execute(device)
        self.assertIsNotNone(result)
        self.assertIsInstance(result, PhysicalDevice)

    def test_device_sin_par_no_lanza(self):
        """Sin par record tampoco lanza; devuelve paired=False."""
        device = _normal_device()
        port = FakeUsbmuxPort(pair_records={})
        uc = CheckPairingUseCase(usbmux_port=port)
        result = uc.execute(device)
        self.assertIsInstance(result, PhysicalDevice)
        self.assertIs(result.paired, False)


class TestCheckPairingPairedPorDefecto(unittest.TestCase):
    """El campo 'paired' en PhysicalDevice es None por defecto (sin enriquecimiento)."""

    def test_paired_default_none(self):
        """Un dispositivo recien creado tiene paired=None (no se ha consultado)."""
        device = _normal_device()
        self.assertIsNone(device.paired)

    def test_paired_recovery_default_none(self):
        """Un dispositivo Recovery recien creado tiene paired=None."""
        device = _recovery_device()
        self.assertIsNone(device.paired)


# ---------------------------------------------------------------------------
# Separacion de responsabilidades: DetectDevices NO consulta pair records
# ---------------------------------------------------------------------------

class FakeUsbmuxPortConContador(FakeUsbmuxPort):
    """FakeUsbmuxPort que registra cuantas veces se llama read_pair_record."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.read_pair_record_calls: int = 0

    def read_pair_record(self, udid: str):
        """Sobrescribe para contar las llamadas."""
        self.read_pair_record_calls += 1
        return super().read_pair_record(udid)


class TestDetectDevicesNoLlamaPairRecord(unittest.TestCase):
    """DetectDevicesUseCase no llama a read_pair_record; eso es de CheckPairing."""

    def test_detect_no_llama_read_pair_record(self):
        """detect_uc.execute() nunca invoca read_pair_record (separacion de UCs)."""
        port = FakeUsbmuxPortConContador(
            connections=[],
            available=True,
        )
        iboot_source = FakeIBootSource(devices=[])
        detect_uc = DetectDevicesUseCase(
            usbmux_port=port,
            iboot_source=iboot_source,
        )
        detect_uc.execute()
        self.assertEqual(
            port.read_pair_record_calls,
            0,
            msg="DetectDevicesUseCase no debe llamar a read_pair_record; "
                "esa responsabilidad pertenece a CheckPairingUseCase.",
        )


if __name__ == "__main__":
    unittest.main()
