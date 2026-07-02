# -*- coding: utf-8 -*-
"""Pruebas unitarias para classify_mode (domain/rules.py).

Verifica que cada idProduct de Apple se traduce al DeviceMode correcto,
incluyendo las ramas para productos desconocidos y el valor None.
Sin hardware, sin sockets, sin dependencias externas.
"""
import unittest

from pulseboot.domain.constants import (
    DFU_PRODUCTS,
    NORMAL_PRODUCTS,
    PRODUCT_DFU,
    PRODUCT_PORT_DFU,
    PRODUCT_WTF,
    RECOVERY_PRODUCTS,
)
from pulseboot.domain.enums import DeviceMode
from pulseboot.domain.rules import classify_mode


class TestClassifyModeRecovery(unittest.TestCase):
    """Cada product ID del conjunto RECOVERY_PRODUCTS -> DeviceMode.RECOVERY."""

    def test_recovery_mode_1(self):
        """0x1280 (IRECV_K_RECOVERY_MODE_1) se clasifica como RECOVERY."""
        self.assertEqual(classify_mode(0x1280), DeviceMode.RECOVERY)

    def test_recovery_mode_2(self):
        """0x1281 (IRECV_K_RECOVERY_MODE_2, el mas comun) se clasifica como RECOVERY."""
        self.assertEqual(classify_mode(0x1281), DeviceMode.RECOVERY)

    def test_recovery_mode_3(self):
        """0x1282 (IRECV_K_RECOVERY_MODE_3) se clasifica como RECOVERY."""
        self.assertEqual(classify_mode(0x1282), DeviceMode.RECOVERY)

    def test_recovery_mode_4(self):
        """0x1283 (IRECV_K_RECOVERY_MODE_4) se clasifica como RECOVERY."""
        self.assertEqual(classify_mode(0x1283), DeviceMode.RECOVERY)

    def test_all_recovery_products_coverage(self):
        """Todos los miembros de RECOVERY_PRODUCTS -> DeviceMode.RECOVERY.

        Protege contra agregar un ID al conjunto sin actualizar los tests
        individuales.
        """
        for pid in RECOVERY_PRODUCTS:
            with self.subTest(product_id=hex(pid)):
                self.assertEqual(classify_mode(pid), DeviceMode.RECOVERY)


class TestClassifyModeDfu(unittest.TestCase):
    """Cada product ID del conjunto DFU_PRODUCTS -> DeviceMode.DFU."""

    def test_dfu_standard(self):
        """0x1227 (IRECV_K_DFU_MODE, DFU estandar) se clasifica como DFU."""
        self.assertEqual(classify_mode(PRODUCT_DFU), DeviceMode.DFU)

    def test_dfu_wtf(self):
        """0x1222 (IRECV_K_WTF_MODE, DFU previo / restore) se clasifica como DFU."""
        self.assertEqual(classify_mode(PRODUCT_WTF), DeviceMode.DFU)

    def test_dfu_port(self):
        """0xF014 (IRECV_K_PORT_DFU_MODE, USB-C / hubs Apple) se clasifica como DFU."""
        self.assertEqual(classify_mode(PRODUCT_PORT_DFU), DeviceMode.DFU)

    def test_dfu_0x1228_incierto(self):
        """0x1228 (B3 INCIERTO, sin fuente primaria) se clasifica como DFU con dfu_variant=None.

        El Domain lo tolera como DFU por ser miembro de DFU_PRODUCTS aunque
        no esta respaldado por libirecovery.h.
        """
        self.assertEqual(classify_mode(0x1228), DeviceMode.DFU)

    def test_all_dfu_products_coverage(self):
        """Todos los miembros de DFU_PRODUCTS -> DeviceMode.DFU."""
        for pid in DFU_PRODUCTS:
            with self.subTest(product_id=hex(pid)):
                self.assertEqual(classify_mode(pid), DeviceMode.DFU)


class TestClassifyModeNormal(unittest.TestCase):
    """Cada product ID del conjunto NORMAL_PRODUCTS -> DeviceMode.NORMAL."""

    def test_normal_modern(self):
        """0x12A8 (iPhone 5 y posteriores, modo normal) se clasifica como NORMAL."""
        self.assertEqual(classify_mode(0x12A8), DeviceMode.NORMAL)

    def test_normal_legacy(self):
        """0x1290 (iPhone original / legacy, modo normal) se clasifica como NORMAL."""
        self.assertEqual(classify_mode(0x1290), DeviceMode.NORMAL)

    def test_all_normal_products_coverage(self):
        """Todos los miembros de NORMAL_PRODUCTS -> DeviceMode.NORMAL."""
        for pid in NORMAL_PRODUCTS:
            with self.subTest(product_id=hex(pid)):
                self.assertEqual(classify_mode(pid), DeviceMode.NORMAL)


class TestClassifyModeUnknown(unittest.TestCase):
    """product_id None o no reconocido -> DeviceMode.UNKNOWN."""

    def test_none_returns_unknown(self):
        """None como product_id devuelve UNKNOWN (sin excepcion)."""
        self.assertEqual(classify_mode(None), DeviceMode.UNKNOWN)

    def test_unrecognized_id_returns_unknown(self):
        """Un idProduct de Apple no listado en ningun conjunto devuelve UNKNOWN."""
        self.assertEqual(classify_mode(0xBEEF), DeviceMode.UNKNOWN)

    def test_zero_returns_unknown(self):
        """0 no es un product ID valido de Apple; devuelve UNKNOWN."""
        self.assertEqual(classify_mode(0), DeviceMode.UNKNOWN)

    def test_negative_returns_unknown(self):
        """Un entero negativo no es un product ID USB valido; devuelve UNKNOWN."""
        self.assertEqual(classify_mode(-1), DeviceMode.UNKNOWN)

    def test_vendor_id_alone_returns_unknown(self):
        """El Vendor ID de Apple (0x05AC) no es un product ID; devuelve UNKNOWN."""
        self.assertEqual(classify_mode(0x05AC), DeviceMode.UNKNOWN)


class TestClassifyModeReturnType(unittest.TestCase):
    """classify_mode siempre devuelve una instancia de DeviceMode."""

    def test_returns_device_mode_instance(self):
        """El valor de retorno es siempre un miembro de DeviceMode."""
        for pid in [0x1281, 0x1227, 0x12A8, 0xBEEF, None]:
            with self.subTest(product_id=pid):
                result = classify_mode(pid)
                self.assertIsInstance(result, DeviceMode)

    def test_mode_values_are_stable_strings(self):
        """Los valores de DeviceMode son cadenas estandar del contrato JSON (RF-09).

        Estos valores NO deben cambiar: scripts externos dependen de ellos.
        """
        self.assertEqual(DeviceMode.RECOVERY.value, "Recovery")
        self.assertEqual(DeviceMode.DFU.value, "DFU")
        self.assertEqual(DeviceMode.NORMAL.value, "Normal")
        self.assertEqual(DeviceMode.UNKNOWN.value, "Unknown")


if __name__ == "__main__":
    unittest.main()
