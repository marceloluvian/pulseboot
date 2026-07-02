# -*- coding: utf-8 -*-
"""Pruebas de DescribeDeviceUseCase (application/use_cases/describe_device.py).

Verifica el enriquecimiento de PhysicalDevice Normal con product_type y
product_name; que Recovery/DFU no consultan el gateway; que un ProductType
fuera de la tabla deja product_name en None; y que execute() nunca lanza.

Sin hardware, sin sockets, sin dependencias externas.
"""
import unittest

from pulseboot.domain.entities import PhysicalDevice
from pulseboot.domain.enums import DeviceMode, DfuVariant
from tests.application.fakes.fake_device_info_gateway import FakeDeviceInfoGateway

from pulseboot.application.use_cases.describe_device import DescribeDeviceUseCase


# ---------------------------------------------------------------------------
# Helpers para construir PhysicalDevice de prueba
# ---------------------------------------------------------------------------

def _normal_device(udid: str = "ABC123") -> PhysicalDevice:
    """Crea un PhysicalDevice en modo Normal sin enriquecer."""
    return PhysicalDevice(
        udid=udid,
        mode=DeviceMode.NORMAL,
        dfu_variant=None,
        product_id=0x12A8,
        location_id=1000,
        device_id=1,
        connection_type="USB",
        source="usbmux",
        raw_connections=[],
        product_type=None,
        product_name=None,
    )


def _recovery_device() -> PhysicalDevice:
    """Crea un PhysicalDevice en modo Recovery."""
    return PhysicalDevice(
        udid=None,
        mode=DeviceMode.RECOVERY,
        dfu_variant=None,
        product_id=0x1281,
        location_id=1000,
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
        location_id=1000,
        device_id=None,
        connection_type=None,
        source="iokit",
        raw_connections=[],
    )


# ---------------------------------------------------------------------------
# Enriquecimiento de dispositivos Normal
# ---------------------------------------------------------------------------

class TestDescribeDeviceNormalMode(unittest.TestCase):
    """DescribeDeviceUseCase enriquece dispositivos Normal con product_type y product_name."""

    def test_product_type_en_tabla_resuelve_nombre_comercial(self):
        """ProductType conocido en la tabla -> product_name con nombre comercial."""
        device = _normal_device(udid="ABC123")
        # iPhone15,2 -> "iPhone 14 Pro" segun domain/product_names.py
        gateway = FakeDeviceInfoGateway(product_types={"ABC123": "iPhone15,2"})
        uc = DescribeDeviceUseCase(device_info_gateway=gateway)

        result = uc.execute(device=device)

        self.assertEqual(result.product_type, "iPhone15,2")
        self.assertEqual(result.product_name, "iPhone 14 Pro")

    def test_product_type_en_tabla_iphone_15_pro(self):
        """ProductType iPhone16,1 -> 'iPhone 15 Pro' segun la tabla comercial."""
        device = _normal_device(udid="DEF456")
        gateway = FakeDeviceInfoGateway(product_types={"DEF456": "iPhone16,1"})
        uc = DescribeDeviceUseCase(device_info_gateway=gateway)

        result = uc.execute(device=device)

        self.assertEqual(result.product_type, "iPhone16,1")
        self.assertEqual(result.product_name, "iPhone 15 Pro")

    def test_gateway_devuelve_none_ambos_campos_none(self):
        """Gateway devuelve None (fallo/no disponible) -> product_type y product_name son None."""
        device = _normal_device(udid="NODATA")
        gateway = FakeDeviceInfoGateway()  # sin product_types configurados
        uc = DescribeDeviceUseCase(device_info_gateway=gateway)

        result = uc.execute(device=device)

        self.assertIsNone(result.product_type)
        self.assertIsNone(result.product_name)

    def test_product_type_fuera_de_tabla_product_name_es_none(self):
        """ProductType obtenido pero no esta en la tabla -> product_type poblado, product_name=None."""
        device = _normal_device(udid="UNKNOWN_MODEL")
        # Tipo inexistente en la tabla del dominio.
        gateway = FakeDeviceInfoGateway(product_types={"UNKNOWN_MODEL": "iPhoneXX,99"})
        uc = DescribeDeviceUseCase(device_info_gateway=gateway)

        result = uc.execute(device=device)

        self.assertEqual(result.product_type, "iPhoneXX,99")
        self.assertIsNone(result.product_name)

    def test_se_consulta_el_gateway_para_dispositivo_normal(self):
        """Para un dispositivo Normal, el gateway recibe exactamente una llamada."""
        device = _normal_device(udid="QUERIED")
        gateway = FakeDeviceInfoGateway(product_types={"QUERIED": "iPhone15,2"})
        uc = DescribeDeviceUseCase(device_info_gateway=gateway)

        uc.execute(device=device)

        self.assertEqual(gateway.calls, ["QUERIED"])


# ---------------------------------------------------------------------------
# Recovery y DFU: no se consulta el gateway
# ---------------------------------------------------------------------------

class TestDescribeDeviceBootloaderModes(unittest.TestCase):
    """DescribeDeviceUseCase no consulta lockdown en Recovery ni DFU (sin acceso)."""

    def test_recovery_no_llama_gateway(self):
        """Dispositivo Recovery -> no se llama get_product_type; ambos campos None."""
        device = _recovery_device()
        gateway = FakeDeviceInfoGateway(product_types={"ignored": "iPhone15,2"})
        uc = DescribeDeviceUseCase(device_info_gateway=gateway)

        result = uc.execute(device=device)

        self.assertIsNone(result.product_type)
        self.assertIsNone(result.product_name)
        self.assertEqual(len(gateway.calls), 0)

    def test_dfu_no_llama_gateway(self):
        """Dispositivo DFU -> no se llama get_product_type; ambos campos None."""
        device = _dfu_device()
        gateway = FakeDeviceInfoGateway(product_types={"ignored": "iPhone15,2"})
        uc = DescribeDeviceUseCase(device_info_gateway=gateway)

        result = uc.execute(device=device)

        self.assertIsNone(result.product_type)
        self.assertIsNone(result.product_name)
        self.assertEqual(len(gateway.calls), 0)


# ---------------------------------------------------------------------------
# Contrato de robustez: nunca lanza
# ---------------------------------------------------------------------------

class TestDescribeDeviceNeverRaises(unittest.TestCase):
    """DescribeDeviceUseCase nunca lanza excepcion; la ausencia de datos es normal."""

    def test_execute_nunca_lanza_con_gateway_devolviendo_none(self):
        """execute() no lanza aunque el gateway devuelva None para cualquier udid."""
        device = _normal_device(udid="ANY_UDID")
        gateway = FakeDeviceInfoGateway()  # siempre None
        uc = DescribeDeviceUseCase(device_info_gateway=gateway)

        try:
            result = uc.execute(device=device)
        except Exception as exc:
            self.fail(
                "DescribeDeviceUseCase lanzo inesperadamente: {}".format(exc)
            )

    def test_execute_devuelve_physical_device(self):
        """execute() devuelve siempre un PhysicalDevice."""
        device = _normal_device(udid="ABC123")
        gateway = FakeDeviceInfoGateway(product_types={"ABC123": "iPhone15,2"})
        uc = DescribeDeviceUseCase(device_info_gateway=gateway)

        result = uc.execute(device=device)

        self.assertIsInstance(result, PhysicalDevice)

    def test_execute_recovery_nunca_lanza(self):
        """execute() con dispositivo Recovery no lanza aunque no se consulte nada."""
        device = _recovery_device()
        uc = DescribeDeviceUseCase(device_info_gateway=FakeDeviceInfoGateway())

        try:
            uc.execute(device=device)
        except Exception as exc:
            self.fail(
                "DescribeDeviceUseCase lanzo con Recovery: {}".format(exc)
            )


if __name__ == "__main__":
    unittest.main()
