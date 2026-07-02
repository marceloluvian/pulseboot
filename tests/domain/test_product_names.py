# -*- coding: utf-8 -*-
"""Pruebas unitarias para commercial_name (domain/product_names.py).

Verifica que la funcion pura devuelve el nombre comercial correcto para
ProductTypes conocidos, None para los desconocidos y None para la entrada None.
Tambien verifica la invariante de que la tabla PRODUCT_NAMES es consistente
con el catalogo (no hay entradas duplicadas con nombres distintos para el
mismo ProductType).
Sin hardware, sin sockets, sin dependencias externas.
"""
import unittest

from pulseboot.domain.product_names import PRODUCT_NAMES, commercial_name


class TestCommercialNameKnown(unittest.TestCase):
    """ProductTypes conocidos devuelven su nombre comercial correcto."""

    def test_iphone_14_pro(self):
        """iPhone15,2 -> 'iPhone 14 Pro'."""
        self.assertEqual(commercial_name("iPhone15,2"), "iPhone 14 Pro")

    def test_iphone_14_pro_max(self):
        """iPhone15,3 -> 'iPhone 14 Pro Max'."""
        self.assertEqual(commercial_name("iPhone15,3"), "iPhone 14 Pro Max")

    def test_iphone_15_pro(self):
        """iPhone16,1 -> 'iPhone 15 Pro'."""
        self.assertEqual(commercial_name("iPhone16,1"), "iPhone 15 Pro")

    def test_iphone_15_pro_max(self):
        """iPhone16,2 -> 'iPhone 15 Pro Max'."""
        self.assertEqual(commercial_name("iPhone16,2"), "iPhone 15 Pro Max")

    def test_iphone_16_pro(self):
        """iPhone17,1 -> 'iPhone 16 Pro'."""
        self.assertEqual(commercial_name("iPhone17,1"), "iPhone 16 Pro")

    def test_iphone_7(self):
        """iPhone9,1 -> 'iPhone 7'."""
        self.assertEqual(commercial_name("iPhone9,1"), "iPhone 7")

    def test_iphone_7_plus(self):
        """iPhone9,2 -> 'iPhone 7 Plus'."""
        self.assertEqual(commercial_name("iPhone9,2"), "iPhone 7 Plus")

    def test_iphone_6s(self):
        """iPhone8,1 -> 'iPhone 6s'."""
        self.assertEqual(commercial_name("iPhone8,1"), "iPhone 6s")

    def test_iphone_se_1st_gen(self):
        """iPhone8,4 -> 'iPhone SE (1st generation)'."""
        self.assertEqual(commercial_name("iPhone8,4"), "iPhone SE (1st generation)")

    def test_iphone_se_2nd_gen(self):
        """iPhone12,8 -> 'iPhone SE (2nd generation)'."""
        self.assertEqual(commercial_name("iPhone12,8"), "iPhone SE (2nd generation)")

    def test_iphone_se_3rd_gen(self):
        """iPhone14,6 -> 'iPhone SE (3rd generation)'."""
        self.assertEqual(commercial_name("iPhone14,6"), "iPhone SE (3rd generation)")

    def test_iphone_original(self):
        """iPhone1,1 -> 'iPhone' (primera generacion)."""
        self.assertEqual(commercial_name("iPhone1,1"), "iPhone")

    def test_iphone_3g(self):
        """iPhone1,2 -> 'iPhone 3G'."""
        self.assertEqual(commercial_name("iPhone1,2"), "iPhone 3G")

    def test_iphone_12(self):
        """iPhone13,2 -> 'iPhone 12'."""
        self.assertEqual(commercial_name("iPhone13,2"), "iPhone 12")

    def test_returns_string_type(self):
        """El valor de retorno para un ProductType conocido es str, no None."""
        result = commercial_name("iPhone15,2")
        self.assertIsInstance(result, str)
        self.assertTrue(len(result) > 0)


class TestCommercialNameUnknown(unittest.TestCase):
    """ProductTypes desconocidos o None devuelven None (sin fallback de nombre)."""

    def test_none_returns_none(self):
        """None como product_type devuelve None (sin excepcion)."""
        self.assertIsNone(commercial_name(None))

    def test_empty_string_returns_none(self):
        """Cadena vacia no es un ProductType valido -> None."""
        self.assertIsNone(commercial_name(""))

    def test_unknown_product_type_returns_none(self):
        """ProductType desconocido (iPhone99,9) -> None (degradacion aceptable)."""
        self.assertIsNone(commercial_name("iPhone99,9"))

    def test_unknown_product_type_returns_none(self):
        """Un ProductType desconocido (Watch, hipotetico) -> None.

        Nota: a partir de P6, la tabla incluye varios iPads; se usan modelos
        no incluidos en la tabla para verificar que los desconocidos degradan.
        """
        # Apple Watch: no esta en la tabla.
        self.assertIsNone(commercial_name("Watch5,4"))
        # iPad hipotetico con numero de familia no incluido en la tabla.
        self.assertIsNone(commercial_name("iPad99,99"))

    def test_lowercase_product_type_returns_none(self):
        """El ProductType es case-sensitive; 'iphone15,2' (minuscula) -> None."""
        self.assertIsNone(commercial_name("iphone15,2"))

    def test_product_type_with_spaces_returns_none(self):
        """Un ProductType con espacios extra no esta en la tabla -> None."""
        self.assertIsNone(commercial_name(" iPhone15,2"))


class TestCommercialNameTableCoverage(unittest.TestCase):
    """Invariantes sobre la tabla PRODUCT_NAMES."""

    def test_table_is_not_empty(self):
        """La tabla PRODUCT_NAMES tiene al menos un entrada."""
        self.assertGreater(len(PRODUCT_NAMES), 0)

    def test_all_table_entries_return_non_empty_string(self):
        """Todos los ProductTypes de la tabla devuelven una cadena no vacia."""
        for product_type, expected_name in PRODUCT_NAMES.items():
            with self.subTest(product_type=product_type):
                result = commercial_name(product_type)
                self.assertEqual(result, expected_name)
                self.assertIsInstance(result, str)
                self.assertTrue(len(result) > 0)

    def test_all_names_start_with_iphone_or_ipad(self):
        """Todos los nombres comerciales en la tabla comienzan con 'iPhone' o 'iPad'.

        A partir de P6 la tabla incluye entradas de iPad (confianza MEDIA).
        Esto detecta entradas mal formateadas.
        """
        for product_type, name in PRODUCT_NAMES.items():
            with self.subTest(product_type=product_type):
                self.assertTrue(
                    name.startswith("iPhone") or name.startswith("iPad"),
                    msg="Nombre '{}' para '{}' no empieza con 'iPhone' ni 'iPad'".format(
                        name, product_type),
                )

    def test_all_product_type_keys_follow_format(self):
        """Todos los ProductType siguen el formato 'iPhoneN,M' o 'iPadN,M'."""
        import re
        pattern = re.compile(r"^(?:iPhone|iPad)\d+,\d+$")
        for product_type in PRODUCT_NAMES:
            with self.subTest(product_type=product_type):
                self.assertRegex(
                    product_type, pattern,
                    msg="ProductType '{}' no sigue el formato iPhone/iPadN,M".format(
                        product_type),
                )

    def test_commercial_name_is_pure_no_side_effects(self):
        """commercial_name es pura: llamarla dos veces con el mismo argumento
        devuelve el mismo resultado."""
        result1 = commercial_name("iPhone15,2")
        result2 = commercial_name("iPhone15,2")
        self.assertEqual(result1, result2)

    def test_none_called_multiple_times_always_none(self):
        """commercial_name(None) siempre devuelve None sin importar cuantas veces
        se llame."""
        for _ in range(3):
            self.assertIsNone(commercial_name(None))


# ---------------------------------------------------------------------------
# Tests para entradas iPad (P6, confianza MEDIA)
# ---------------------------------------------------------------------------

class TestCommercialNameIpad(unittest.TestCase):
    """Entradas iPad de la tabla PRODUCT_NAMES (P6, best-effort/MEDIA)."""

    def test_ipad_pro_11_first_gen(self):
        """iPad8,1 -> 'iPad Pro (11-inch)' (primera gen con Face ID)."""
        self.assertEqual(commercial_name("iPad8,1"), "iPad Pro (11-inch)")

    def test_ipad_pro_11_3rd_gen(self):
        """iPad13,4 -> 'iPad Pro (11-inch) (3rd generation)'."""
        self.assertEqual(
            commercial_name("iPad13,4"), "iPad Pro (11-inch) (3rd generation)"
        )

    def test_ipad_pro_129_3rd_gen(self):
        """iPad8,5 -> 'iPad Pro (12.9-inch) (3rd generation)' (Face ID)."""
        self.assertEqual(
            commercial_name("iPad8,5"), "iPad Pro (12.9-inch) (3rd generation)"
        )

    def test_ipad_air_4th_gen(self):
        """iPad13,1 -> 'iPad Air (4th generation)' (sin boton Home)."""
        self.assertEqual(
            commercial_name("iPad13,1"), "iPad Air (4th generation)"
        )

    def test_ipad_mini_6th_gen(self):
        """iPad14,1 -> 'iPad mini (6th generation)' (sin boton Home)."""
        self.assertEqual(
            commercial_name("iPad14,1"), "iPad mini (6th generation)"
        )

    def test_ipad_9th_gen(self):
        """iPad12,1 -> 'iPad (9th generation)' (tiene boton Home)."""
        self.assertEqual(commercial_name("iPad12,1"), "iPad (9th generation)")

    def test_ipad_10th_gen(self):
        """iPad13,18 -> 'iPad (10th generation)' (sin boton Home)."""
        self.assertEqual(
            commercial_name("iPad13,18"), "iPad (10th generation)"
        )

    def test_ipad_unknown_returns_none(self):
        """Un ProductType de iPad no incluido en la tabla devuelve None (degradacion)."""
        self.assertIsNone(commercial_name("iPad99,99"))

    def test_ipad_returns_ipad_string(self):
        """Los nombres de iPad conocidos comienzan con 'iPad'."""
        ipad_types = ["iPad8,1", "iPad13,1", "iPad14,1", "iPad12,1"]
        for pt in ipad_types:
            with self.subTest(product_type=pt):
                name = commercial_name(pt)
                self.assertIsNotNone(name)
                self.assertTrue(name.startswith("iPad"))


if __name__ == "__main__":
    unittest.main()
