# -*- coding: utf-8 -*-
"""Pruebas de DetectDevicesUseCase (application/use_cases/detect_devices.py).

Verifica la deteccion de dispositivos en Normal, Recovery y DFU; la dedup
WiFi-sync; el manejo de fuentes caidas (A2); y que nunca escapa ningun
InfrastructureError a la capa de Presentation.

Sin hardware, sin sockets, sin dependencias externas.
"""
import unittest

from pulseboot.domain.entities import RawBootloaderDevice, UsbConnection
from pulseboot.domain.enums import DeviceMode, DfuVariant
from tests.application.fakes.fake_iboot_source import FakeIBootSource
from tests.application.fakes.fake_usbmux_port import FakeUsbmuxPort

# La importacion del caso de uso fallara con ImportError si aun no existe.
# Eso es esperado durante el desarrollo en paralelo; se reporta en la entrega.
from pulseboot.application.use_cases.detect_devices import DetectDevicesUseCase


# ---------------------------------------------------------------------------
# Helpers para construir objetos de prueba
# ---------------------------------------------------------------------------

def _usb_conn(
    udid: str = "UDID_A",
    device_id: int = 1,
    product_id: int = 0x12A8,
    location_id: int = 336592896,
) -> UsbConnection:
    """Crea un UsbConnection de tipo USB con los valores dados."""
    return UsbConnection(
        device_id=device_id,
        udid=udid,
        product_id=product_id,
        location_id=location_id,
        connection_type="USB",
    )


def _net_conn(udid: str = "UDID_A", device_id: int = 2) -> UsbConnection:
    """Crea un UsbConnection de tipo Network (sin product_id ni location_id)."""
    return UsbConnection(
        device_id=device_id,
        udid=udid,
        product_id=None,
        location_id=None,
        connection_type="Network",
    )


def _raw_device(
    product_id: int = 0x1281,
    serial: str = None,
    location_id: int = 100,
) -> RawBootloaderDevice:
    """Crea un RawBootloaderDevice con los valores dados."""
    return RawBootloaderDevice(
        vendor_id=0x05AC,
        product_id=product_id,
        location_id=location_id,
        serial=serial,
        product_name=None,
    )


# ---------------------------------------------------------------------------
# Deteccion basica de modos
# ---------------------------------------------------------------------------

class TestDetectDevicesNormalMode(unittest.TestCase):
    """DetectDevicesUseCase detecta correctamente dispositivos en modo Normal."""

    def test_single_normal_device_via_usbmux(self):
        """Un dispositivo Normal en usbmux -> DetectionResult con un PhysicalDevice NORMAL."""
        conn = _usb_conn(udid="NORMAL_001", device_id=1)
        uc = DetectDevicesUseCase(
            usbmux_port=FakeUsbmuxPort(connections=[conn]),
            iboot_source=FakeIBootSource(),
        )
        result = uc.execute()

        self.assertEqual(len(result.devices), 1)
        device = result.devices[0]
        self.assertEqual(device.mode, DeviceMode.NORMAL)
        self.assertEqual(device.udid, "NORMAL_001")
        self.assertEqual(device.source, "usbmux")

    def test_zero_devices_both_sources_available(self):
        """Sin dispositivos, ambas fuentes disponibles -> lista vacia, fuentes available=True."""
        uc = DetectDevicesUseCase(
            usbmux_port=FakeUsbmuxPort(),
            iboot_source=FakeIBootSource(),
        )
        result = uc.execute()

        self.assertEqual(result.devices, [])
        self.assertTrue(all(s.available for s in result.sources))


class TestDetectDevicesBootloaderModes(unittest.TestCase):
    """DetectDevicesUseCase detecta correctamente dispositivos en Recovery y DFU."""

    def test_recovery_device_via_iokit(self):
        """Dispositivo Recovery (0x1281) -> PhysicalDevice RECOVERY desde IOKit."""
        raw = _raw_device(product_id=0x1281)
        uc = DetectDevicesUseCase(
            usbmux_port=FakeUsbmuxPort(),
            iboot_source=FakeIBootSource(devices=[raw]),
        )
        result = uc.execute()

        self.assertEqual(len(result.devices), 1)
        self.assertEqual(result.devices[0].mode, DeviceMode.RECOVERY)
        self.assertEqual(result.devices[0].source, "iokit")

    def test_dfu_standard_variant_0x1227(self):
        """DFU 0x1227 -> modo DFU, dfu_variant=DFU."""
        raw = _raw_device(product_id=0x1227)
        uc = DetectDevicesUseCase(
            usbmux_port=FakeUsbmuxPort(),
            iboot_source=FakeIBootSource(devices=[raw]),
        )
        result = uc.execute()

        self.assertEqual(result.devices[0].mode, DeviceMode.DFU)
        self.assertEqual(result.devices[0].dfu_variant, DfuVariant.DFU)

    def test_dfu_wtf_variant_0x1222(self):
        """DFU 0x1222 (WTF mode) -> modo DFU, dfu_variant=WTF."""
        raw = _raw_device(product_id=0x1222)
        uc = DetectDevicesUseCase(
            usbmux_port=FakeUsbmuxPort(),
            iboot_source=FakeIBootSource(devices=[raw]),
        )
        result = uc.execute()

        self.assertEqual(result.devices[0].mode, DeviceMode.DFU)
        self.assertEqual(result.devices[0].dfu_variant, DfuVariant.WTF)

    def test_dfu_port_dfu_variant_0xf014(self):
        """DFU 0xF014 (Port DFU, USB-C) -> modo DFU, dfu_variant=PORT_DFU."""
        raw = _raw_device(product_id=0xF014)
        uc = DetectDevicesUseCase(
            usbmux_port=FakeUsbmuxPort(),
            iboot_source=FakeIBootSource(devices=[raw]),
        )
        result = uc.execute()

        self.assertEqual(result.devices[0].mode, DeviceMode.DFU)
        self.assertEqual(result.devices[0].dfu_variant, DfuVariant.PORT_DFU)

    def test_dfu_0x1228_incierto_sin_variant(self):
        """DFU 0x1228 (B3, INCIERTO, sin fuente primaria) -> modo DFU, dfu_variant=None."""
        raw = _raw_device(product_id=0x1228)
        uc = DetectDevicesUseCase(
            usbmux_port=FakeUsbmuxPort(),
            iboot_source=FakeIBootSource(devices=[raw]),
        )
        result = uc.execute()

        self.assertEqual(result.devices[0].mode, DeviceMode.DFU)
        self.assertIsNone(result.devices[0].dfu_variant)

    def test_normal_and_recovery_simultaneously(self):
        """Dispositivo Normal (usbmux) y Recovery (IOKit) al mismo tiempo -> dos entradas."""
        conn = _usb_conn(udid="NORMAL_001", device_id=1)
        raw = _raw_device(product_id=0x1281, location_id=200)
        uc = DetectDevicesUseCase(
            usbmux_port=FakeUsbmuxPort(connections=[conn]),
            iboot_source=FakeIBootSource(devices=[raw]),
        )
        result = uc.execute()

        self.assertEqual(len(result.devices), 2)
        modes = {d.mode for d in result.devices}
        self.assertIn(DeviceMode.NORMAL, modes)
        self.assertIn(DeviceMode.RECOVERY, modes)


# ---------------------------------------------------------------------------
# Deduplicacion WiFi-sync (RF-02 / HU-03)
# ---------------------------------------------------------------------------

class TestDetectDevicesWifiSyncDedup(unittest.TestCase):
    """Mismo UDID con conexion USB y Network -> un solo dispositivo, USB canonico."""

    def test_usb_and_network_same_udid_deduplicado(self):
        """WiFi-sync: un UDID con USB+Network -> un PhysicalDevice con connection_type USB."""
        usb = _usb_conn(udid="WIFI_001", device_id=1, location_id=1000)
        net = _net_conn(udid="WIFI_001", device_id=2)
        uc = DetectDevicesUseCase(
            usbmux_port=FakeUsbmuxPort(connections=[usb, net]),
            iboot_source=FakeIBootSource(),
        )
        result = uc.execute()

        self.assertEqual(len(result.devices), 1)
        self.assertEqual(result.devices[0].udid, "WIFI_001")
        self.assertEqual(result.devices[0].connection_type, "USB")

    def test_dos_udids_distintos_no_se_fusionan(self):
        """Dos UDIDs distintos por USB -> dos dispositivos, no se mezclan."""
        conn_a = _usb_conn(udid="UDID_A", device_id=1, location_id=1000)
        conn_b = _usb_conn(udid="UDID_B", device_id=2, location_id=2000)
        uc = DetectDevicesUseCase(
            usbmux_port=FakeUsbmuxPort(connections=[conn_a, conn_b]),
            iboot_source=FakeIBootSource(),
        )
        result = uc.execute()

        self.assertEqual(len(result.devices), 2)
        udids = {d.udid for d in result.devices}
        self.assertIn("UDID_A", udids)
        self.assertIn("UDID_B", udids)


# ---------------------------------------------------------------------------
# Disponibilidad de fuentes caidas (A2 / RF-01)
# ---------------------------------------------------------------------------

class TestDetectDevicesSourceAvailability(unittest.TestCase):
    """DetectDevicesUseCase gestiona fuentes caidas sin lanzar excepciones."""

    def test_usbmux_unavailable_fuente_marcada_caida(self):
        """usbmuxd caido -> SourceStatus(name='usbmux', available=False) con detail."""
        uc = DetectDevicesUseCase(
            usbmux_port=FakeUsbmuxPort(available=False),
            iboot_source=FakeIBootSource(),
        )
        result = uc.execute()

        usbmux_status = next(s for s in result.sources if s.name == "usbmux")
        self.assertFalse(usbmux_status.available)
        # El caso de uso rellena detail con un mensaje accionable en es-MX.
        self.assertIsNotNone(usbmux_status.detail)
        self.assertIsInstance(usbmux_status.detail, str)
        self.assertGreater(len(usbmux_status.detail), 0)

    def test_iokit_unavailable_fuente_marcada_caida(self):
        """IOKit no disponible -> SourceStatus(name='iokit', available=False) con detail."""
        uc = DetectDevicesUseCase(
            usbmux_port=FakeUsbmuxPort(),
            iboot_source=FakeIBootSource(available=False),
        )
        result = uc.execute()

        iokit_status = next(s for s in result.sources if s.name == "iokit")
        self.assertFalse(iokit_status.available)
        self.assertIsNotNone(iokit_status.detail)

    def test_ambas_fuentes_caidas_lista_vacia(self):
        """Ambas fuentes caidas -> lista vacia, ambas con available=False."""
        uc = DetectDevicesUseCase(
            usbmux_port=FakeUsbmuxPort(available=False),
            iboot_source=FakeIBootSource(available=False),
        )
        result = uc.execute()

        self.assertEqual(result.devices, [])
        self.assertTrue(all(not s.available for s in result.sources))

    def test_usbmux_caido_no_oculta_dispositivos_iokit(self):
        """usbmux caido pero IOKit disponible -> dispositivos IOKit siguen apareciendo."""
        raw = _raw_device(product_id=0x1281)
        uc = DetectDevicesUseCase(
            usbmux_port=FakeUsbmuxPort(available=False),
            iboot_source=FakeIBootSource(devices=[raw]),
        )
        result = uc.execute()

        self.assertEqual(len(result.devices), 1)
        self.assertEqual(result.devices[0].mode, DeviceMode.RECOVERY)

    def test_fuente_caida_distinguible_de_lista_vacia(self):
        """Fuente caida (available=False) es distinguible de lista vacia legitima (available=True)."""
        # Caso vacio legitimo: ambas fuentes disponibles, sin dispositivos.
        uc_vacio = DetectDevicesUseCase(
            usbmux_port=FakeUsbmuxPort(),
            iboot_source=FakeIBootSource(),
        )
        result_vacio = uc_vacio.execute()
        fuentes_vacias = [s for s in result_vacio.sources if not s.available]

        # Caso fuente caida: una fuente no disponible.
        uc_caido = DetectDevicesUseCase(
            usbmux_port=FakeUsbmuxPort(available=False),
            iboot_source=FakeIBootSource(),
        )
        result_caido = uc_caido.execute()
        fuentes_caidas = [s for s in result_caido.sources if not s.available]

        self.assertEqual(len(fuentes_vacias), 0)
        self.assertEqual(len(fuentes_caidas), 1)
        self.assertEqual(fuentes_caidas[0].name, "usbmux")

    def test_result_sources_contiene_ambas_fuentes(self):
        """DetectionResult.sources siempre contiene el estado de usbmux y de iokit."""
        uc = DetectDevicesUseCase(
            usbmux_port=FakeUsbmuxPort(),
            iboot_source=FakeIBootSource(),
        )
        result = uc.execute()

        nombres = {s.name for s in result.sources}
        self.assertIn("usbmux", nombres)
        self.assertIn("iokit", nombres)


if __name__ == "__main__":
    unittest.main()
