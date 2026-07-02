# -*- coding: utf-8 -*-
"""Pruebas de GuideDfuUseCase (application/use_cases/guide_dfu.py).

Verifica que el caso de uso selecciona el grupo de modelo correcto para
cada familia de iPhone (Face ID / iPhone 7 / 6s y anteriores) y que
un modelo desconocido o None cae al grupo por defecto.

Sin hardware, sin sockets, sin dependencias externas.
"""
import unittest

from pulseboot.domain.enums import DfuModelGroup

from pulseboot.application.use_cases.guide_dfu import GuideDfuUseCase


class TestGuideDfuModelGroupSelection(unittest.TestCase):
    """GuideDfuUseCase selecciona el DfuModelGroup correcto segun el nombre del producto."""

    def setUp(self) -> None:
        self.uc = GuideDfuUseCase()

    # --- Grupo IPHONE_8_AND_LATER (Face ID y SE 2a/3a gen) ---

    def test_product_name_none_devuelve_grupo_por_defecto(self):
        """product_name=None -> IPHONE_8_AND_LATER (grupo mas comun en equipos actuales)."""
        result = self.uc.execute(product_name=None)
        self.assertEqual(result, DfuModelGroup.IPHONE_8_AND_LATER)

    def test_iphone_moderno_face_id(self):
        """iPhone 15 Pro (Face ID) -> IPHONE_8_AND_LATER."""
        result = self.uc.execute(product_name="iPhone 15 Pro")
        self.assertEqual(result, DfuModelGroup.IPHONE_8_AND_LATER)

    def test_iphone_8(self):
        """iPhone 8 (primer Face ID lateral) -> IPHONE_8_AND_LATER."""
        result = self.uc.execute(product_name="iPhone 8")
        self.assertEqual(result, DfuModelGroup.IPHONE_8_AND_LATER)

    def test_iphone_x(self):
        """iPhone X -> IPHONE_8_AND_LATER."""
        result = self.uc.execute(product_name="iPhone X")
        self.assertEqual(result, DfuModelGroup.IPHONE_8_AND_LATER)

    def test_nombre_desconocido_devuelve_grupo_por_defecto(self):
        """Nombre de modelo desconocido -> IPHONE_8_AND_LATER como fallback seguro."""
        result = self.uc.execute(product_name="Dispositivo desconocido")
        self.assertEqual(result, DfuModelGroup.IPHONE_8_AND_LATER)

    # --- Grupo IPHONE_7 ---

    def test_iphone_7(self):
        """iPhone 7 -> IPHONE_7."""
        result = self.uc.execute(product_name="iPhone 7")
        self.assertEqual(result, DfuModelGroup.IPHONE_7)

    def test_iphone_7_plus(self):
        """iPhone 7 Plus -> IPHONE_7."""
        result = self.uc.execute(product_name="iPhone 7 Plus")
        self.assertEqual(result, DfuModelGroup.IPHONE_7)

    # --- Grupo IPHONE_6S_AND_EARLIER ---

    def test_iphone_6s(self):
        """iPhone 6s -> IPHONE_6S_AND_EARLIER."""
        result = self.uc.execute(product_name="iPhone 6s")
        self.assertEqual(result, DfuModelGroup.IPHONE_6S_AND_EARLIER)

    def test_iphone_6s_plus(self):
        """iPhone 6s Plus -> IPHONE_6S_AND_EARLIER."""
        result = self.uc.execute(product_name="iPhone 6s Plus")
        self.assertEqual(result, DfuModelGroup.IPHONE_6S_AND_EARLIER)

    def test_iphone_6(self):
        """iPhone 6 -> IPHONE_6S_AND_EARLIER."""
        result = self.uc.execute(product_name="iPhone 6")
        self.assertEqual(result, DfuModelGroup.IPHONE_6S_AND_EARLIER)

    def test_iphone_5s(self):
        """iPhone 5s -> IPHONE_6S_AND_EARLIER."""
        result = self.uc.execute(product_name="iPhone 5s")
        self.assertEqual(result, DfuModelGroup.IPHONE_6S_AND_EARLIER)

    # --- Grupos son mutuamente distintos ---

    def test_los_tres_grupos_son_distintos(self):
        """Cada grupo de modelo devuelve un DfuModelGroup diferente a los otros dos."""
        r_8_later = self.uc.execute(product_name="iPhone 15 Pro")
        r_7 = self.uc.execute(product_name="iPhone 7")
        r_6s = self.uc.execute(product_name="iPhone 6s")

        self.assertNotEqual(r_8_later, r_7)
        self.assertNotEqual(r_8_later, r_6s)
        self.assertNotEqual(r_7, r_6s)

    def test_iphone_17_no_se_confunde_con_iphone_7(self):
        """iPhone 17 (prefijo '17') no debe clasificarse como IPHONE_7."""
        result = self.uc.execute(product_name="iPhone 17 Pro")
        # iPhone 17 es un modelo moderno con Face ID -> IPHONE_8_AND_LATER.
        self.assertEqual(result, DfuModelGroup.IPHONE_8_AND_LATER)
        self.assertNotEqual(result, DfuModelGroup.IPHONE_7)


class TestGuideDfuGruposIpad(unittest.TestCase):
    """GuideDfuUseCase clasifica correctamente los modelos iPad (P6, confianza MEDIA)."""

    def setUp(self) -> None:
        self.uc = GuideDfuUseCase()

    # --- Grupo IPAD_FACE_ID (sin boton Home) ---

    def test_ipad_pro_11_devuelve_face_id(self):
        """iPad Pro (11-inch) -> IPAD_FACE_ID (sin boton Home)."""
        result = self.uc.execute(product_name="iPad Pro (11-inch)")
        self.assertEqual(result, DfuModelGroup.IPAD_FACE_ID)

    def test_ipad_pro_11_3a_gen_devuelve_face_id(self):
        """iPad Pro (11-inch) (3rd generation) -> IPAD_FACE_ID."""
        result = self.uc.execute(product_name="iPad Pro (11-inch) (3rd generation)")
        self.assertEqual(result, DfuModelGroup.IPAD_FACE_ID)

    def test_ipad_pro_129_3a_gen_devuelve_face_id(self):
        """iPad Pro (12.9-inch) (3rd generation) -> IPAD_FACE_ID (primer 12.9 sin boton)."""
        result = self.uc.execute(product_name="iPad Pro (12.9-inch) (3rd generation)")
        self.assertEqual(result, DfuModelGroup.IPAD_FACE_ID)

    def test_ipad_air_4a_gen_devuelve_face_id(self):
        """iPad Air (4th generation) -> IPAD_FACE_ID."""
        result = self.uc.execute(product_name="iPad Air (4th generation)")
        self.assertEqual(result, DfuModelGroup.IPAD_FACE_ID)

    def test_ipad_mini_6a_gen_devuelve_face_id(self):
        """iPad mini (6th generation) -> IPAD_FACE_ID."""
        result = self.uc.execute(product_name="iPad mini (6th generation)")
        self.assertEqual(result, DfuModelGroup.IPAD_FACE_ID)

    def test_ipad_10a_gen_devuelve_face_id(self):
        """iPad (10th generation) -> IPAD_FACE_ID (sin boton Home aunque no es Face ID)."""
        result = self.uc.execute(product_name="iPad (10th generation)")
        self.assertEqual(result, DfuModelGroup.IPAD_FACE_ID)

    # --- Grupo IPAD_HOME_BUTTON (con boton Home) ---

    def test_ipad_9a_gen_devuelve_home_button(self):
        """iPad (9th generation) -> IPAD_HOME_BUTTON (tiene boton Home)."""
        result = self.uc.execute(product_name="iPad (9th generation)")
        self.assertEqual(result, DfuModelGroup.IPAD_HOME_BUTTON)

    def test_ipad_pro_97_devuelve_home_button(self):
        """iPad Pro (9.7-inch) -> IPAD_HOME_BUTTON (tiene boton Home)."""
        result = self.uc.execute(product_name="iPad Pro (9.7-inch)")
        self.assertEqual(result, DfuModelGroup.IPAD_HOME_BUTTON)

    def test_ipad_air_2_devuelve_home_button(self):
        """iPad Air 2 -> IPAD_HOME_BUTTON (tiene boton Home)."""
        result = self.uc.execute(product_name="iPad Air 2")
        self.assertEqual(result, DfuModelGroup.IPAD_HOME_BUTTON)

    def test_ipad_mini_5a_gen_devuelve_home_button(self):
        """iPad mini (5th generation) -> IPAD_HOME_BUTTON (tiene boton Home)."""
        result = self.uc.execute(product_name="iPad mini (5th generation)")
        self.assertEqual(result, DfuModelGroup.IPAD_HOME_BUTTON)

    def test_ipad_pro_129_1a_gen_devuelve_home_button(self):
        """iPad Pro (12.9-inch) (1st generation) -> IPAD_HOME_BUTTON (tiene boton Home)."""
        result = self.uc.execute(product_name="iPad Pro (12.9-inch) (1st generation)")
        self.assertEqual(result, DfuModelGroup.IPAD_HOME_BUTTON)

    # --- Los grupos iPad son distintos entre si y distintos a los iPhone ---

    def test_grupos_ipad_son_distintos(self):
        """IPAD_FACE_ID y IPAD_HOME_BUTTON son grupos distintos."""
        r_face_id = self.uc.execute(product_name="iPad Pro (11-inch)")
        r_home = self.uc.execute(product_name="iPad (9th generation)")
        self.assertNotEqual(r_face_id, r_home)

    def test_grupos_ipad_distintos_de_iphone(self):
        """Los grupos iPad no se confunden con los grupos iPhone."""
        ipad_face_id = self.uc.execute(product_name="iPad Pro (11-inch)")
        ipad_home = self.uc.execute(product_name="iPad (9th generation)")
        self.assertNotEqual(ipad_face_id, DfuModelGroup.IPHONE_8_AND_LATER)
        self.assertNotEqual(ipad_face_id, DfuModelGroup.IPHONE_7)
        self.assertNotEqual(ipad_home, DfuModelGroup.IPHONE_6S_AND_EARLIER)
        self.assertNotEqual(ipad_home, DfuModelGroup.IPHONE_7)


if __name__ == "__main__":
    unittest.main()
