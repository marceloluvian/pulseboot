# -*- coding: utf-8 -*-
"""Pruebas unitarias para classify_dfu_variant (domain/rules.py).

Verifica que la funcion devuelve la variante DFU correcta para los tres
product IDs reconocidos, y None para cualquier otro valor (incluyendo
0x1228 INCIERTO, productos de Recovery, productos Normal y None).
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
from pulseboot.domain.enums import DfuVariant
from pulseboot.domain.rules import classify_dfu_variant


class TestClassifyDfuVariantKnown(unittest.TestCase):
    """Los tres product IDs con variante reconocida (fuente: libirecovery.h)."""

    def test_0x1227_is_dfu(self):
        """0x1227 (IRECV_K_DFU_MODE) -> DfuVariant.DFU (DFU estandar)."""
        self.assertEqual(classify_dfu_variant(PRODUCT_DFU), DfuVariant.DFU)

    def test_0x1222_is_wtf(self):
        """0x1222 (IRECV_K_WTF_MODE) -> DfuVariant.WTF (DFU previo / restore)."""
        self.assertEqual(classify_dfu_variant(PRODUCT_WTF), DfuVariant.WTF)

    def test_0xF014_is_port_dfu(self):
        """0xF014 (IRECV_K_PORT_DFU_MODE) -> DfuVariant.PORT_DFU (USB-C / hubs Apple)."""
        self.assertEqual(classify_dfu_variant(PRODUCT_PORT_DFU), DfuVariant.PORT_DFU)


class TestClassifyDfuVariantNone(unittest.TestCase):
    """Todos los casos que deben devolver None (sin variante reconocida)."""

    def test_0x1228_incerto_returns_none(self):
        """0x1228 es DFU_PRODUCTS pero sin fuente primaria (B3 INCIERTO) -> None.

        El campo aditivo dfu_variant queda null en el JSON para este producto.
        """
        self.assertIsNone(classify_dfu_variant(0x1228))

    def test_none_input_returns_none(self):
        """None como product_id devuelve None (sin excepcion)."""
        self.assertIsNone(classify_dfu_variant(None))

    def test_recovery_products_return_none(self):
        """Los product IDs de modo Recovery no tienen variante DFU -> None."""
        for pid in RECOVERY_PRODUCTS:
            with self.subTest(product_id=hex(pid)):
                self.assertIsNone(classify_dfu_variant(pid))

    def test_normal_products_return_none(self):
        """Los product IDs de modo Normal no tienen variante DFU -> None."""
        for pid in NORMAL_PRODUCTS:
            with self.subTest(product_id=hex(pid)):
                self.assertIsNone(classify_dfu_variant(pid))

    def test_unrecognized_id_returns_none(self):
        """Un idProduct desconocido (0xBEEF) no tiene variante DFU -> None."""
        self.assertIsNone(classify_dfu_variant(0xBEEF))

    def test_zero_returns_none(self):
        """0 no es un product ID valido -> None."""
        self.assertIsNone(classify_dfu_variant(0))


class TestClassifyDfuVariantReturnType(unittest.TestCase):
    """classify_dfu_variant solo devuelve DfuVariant o None, nunca otro tipo."""

    def test_return_is_dfu_variant_or_none(self):
        """El retorno es un miembro de DfuVariant o None, nunca otro tipo."""
        test_cases = [
            PRODUCT_DFU, PRODUCT_WTF, PRODUCT_PORT_DFU,
            0x1228, 0x1281, 0x12A8, None, 0xBEEF,
        ]
        for pid in test_cases:
            with self.subTest(product_id=pid):
                result = classify_dfu_variant(pid)
                self.assertTrue(
                    result is None or isinstance(result, DfuVariant),
                    msg="Valor inesperado: {} para product_id={}".format(
                        result, pid),
                )

    def test_dfu_variant_values_are_stable_strings(self):
        """Los valores del enum DfuVariant coinciden con el contrato JSON (RF-09).

        Estos valores NO deben cambiar: el JSON los expone en el campo aditivo
        'dfu_variant'.
        """
        self.assertEqual(DfuVariant.DFU.value, "DFU")
        self.assertEqual(DfuVariant.WTF.value, "WTF")
        self.assertEqual(DfuVariant.PORT_DFU.value, "PortDFU")


class TestClassifyDfuVariantConsistency(unittest.TestCase):
    """Consistencia entre classify_mode y classify_dfu_variant.

    La variante solo es significativa cuando classify_mode devuelve DFU.
    Para productos que NO son DFU, la variante siempre debe ser None.
    """

    def test_non_dfu_product_ids_always_return_none(self):
        """Cualquier idProduct que no sea DFU devuelve None como variante."""
        from pulseboot.domain.enums import DeviceMode
        from pulseboot.domain.rules import classify_mode

        non_dfu_ids = list(RECOVERY_PRODUCTS) + list(NORMAL_PRODUCTS) + [None]
        for pid in non_dfu_ids:
            with self.subTest(product_id=pid):
                mode = classify_mode(pid)
                self.assertNotEqual(mode, DeviceMode.DFU)
                self.assertIsNone(classify_dfu_variant(pid))


if __name__ == "__main__":
    unittest.main()
