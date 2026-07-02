# -*- coding: utf-8 -*-
"""Pruebas unitarias para las entidades y value objects del dominio
(domain/entities.py).

Verifica la construccion correcta de los dataclasses, las invariantes de
inmutabilidad (frozen=True donde corresponde), los valores por defecto de
los campos opcionales y las reglas de semantica documentadas en el Domain
(en particular que PhysicalDevice NO tiene atributo 'serial').
Sin hardware, sin sockets, sin dependencias externas.
"""
import unittest

from pulseboot.domain.entities import (
    BootloaderDevices,
    DetectionResult,
    DeviceDiagnostics,
    PhysicalDevice,
    PairRecord,
    RawBootloaderDevice,
    SourceStatus,
    UsbConnection,
    UsbmuxConnections,
)
from pulseboot.domain.enums import DeviceMode, DfuVariant


# ---------------------------------------------------------------------------
# UsbConnection
# ---------------------------------------------------------------------------

class TestUsbConnection(unittest.TestCase):
    """UsbConnection es un value object inmutable (frozen=True)."""

    def _make(self) -> UsbConnection:
        return UsbConnection(
            device_id=1,
            udid="aabbccddeeff",
            product_id=0x12A8,
            location_id=100,
            connection_type="USB",
        )

    def test_construction_stores_all_fields(self):
        """Todos los campos se almacenan correctamente."""
        conn = self._make()
        self.assertEqual(conn.device_id, 1)
        self.assertEqual(conn.udid, "aabbccddeeff")
        self.assertEqual(conn.product_id, 0x12A8)
        self.assertEqual(conn.location_id, 100)
        self.assertEqual(conn.connection_type, "USB")

    def test_is_frozen(self):
        """Intentar mutar un campo lanza FrozenInstanceError (frozen=True)."""
        conn = self._make()
        with self.assertRaises(Exception):
            conn.device_id = 99  # type: ignore[misc]

    def test_optional_fields_accept_none(self):
        """product_id y location_id pueden ser None (conexion Network)."""
        conn = UsbConnection(
            device_id=2,
            udid="aabbccddeeff",
            product_id=None,
            location_id=None,
            connection_type="Network",
        )
        self.assertIsNone(conn.product_id)
        self.assertIsNone(conn.location_id)

    def test_equality_by_value(self):
        """Dos UsbConnection con los mismos valores son iguales."""
        conn1 = self._make()
        conn2 = self._make()
        self.assertEqual(conn1, conn2)

    def test_different_device_id_not_equal(self):
        """Dos UsbConnection con device_id distinto no son iguales."""
        conn1 = self._make()
        conn2 = UsbConnection(
            device_id=999,
            udid="aabbccddeeff",
            product_id=0x12A8,
            location_id=100,
            connection_type="USB",
        )
        self.assertNotEqual(conn1, conn2)


# ---------------------------------------------------------------------------
# RawBootloaderDevice
# ---------------------------------------------------------------------------

class TestRawBootloaderDevice(unittest.TestCase):
    """RawBootloaderDevice es un value object inmutable (frozen=True)."""

    def _make(self) -> RawBootloaderDevice:
        return RawBootloaderDevice(
            vendor_id=0x05AC,
            product_id=0x1281,
            location_id=200,
            serial="ECID:00001234",
            product_name="Apple Mobile Device (Recovery Mode)",
        )

    def test_construction_stores_all_fields(self):
        """Todos los campos se almacenan correctamente."""
        raw = self._make()
        self.assertEqual(raw.vendor_id, 0x05AC)
        self.assertEqual(raw.product_id, 0x1281)
        self.assertEqual(raw.location_id, 200)
        self.assertEqual(raw.serial, "ECID:00001234")
        self.assertEqual(raw.product_name, "Apple Mobile Device (Recovery Mode)")

    def test_is_frozen(self):
        """Intentar mutar un campo lanza FrozenInstanceError (frozen=True)."""
        raw = self._make()
        with self.assertRaises(Exception):
            raw.product_id = 0x1282  # type: ignore[misc]

    def test_optional_fields_accept_none(self):
        """serial, product_name, product_id y location_id pueden ser None."""
        raw = RawBootloaderDevice(
            vendor_id=0x05AC,
            product_id=None,
            location_id=None,
            serial=None,
            product_name=None,
        )
        self.assertIsNone(raw.product_id)
        self.assertIsNone(raw.location_id)
        self.assertIsNone(raw.serial)
        self.assertIsNone(raw.product_name)


# ---------------------------------------------------------------------------
# PhysicalDevice
# ---------------------------------------------------------------------------

class TestPhysicalDevice(unittest.TestCase):
    """PhysicalDevice NO es frozen (sus campos aditivos se actualizan en runtime)."""

    def _make_normal(self) -> PhysicalDevice:
        return PhysicalDevice(
            udid="normal_udid",
            mode=DeviceMode.NORMAL,
            dfu_variant=None,
            product_id=0x12A8,
            location_id=100,
            device_id=5,
            connection_type="USB",
            source="usbmux",
            raw_connections=[],
        )

    def _make_dfu(self) -> PhysicalDevice:
        return PhysicalDevice(
            udid="dfu_udid",
            mode=DeviceMode.DFU,
            dfu_variant=DfuVariant.DFU,
            product_id=0x1227,
            location_id=300,
            device_id=None,
            connection_type=None,
            source="iokit",
            raw_connections=[],
        )

    def test_construction_normal_device(self):
        """Dispositivo Normal (usbmux) se construye con todos los campos."""
        d = self._make_normal()
        self.assertEqual(d.udid, "normal_udid")
        self.assertEqual(d.mode, DeviceMode.NORMAL)
        self.assertIsNone(d.dfu_variant)
        self.assertEqual(d.product_id, 0x12A8)
        self.assertEqual(d.source, "usbmux")

    def test_construction_dfu_device(self):
        """Dispositivo DFU (iokit) se construye con dfu_variant y sin device_id."""
        d = self._make_dfu()
        self.assertEqual(d.mode, DeviceMode.DFU)
        self.assertEqual(d.dfu_variant, DfuVariant.DFU)
        self.assertIsNone(d.device_id)
        self.assertIsNone(d.connection_type)

    def test_product_type_defaults_to_none(self):
        """product_type tiene None como valor por defecto (D-P1)."""
        d = self._make_normal()
        self.assertIsNone(d.product_type)

    def test_product_name_defaults_to_none(self):
        """product_name tiene None como valor por defecto (D-P1)."""
        d = self._make_normal()
        self.assertIsNone(d.product_name)

    def test_paired_defaults_to_none(self):
        """paired tiene None como valor por defecto (P5/RF-14)."""
        d = self._make_normal()
        self.assertIsNone(d.paired)

    def test_paired_defaults_to_none_dfu(self):
        """paired es None por defecto en dispositivos DFU (no aplica)."""
        d = self._make_dfu()
        self.assertIsNone(d.paired)

    def test_paired_can_be_set_true(self):
        """paired puede asignarse a True (existe par record)."""
        d = self._make_normal()
        d.paired = True
        self.assertIs(d.paired, True)

    def test_paired_can_be_set_false(self):
        """paired puede asignarse a False (sin par record en usbmuxd)."""
        d = self._make_normal()
        d.paired = False
        self.assertIs(d.paired, False)

    def test_product_type_can_be_set(self):
        """product_type se puede asignar despues de la construccion (mutable)."""
        d = self._make_normal()
        d.product_type = "iPhone15,2"
        self.assertEqual(d.product_type, "iPhone15,2")

    def test_product_name_can_be_set(self):
        """product_name se puede asignar despues de la construccion (mutable)."""
        d = self._make_normal()
        d.product_name = "iPhone 14 Pro"
        self.assertEqual(d.product_name, "iPhone 14 Pro")

    def test_no_serial_attribute(self):
        """PhysicalDevice NO tiene atributo 'serial' (invariante del Domain).

        El formatter proyecta serial == udid; no existe una segunda fuente de verdad.
        Ver ARQUITECTURA.md v1.2 seccion 3.1 y 3.4.
        """
        d = self._make_normal()
        self.assertFalse(
            hasattr(d, "serial"),
            msg="PhysicalDevice no debe tener atributo 'serial'; el formatter "
                "proyecta serial desde udid.",
        )

    def test_udid_can_be_none_for_iokit_device(self):
        """udid puede ser None en dispositivos DFU que no exponen iSerial."""
        d = PhysicalDevice(
            udid=None,
            mode=DeviceMode.DFU,
            dfu_variant=DfuVariant.WTF,
            product_id=0x1222,
            location_id=400,
            device_id=None,
            connection_type=None,
            source="iokit",
            raw_connections=[],
        )
        self.assertIsNone(d.udid)

    def test_dfu_variant_none_for_non_dfu_modes(self):
        """En modos NORMAL y RECOVERY, dfu_variant es None."""
        for mode in (DeviceMode.NORMAL, DeviceMode.RECOVERY):
            with self.subTest(mode=mode):
                d = PhysicalDevice(
                    udid="test",
                    mode=mode,
                    dfu_variant=None,
                    product_id=0x12A8,
                    location_id=100,
                    device_id=1,
                    connection_type="USB",
                    source="usbmux",
                    raw_connections=[],
                )
                self.assertIsNone(d.dfu_variant)

    def test_all_dfu_variants_accepted(self):
        """Todos los valores de DfuVariant se asignan correctamente."""
        for variant in DfuVariant:
            with self.subTest(variant=variant):
                d = PhysicalDevice(
                    udid="test",
                    mode=DeviceMode.DFU,
                    dfu_variant=variant,
                    product_id=0x1227,
                    location_id=100,
                    device_id=None,
                    connection_type=None,
                    source="iokit",
                    raw_connections=[],
                )
                self.assertEqual(d.dfu_variant, variant)


# ---------------------------------------------------------------------------
# SourceStatus
# ---------------------------------------------------------------------------

class TestSourceStatus(unittest.TestCase):
    """SourceStatus es un value object inmutable (frozen=True)."""

    def test_construction_available(self):
        """SourceStatus disponible se construye correctamente."""
        status = SourceStatus(name="usbmux", available=True)
        self.assertEqual(status.name, "usbmux")
        self.assertTrue(status.available)
        self.assertIsNone(status.detail)

    def test_construction_unavailable_with_detail(self):
        """SourceStatus no disponible con mensaje accionable."""
        status = SourceStatus(
            name="iokit",
            available=False,
            detail="IOKit no disponible; verifica los permisos.",
        )
        self.assertFalse(status.available)
        self.assertIsNotNone(status.detail)

    def test_is_frozen(self):
        """SourceStatus es inmutable."""
        status = SourceStatus(name="usbmux", available=True)
        with self.assertRaises(Exception):
            status.available = False  # type: ignore[misc]


# ---------------------------------------------------------------------------
# UsbmuxConnections y BootloaderDevices
# ---------------------------------------------------------------------------

class TestUsbmuxConnections(unittest.TestCase):
    """UsbmuxConnections empaqueta status + lista de conexiones."""

    def test_construction_with_connections(self):
        """Se construye con estado disponible y lista de conexiones."""
        status = SourceStatus(name="usbmux", available=True)
        conn = UsbConnection(
            device_id=1, udid="abc", product_id=0x12A8,
            location_id=100, connection_type="USB",
        )
        uc = UsbmuxConnections(status=status, connections=[conn])
        self.assertIs(uc.status, status)
        self.assertEqual(len(uc.connections), 1)

    def test_construction_unavailable_empty(self):
        """Se construye con estado no disponible y lista vacia."""
        status = SourceStatus(name="usbmux", available=False)
        uc = UsbmuxConnections(status=status, connections=[])
        self.assertFalse(uc.status.available)
        self.assertEqual(uc.connections, [])


class TestBootloaderDevices(unittest.TestCase):
    """BootloaderDevices empaqueta status + lista de RawBootloaderDevice."""

    def test_construction_with_devices(self):
        """Se construye con estado disponible y lista de dispositivos."""
        status = SourceStatus(name="iokit", available=True)
        raw = RawBootloaderDevice(
            vendor_id=0x05AC, product_id=0x1281,
            location_id=200, serial="abc", product_name=None,
        )
        bd = BootloaderDevices(status=status, devices=[raw])
        self.assertIs(bd.status, status)
        self.assertEqual(len(bd.devices), 1)

    def test_construction_unavailable_empty(self):
        """Se construye con estado no disponible y lista vacia."""
        status = SourceStatus(name="iokit", available=False)
        bd = BootloaderDevices(status=status, devices=[])
        self.assertFalse(bd.status.available)
        self.assertEqual(bd.devices, [])


# ---------------------------------------------------------------------------
# DetectionResult
# ---------------------------------------------------------------------------

class TestDetectionResult(unittest.TestCase):
    """DetectionResult combina la lista de dispositivos con el estado de fuentes."""

    def test_construction(self):
        """Se construye correctamente con dispositivos y fuentes."""
        status_usbmux = SourceStatus(name="usbmux", available=True)
        status_iokit = SourceStatus(name="iokit", available=True)
        result = DetectionResult(devices=[], sources=[status_usbmux, status_iokit])
        self.assertEqual(result.devices, [])
        self.assertEqual(len(result.sources), 2)


# ---------------------------------------------------------------------------
# PairRecord
# ---------------------------------------------------------------------------

class TestPairRecord(unittest.TestCase):
    """PairRecord almacena las credenciales de emparejamiento del host."""

    def test_construction(self):
        """Se construye con todos los campos correctamente."""
        pr = PairRecord(
            host_id="00112233-4455-6677-8899-AABBCCDDEEFF",
            system_buid="SYSBUID-1234",
            host_certificate=b"-----BEGIN CERTIFICATE-----",
            host_private_key=b"-----BEGIN PRIVATE KEY-----",
        )
        self.assertIn("00112233", pr.host_id)
        self.assertEqual(pr.system_buid, "SYSBUID-1234")
        self.assertIsInstance(pr.host_certificate, bytes)
        self.assertIsInstance(pr.host_private_key, bytes)

    def test_system_buid_can_be_none(self):
        """system_buid puede ser None (campo opcional del pair record)."""
        pr = PairRecord(
            host_id="some-id",
            system_buid=None,
            host_certificate=b"cert",
            host_private_key=b"key",
        )
        self.assertIsNone(pr.system_buid)

    def test_is_frozen(self):
        """PairRecord es inmutable (frozen=True)."""
        pr = PairRecord(
            host_id="id",
            system_buid=None,
            host_certificate=b"cert",
            host_private_key=b"key",
        )
        with self.assertRaises(Exception):
            pr.host_id = "otro"  # type: ignore[misc]


# ---------------------------------------------------------------------------
# DeviceDiagnostics (P7, RF-12)
# ---------------------------------------------------------------------------

class TestDeviceDiagnostics(unittest.TestCase):
    """DeviceDiagnostics es un value object inmutable (frozen=True, RF-12/P7)."""

    def _make(self) -> DeviceDiagnostics:
        return DeviceDiagnostics(
            product_version="17.5",
            device_class="iPhone",
            unique_device_id="AABBCCDDEEFF0011",
            product_type="iPhone14,2",
            build_version="21F79",
            hardware_model="D17AP",
            serial_number="ABCD1234",
            battery_level=None,
            is_charging=None,
            storage_used_bytes=None,
            storage_total_bytes=None,
            ecid=None,
            activation_state=None,
        )

    def test_construction_with_all_fields(self) -> None:
        """Todos los campos se almacenan correctamente."""
        d = self._make()
        self.assertEqual(d.product_version, "17.5")
        self.assertEqual(d.device_class, "iPhone")
        self.assertEqual(d.unique_device_id, "AABBCCDDEEFF0011")
        self.assertEqual(d.product_type, "iPhone14,2")
        self.assertEqual(d.build_version, "21F79")
        self.assertEqual(d.hardware_model, "D17AP")
        self.assertEqual(d.serial_number, "ABCD1234")

    def test_is_frozen(self) -> None:
        """Intentar mutar cualquier campo lanza FrozenInstanceError (frozen=True)."""
        d = self._make()
        with self.assertRaises(Exception):
            d.product_version = "18.0"  # type: ignore[misc]

    def test_optional_fields_default_to_none(self) -> None:
        """Todos los campos son opcionales y tienen None como valor por defecto."""
        d = DeviceDiagnostics()
        self.assertIsNone(d.product_version)
        self.assertIsNone(d.device_class)
        self.assertIsNone(d.unique_device_id)
        self.assertIsNone(d.product_type)
        self.assertIsNone(d.build_version)
        self.assertIsNone(d.hardware_model)
        self.assertIsNone(d.serial_number)
        self.assertIsNone(d.battery_level)
        self.assertIsNone(d.is_charging)
        self.assertIsNone(d.storage_used_bytes)
        self.assertIsNone(d.storage_total_bytes)
        self.assertIsNone(d.ecid)
        self.assertIsNone(d.activation_state)

    def test_pending_hardware_fields_are_none(self) -> None:
        """battery_level/storage quedan None cuando no se obtienen de hardware."""
        d = self._make()
        self.assertIsNone(d.battery_level)
        self.assertIsNone(d.is_charging)
        self.assertIsNone(d.storage_used_bytes)
        self.assertIsNone(d.storage_total_bytes)
        # ecid y activation_state son best-effort/INCIERTO:
        # el fixture los construye con None; en hardware pueden ser no-None.
        self.assertIsNone(d.ecid)
        self.assertIsNone(d.activation_state)

    def test_ecid_can_be_hex_string(self) -> None:
        """ecid puede ser cadena hex (best-effort/INCIERTO, Paso A)."""
        d = DeviceDiagnostics(ecid="0x1A2B3C4D5E6F0011")
        self.assertEqual(d.ecid, "0x1A2B3C4D5E6F0011")

    def test_activation_state_can_be_string(self) -> None:
        """activation_state puede ser cadena (best-effort/INCIERTO, Paso A)."""
        d = DeviceDiagnostics(activation_state="Activated")
        self.assertEqual(d.activation_state, "Activated")

    def test_equality_by_value(self) -> None:
        """Dos DeviceDiagnostics con los mismos valores son iguales (frozen dataclass)."""
        d1 = self._make()
        d2 = self._make()
        self.assertEqual(d1, d2)

    def test_different_values_not_equal(self) -> None:
        """DeviceDiagnostics con product_version distinto no son iguales."""
        d1 = self._make()
        d2 = DeviceDiagnostics(product_version="18.0")
        self.assertNotEqual(d1, d2)


if __name__ == "__main__":
    unittest.main()
