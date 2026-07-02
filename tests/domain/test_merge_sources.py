# -*- coding: utf-8 -*-
"""Pruebas unitarias para merge_device_sources (domain/rules.py).

Verifica la deduplicacion USB/Network, la preferencia USB sobre Network para
el mismo UDID, el manejo de múltiples UDIDs y la incorporacion de dispositivos
IOKit en modo Recovery/DFU (excluyendo los que ya cubre usbmux o son UNKNOWN).

Alinea con RF-02 / HU-03 (deduplicacion WiFi-sync).
Sin hardware, sin sockets, sin dependencias externas.
"""
import unittest

from pulseboot.domain.entities import RawBootloaderDevice, UsbConnection
from pulseboot.domain.enums import DeviceMode, DfuVariant
from pulseboot.domain.rules import merge_device_sources

# ---------------------------------------------------------------------------
# Helpers para construir objetos de prueba
# ---------------------------------------------------------------------------

UDID_A = "aabbccddeeff00112233445566778899aabbccdd"
UDID_B = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"


def make_usb_conn(device_id: int, udid: str, product_id: int = 0x12A8,
                  location_id: int = 100) -> UsbConnection:
    """Crea un UsbConnection de tipo USB con los valores dados."""
    return UsbConnection(
        device_id=device_id,
        udid=udid,
        product_id=product_id,
        location_id=location_id,
        connection_type="USB",
    )


def make_network_conn(device_id: int, udid: str) -> UsbConnection:
    """Crea un UsbConnection de tipo Network (sin product_id ni location_id)."""
    return UsbConnection(
        device_id=device_id,
        udid=udid,
        product_id=None,
        location_id=None,
        connection_type="Network",
    )


def make_recovery_raw(serial: str = "abc123", location_id: int = 200,
                      product_id: int = 0x1281) -> RawBootloaderDevice:
    """Crea un RawBootloaderDevice en modo Recovery."""
    return RawBootloaderDevice(
        vendor_id=0x05AC,
        product_id=product_id,
        location_id=location_id,
        serial=serial,
        product_name="Apple Mobile Device (Recovery Mode)",
    )


def make_dfu_raw(serial: str = "dfu456", location_id: int = 300,
                 product_id: int = 0x1227) -> RawBootloaderDevice:
    """Crea un RawBootloaderDevice en modo DFU estandar."""
    return RawBootloaderDevice(
        vendor_id=0x05AC,
        product_id=product_id,
        location_id=location_id,
        serial=serial,
        product_name="Apple Mobile Device (DFU Mode)",
    )


# ---------------------------------------------------------------------------
# Casos de lista vacia
# ---------------------------------------------------------------------------

class TestMergeSourcesEmpty(unittest.TestCase):
    """Entradas vacias producen lista de salida vacia."""

    def test_both_empty(self):
        """Sin conexiones usbmux ni dispositivos IOKit -> lista vacia."""
        result = merge_device_sources([], [])
        self.assertEqual(result, [])

    def test_empty_usbmux_with_iokit(self):
        """Sin conexiones usbmux pero con un dispositivo Recovery en IOKit."""
        raw = make_recovery_raw()
        result = merge_device_sources([], [raw])
        self.assertEqual(len(result), 1)

    def test_usbmux_with_empty_iokit(self):
        """Una conexion usbmux USB sin dispositivos IOKit."""
        conn = make_usb_conn(1, UDID_A)
        result = merge_device_sources([conn], [])
        self.assertEqual(len(result), 1)


# ---------------------------------------------------------------------------
# Deduplicacion USB/Network (RF-02 / HU-03)
# ---------------------------------------------------------------------------

class TestMergeSourcesDedup(unittest.TestCase):
    """WiFi-sync: mismo UDID con conexion USB y Network -> un solo dispositivo USB."""

    def test_usb_and_network_same_udid_dedup_to_usb(self):
        """Mismo UDID por USB y Network -> una entrada, conexion_type='USB'."""
        usb = make_usb_conn(1, UDID_A, location_id=100)
        net = make_network_conn(2, UDID_A)
        result = merge_device_sources([usb, net], [])

        self.assertEqual(len(result), 1)
        device = result[0]
        self.assertEqual(device.udid, UDID_A)
        self.assertEqual(device.connection_type, "USB")
        self.assertEqual(device.mode, DeviceMode.NORMAL)
        self.assertEqual(device.source, "usbmux")

    def test_usb_preferred_regardless_of_order(self):
        """USB es canonico incluso si Network aparece antes en la lista."""
        net = make_network_conn(10, UDID_A)
        usb = make_usb_conn(11, UDID_A, location_id=150)
        result = merge_device_sources([net, usb], [])

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].connection_type, "USB")

    def test_raw_connections_preserved(self):
        """raw_connections tiene AMBAS conexiones originales (para diagnostico)."""
        usb = make_usb_conn(1, UDID_A)
        net = make_network_conn(2, UDID_A)
        result = merge_device_sources([usb, net], [])

        self.assertEqual(len(result[0].raw_connections), 2)

    def test_two_usb_same_udid_dedup_to_one(self):
        """Dos conexiones USB para el mismo UDID -> un solo dispositivo."""
        usb1 = make_usb_conn(1, UDID_A, location_id=100)
        usb2 = make_usb_conn(2, UDID_A, location_id=100)
        result = merge_device_sources([usb1, usb2], [])
        self.assertEqual(len(result), 1)


# ---------------------------------------------------------------------------
# Network-only: dispositivo sin conexion USB
# ---------------------------------------------------------------------------

class TestMergeSourcesNetworkOnly(unittest.TestCase):
    """Un UDID con solo conexion Network no se oculta; aparece como Network."""

    def test_network_only_udid_appears(self):
        """UDID solo con Network -> aparece como PhysicalDevice con connection_type='Network'."""
        net = make_network_conn(5, UDID_B)
        result = merge_device_sources([net], [])

        self.assertEqual(len(result), 1)
        device = result[0]
        self.assertEqual(device.udid, UDID_B)
        self.assertEqual(device.connection_type, "Network")
        self.assertEqual(device.mode, DeviceMode.NORMAL)

    def test_network_only_has_no_product_id(self):
        """Una conexion Network no tiene product_id; el dispositivo lo refleja."""
        net = make_network_conn(5, UDID_B)
        result = merge_device_sources([net], [])
        self.assertIsNone(result[0].product_id)


# ---------------------------------------------------------------------------
# Multiples UDIDs -> multiples entradas
# ---------------------------------------------------------------------------

class TestMergeSourcesMultipleUdids(unittest.TestCase):
    """Dos UDIDs distintos generan dos PhysicalDevice independientes."""

    def test_two_different_udids_produce_two_devices(self):
        """Dos UDIDs distintos por USB -> dos dispositivos distintos."""
        conn_a = make_usb_conn(1, UDID_A, location_id=100)
        conn_b = make_usb_conn(2, UDID_B, location_id=200)
        result = merge_device_sources([conn_a, conn_b], [])

        self.assertEqual(len(result), 2)
        udids = {d.udid for d in result}
        self.assertIn(UDID_A, udids)
        self.assertIn(UDID_B, udids)

    def test_two_udids_one_with_wifi_dedup(self):
        """Un UDID con USB+Network y otro solo con USB -> dos dispositivos."""
        conn_a_usb = make_usb_conn(1, UDID_A, location_id=100)
        conn_a_net = make_network_conn(2, UDID_A)
        conn_b_usb = make_usb_conn(3, UDID_B, location_id=200)
        result = merge_device_sources([conn_a_usb, conn_a_net, conn_b_usb], [])

        self.assertEqual(len(result), 2)
        udids = {d.udid for d in result}
        self.assertIn(UDID_A, udids)
        self.assertIn(UDID_B, udids)


# ---------------------------------------------------------------------------
# Dispositivos IOKit (Recovery / DFU)
# ---------------------------------------------------------------------------

class TestMergeSourcesIokit(unittest.TestCase):
    """Dispositivos IOKit en Recovery y DFU se incluyen con modo correcto."""

    def test_recovery_device_included(self):
        """Un RawBootloaderDevice en Recovery (0x1281) -> PhysicalDevice RECOVERY."""
        raw = make_recovery_raw(serial="ser001", product_id=0x1281)
        result = merge_device_sources([], [raw])

        self.assertEqual(len(result), 1)
        device = result[0]
        self.assertEqual(device.mode, DeviceMode.RECOVERY)
        self.assertEqual(device.udid, "ser001")
        self.assertEqual(device.source, "iokit")
        self.assertIsNone(device.device_id)
        self.assertIsNone(device.connection_type)
        self.assertEqual(device.raw_connections, [])

    def test_dfu_standard_device_included_with_variant(self):
        """Un RawBootloaderDevice DFU estandar (0x1227) -> PhysicalDevice DFU con variante DFU."""
        raw = make_dfu_raw(serial="dfu001", product_id=0x1227)
        result = merge_device_sources([], [raw])

        self.assertEqual(len(result), 1)
        device = result[0]
        self.assertEqual(device.mode, DeviceMode.DFU)
        self.assertEqual(device.dfu_variant, DfuVariant.DFU)

    def test_dfu_wtf_device_included_with_variant(self):
        """RawBootloaderDevice WTF (0x1222) -> PhysicalDevice DFU con variante WTF."""
        raw = make_dfu_raw(serial="wtf001", product_id=0x1222)
        result = merge_device_sources([], [raw])
        device = result[0]
        self.assertEqual(device.mode, DeviceMode.DFU)
        self.assertEqual(device.dfu_variant, DfuVariant.WTF)

    def test_dfu_port_dfu_device_included_with_variant(self):
        """RawBootloaderDevice Port DFU (0xF014) -> PhysicalDevice DFU con variante PORT_DFU."""
        raw = make_dfu_raw(serial="portdfu001", product_id=0xF014)
        result = merge_device_sources([], [raw])
        device = result[0]
        self.assertEqual(device.mode, DeviceMode.DFU)
        self.assertEqual(device.dfu_variant, DfuVariant.PORT_DFU)

    def test_dfu_0x1228_included_without_variant(self):
        """RawBootloaderDevice con 0x1228 (INCIERTO) -> PhysicalDevice DFU, dfu_variant=None."""
        raw = make_dfu_raw(serial="unk001", product_id=0x1228)
        result = merge_device_sources([], [raw])
        device = result[0]
        self.assertEqual(device.mode, DeviceMode.DFU)
        self.assertIsNone(device.dfu_variant)


# ---------------------------------------------------------------------------
# IOKit: productos NORMAL y UNKNOWN se excluyen
# ---------------------------------------------------------------------------

class TestMergeSourcesIokitExclusion(unittest.TestCase):
    """IOKit con product IDs NORMAL o UNKNOWN no genera PhysicalDevice."""

    def test_iokit_normal_product_excluded(self):
        """Un RawBootloaderDevice con idProduct Normal (0x12A8) no se incluye."""
        raw = RawBootloaderDevice(
            vendor_id=0x05AC,
            product_id=0x12A8,
            location_id=500,
            serial="normal_ser",
            product_name="Apple Mobile Device",
        )
        result = merge_device_sources([], [raw])
        self.assertEqual(result, [])

    def test_iokit_unknown_product_excluded(self):
        """Un RawBootloaderDevice con idProduct desconocido (0xBEEF) no se incluye."""
        raw = RawBootloaderDevice(
            vendor_id=0x05AC,
            product_id=0xBEEF,
            location_id=500,
            serial="unk_ser",
            product_name=None,
        )
        result = merge_device_sources([], [raw])
        self.assertEqual(result, [])

    def test_iokit_none_product_id_excluded(self):
        """Un RawBootloaderDevice sin product_id (None) -> UNKNOWN -> se excluye."""
        raw = RawBootloaderDevice(
            vendor_id=0x05AC,
            product_id=None,
            location_id=500,
            serial=None,
            product_name=None,
        )
        result = merge_device_sources([], [raw])
        self.assertEqual(result, [])

    def test_mix_iokit_included_and_excluded(self):
        """Un Recovery y un Normal en IOKit -> solo el Recovery aparece."""
        raw_recovery = make_recovery_raw(serial="rec001", product_id=0x1281)
        raw_normal = RawBootloaderDevice(
            vendor_id=0x05AC, product_id=0x12A8,
            location_id=600, serial="norm001", product_name=None,
        )
        result = merge_device_sources([], [raw_recovery, raw_normal])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].mode, DeviceMode.RECOVERY)


# ---------------------------------------------------------------------------
# Mezcla de usbmux + IOKit
# ---------------------------------------------------------------------------

class TestMergeSourcesMixed(unittest.TestCase):
    """Combinacion de conexiones usbmux y dispositivos IOKit."""

    def test_usbmux_normal_plus_iokit_recovery(self):
        """Un dispositivo Normal (usbmux) y uno Recovery (IOKit) -> dos entradas."""
        conn = make_usb_conn(1, UDID_A)
        raw = make_recovery_raw(serial="recser")
        result = merge_device_sources([conn], [raw])

        self.assertEqual(len(result), 2)
        modes = {d.mode for d in result}
        self.assertIn(DeviceMode.NORMAL, modes)
        self.assertIn(DeviceMode.RECOVERY, modes)

    def test_usbmux_normal_plus_iokit_dfu(self):
        """Un dispositivo Normal (usbmux) y uno DFU (IOKit) -> dos entradas distintas."""
        conn = make_usb_conn(1, UDID_A)
        raw = make_dfu_raw(serial="dfuser")
        result = merge_device_sources([conn], [raw])

        self.assertEqual(len(result), 2)

    def test_all_fields_populated_for_iokit_device(self):
        """Los campos de un dispositivo IOKit tienen los valores esperados."""
        raw = make_recovery_raw(serial="recser2", location_id=750,
                                product_id=0x1282)
        result = merge_device_sources([], [raw])
        device = result[0]

        self.assertEqual(device.product_id, 0x1282)
        self.assertEqual(device.location_id, 750)
        self.assertEqual(device.udid, "recser2")
        self.assertIsNone(device.device_id)
        self.assertIsNone(device.connection_type)
        self.assertEqual(device.dfu_variant, None)
        self.assertIsNone(device.product_type)
        self.assertIsNone(device.product_name)

    def test_iokit_serial_none_allowed(self):
        """Un dispositivo DFU sin serial (udid=None) se incluye correctamente."""
        raw = RawBootloaderDevice(
            vendor_id=0x05AC,
            product_id=0x1227,
            location_id=800,
            serial=None,
            product_name=None,
        )
        result = merge_device_sources([], [raw])
        self.assertEqual(len(result), 1)
        self.assertIsNone(result[0].udid)


# ---------------------------------------------------------------------------
# Conexiones usbmux sin UDID
# ---------------------------------------------------------------------------

class TestMergeSourcesNoUdid(unittest.TestCase):
    """Conexiones usbmux con UDID vacio se incluyen como Normal con udid=None."""

    def test_connection_without_udid_included(self):
        """Una conexion usbmux con udid='' se incluye con udid=None."""
        conn = UsbConnection(
            device_id=99,
            udid="",
            product_id=0x12A8,
            location_id=900,
            connection_type="USB",
        )
        result = merge_device_sources([conn], [])
        self.assertEqual(len(result), 1)
        self.assertIsNone(result[0].udid)
        self.assertEqual(result[0].mode, DeviceMode.NORMAL)


if __name__ == "__main__":
    unittest.main()
