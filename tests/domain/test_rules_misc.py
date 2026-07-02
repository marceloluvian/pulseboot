# -*- coding: utf-8 -*-
"""Pruebas unitarias para select_usb_connection y group_for_dfu_guide
(domain/rules.py).

Verifica la seleccion de la conexion USB canonica en un grupo del mismo UDID
y la clasificacion del modelo de iPhone en el grupo correcto para la guia
de botones DFU.
Sin hardware, sin sockets, sin dependencias externas.
"""
import unittest

from pulseboot.domain.entities import UsbConnection
from pulseboot.domain.enums import DfuModelGroup
from pulseboot.domain.rules import group_for_dfu_guide, select_usb_connection

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_usb_conn(device_id: int = 1, udid: str = "testudid",
                  location_id: int = 100) -> UsbConnection:
    """Crea una UsbConnection de tipo USB."""
    return UsbConnection(
        device_id=device_id,
        udid=udid,
        product_id=0x12A8,
        location_id=location_id,
        connection_type="USB",
    )


def make_network_conn(device_id: int = 2, udid: str = "testudid") -> UsbConnection:
    """Crea una UsbConnection de tipo Network."""
    return UsbConnection(
        device_id=device_id,
        udid=udid,
        product_id=None,
        location_id=None,
        connection_type="Network",
    )


# ---------------------------------------------------------------------------
# Tests para select_usb_connection
# ---------------------------------------------------------------------------

class TestSelectUsbConnection(unittest.TestCase):
    """select_usb_connection devuelve la conexion USB del grupo o None si no existe."""

    def test_returns_usb_connection_from_group(self):
        """Un grupo con una sola conexion USB -> la devuelve."""
        usb = make_usb_conn()
        result = select_usb_connection([usb])
        self.assertIs(result, usb)

    def test_returns_usb_when_network_also_present(self):
        """USB + Network en el grupo -> devuelve la USB."""
        usb = make_usb_conn(device_id=1)
        net = make_network_conn(device_id=2)
        result = select_usb_connection([usb, net])
        self.assertIs(result, usb)

    def test_returns_usb_even_if_network_listed_first(self):
        """Network primero, USB segundo -> devuelve la USB."""
        net = make_network_conn(device_id=2)
        usb = make_usb_conn(device_id=1)
        result = select_usb_connection([net, usb])
        self.assertIs(result, usb)

    def test_returns_none_when_only_network(self):
        """Solo hay conexion Network en el grupo -> devuelve None."""
        net = make_network_conn()
        result = select_usb_connection([net])
        self.assertIsNone(result)

    def test_returns_none_for_empty_list(self):
        """Lista vacia -> devuelve None (sin excepcion)."""
        result = select_usb_connection([])
        self.assertIsNone(result)

    def test_returns_first_usb_when_multiple_usb(self):
        """Varios USB en el grupo -> devuelve el primero."""
        usb1 = make_usb_conn(device_id=1, location_id=100)
        usb2 = make_usb_conn(device_id=2, location_id=200)
        result = select_usb_connection([usb1, usb2])
        self.assertIs(result, usb1)

    def test_multiple_network_returns_none(self):
        """Varios Network, ninguna USB -> devuelve None."""
        net1 = make_network_conn(device_id=1)
        net2 = make_network_conn(device_id=2)
        result = select_usb_connection([net1, net2])
        self.assertIsNone(result)


# ---------------------------------------------------------------------------
# Tests para group_for_dfu_guide
# ---------------------------------------------------------------------------

class TestGroupForDfuGuideIphone8AndLater(unittest.TestCase):
    """Modelos iPhone 8 y posteriores (Face ID, SE 2a/3a gen) -> IPHONE_8_AND_LATER."""

    def test_iphone_8(self):
        """iPhone 8 -> IPHONE_8_AND_LATER."""
        self.assertEqual(group_for_dfu_guide("iPhone 8"), DfuModelGroup.IPHONE_8_AND_LATER)

    def test_iphone_8_plus(self):
        """iPhone 8 Plus -> IPHONE_8_AND_LATER."""
        self.assertEqual(group_for_dfu_guide("iPhone 8 Plus"), DfuModelGroup.IPHONE_8_AND_LATER)

    def test_iphone_x(self):
        """iPhone X -> IPHONE_8_AND_LATER."""
        self.assertEqual(group_for_dfu_guide("iPhone X"), DfuModelGroup.IPHONE_8_AND_LATER)

    def test_iphone_11(self):
        """iPhone 11 -> IPHONE_8_AND_LATER."""
        self.assertEqual(group_for_dfu_guide("iPhone 11"), DfuModelGroup.IPHONE_8_AND_LATER)

    def test_iphone_14_pro(self):
        """iPhone 14 Pro -> IPHONE_8_AND_LATER."""
        self.assertEqual(group_for_dfu_guide("iPhone 14 Pro"), DfuModelGroup.IPHONE_8_AND_LATER)

    def test_iphone_15_pro(self):
        """iPhone 15 Pro -> IPHONE_8_AND_LATER."""
        self.assertEqual(group_for_dfu_guide("iPhone 15 Pro"), DfuModelGroup.IPHONE_8_AND_LATER)

    def test_iphone_16(self):
        """iPhone 16 -> IPHONE_8_AND_LATER."""
        self.assertEqual(group_for_dfu_guide("iPhone 16"), DfuModelGroup.IPHONE_8_AND_LATER)

    def test_iphone_se_2nd_generation(self):
        """iPhone SE (2nd generation) -> IPHONE_8_AND_LATER."""
        self.assertEqual(
            group_for_dfu_guide("iPhone SE (2nd generation)"),
            DfuModelGroup.IPHONE_8_AND_LATER,
        )

    def test_iphone_se_3rd_generation(self):
        """iPhone SE (3rd generation) -> IPHONE_8_AND_LATER."""
        self.assertEqual(
            group_for_dfu_guide("iPhone SE (3rd generation)"),
            DfuModelGroup.IPHONE_8_AND_LATER,
        )

    def test_iphone_17_not_confused_with_7(self):
        """iPhone 17 Pro no debe confundirse con iPhone 7 -> IPHONE_8_AND_LATER."""
        self.assertEqual(
            group_for_dfu_guide("iPhone 17 Pro"),
            DfuModelGroup.IPHONE_8_AND_LATER,
        )


class TestGroupForDfuGuideIphone7(unittest.TestCase):
    """iPhone 7 y 7 Plus -> IPHONE_7."""

    def test_iphone_7(self):
        """iPhone 7 -> IPHONE_7."""
        self.assertEqual(group_for_dfu_guide("iPhone 7"), DfuModelGroup.IPHONE_7)

    def test_iphone_7_plus(self):
        """iPhone 7 Plus -> IPHONE_7."""
        self.assertEqual(group_for_dfu_guide("iPhone 7 Plus"), DfuModelGroup.IPHONE_7)


class TestGroupForDfuGuideIphone6sAndEarlier(unittest.TestCase):
    """iPhone 6s, 6, 5x, SE 1a gen y anteriores -> IPHONE_6S_AND_EARLIER."""

    def test_iphone_6s(self):
        """iPhone 6s -> IPHONE_6S_AND_EARLIER."""
        self.assertEqual(group_for_dfu_guide("iPhone 6s"), DfuModelGroup.IPHONE_6S_AND_EARLIER)

    def test_iphone_6s_plus(self):
        """iPhone 6s Plus -> IPHONE_6S_AND_EARLIER."""
        self.assertEqual(
            group_for_dfu_guide("iPhone 6s Plus"),
            DfuModelGroup.IPHONE_6S_AND_EARLIER,
        )

    def test_iphone_6(self):
        """iPhone 6 -> IPHONE_6S_AND_EARLIER."""
        self.assertEqual(group_for_dfu_guide("iPhone 6"), DfuModelGroup.IPHONE_6S_AND_EARLIER)

    def test_iphone_6_plus(self):
        """iPhone 6 Plus -> IPHONE_6S_AND_EARLIER."""
        self.assertEqual(
            group_for_dfu_guide("iPhone 6 Plus"),
            DfuModelGroup.IPHONE_6S_AND_EARLIER,
        )

    def test_iphone_5s(self):
        """iPhone 5s -> IPHONE_6S_AND_EARLIER."""
        self.assertEqual(group_for_dfu_guide("iPhone 5s"), DfuModelGroup.IPHONE_6S_AND_EARLIER)

    def test_iphone_5(self):
        """iPhone 5 -> IPHONE_6S_AND_EARLIER."""
        self.assertEqual(group_for_dfu_guide("iPhone 5"), DfuModelGroup.IPHONE_6S_AND_EARLIER)

    def test_iphone_se_1st_generation(self):
        """iPhone SE (1st generation) -> IPHONE_6S_AND_EARLIER."""
        self.assertEqual(
            group_for_dfu_guide("iPhone SE (1st generation)"),
            DfuModelGroup.IPHONE_6S_AND_EARLIER,
        )

    def test_iphone_se_bare(self):
        """'iPhone SE' sin generacion -> IPHONE_6S_AND_EARLIER (primera generacion)."""
        self.assertEqual(group_for_dfu_guide("iPhone SE"), DfuModelGroup.IPHONE_6S_AND_EARLIER)


class TestGroupForDfuGuideNoneAndUnknown(unittest.TestCase):
    """None o nombre no reconocido -> IPHONE_8_AND_LATER (fallback al grupo mas comun)."""

    def test_none_returns_8_and_later(self):
        """None como nombre -> IPHONE_8_AND_LATER (fallback por defecto)."""
        self.assertEqual(group_for_dfu_guide(None), DfuModelGroup.IPHONE_8_AND_LATER)

    def test_empty_string_returns_8_and_later(self):
        """Cadena vacia -> IPHONE_8_AND_LATER."""
        self.assertEqual(group_for_dfu_guide(""), DfuModelGroup.IPHONE_8_AND_LATER)

    def test_unrecognized_name_returns_8_and_later(self):
        """Nombre de dispositivo no reconocido -> IPHONE_8_AND_LATER."""
        self.assertEqual(
            group_for_dfu_guide("Desconocido"),
            DfuModelGroup.IPHONE_8_AND_LATER,
        )

    def test_ipad_pro_bare_returns_ipad_home_button(self):
        """'iPad Pro' sin especificacion de tamano ni generacion -> IPAD_HOME_BUTTON
        (fallback conservador: se asume boton Home cuando no hay informacion de
        generacion suficiente para determinar Face ID)."""
        self.assertEqual(
            group_for_dfu_guide("iPad Pro"),
            DfuModelGroup.IPAD_HOME_BUTTON,
        )

    def test_whitespace_only_returns_8_and_later(self):
        """Solo espacios en blanco -> IPHONE_8_AND_LATER."""
        self.assertEqual(group_for_dfu_guide("   "), DfuModelGroup.IPHONE_8_AND_LATER)


# ---------------------------------------------------------------------------
# Tests para group_for_dfu_guide — Grupos iPad (P6)
# ---------------------------------------------------------------------------

class TestGroupForDfuGuideIpadFaceId(unittest.TestCase):
    """iPads sin boton de inicio -> IPAD_FACE_ID (P6, confianza MEDIA)."""

    def test_ipad_pro_11_returns_face_id(self):
        """iPad Pro (11-inch) -> IPAD_FACE_ID (todas las generaciones)."""
        self.assertEqual(
            group_for_dfu_guide("iPad Pro (11-inch)"),
            DfuModelGroup.IPAD_FACE_ID,
        )

    def test_ipad_pro_11_2nd_gen_returns_face_id(self):
        """iPad Pro (11-inch) (2nd generation) -> IPAD_FACE_ID."""
        self.assertEqual(
            group_for_dfu_guide("iPad Pro (11-inch) (2nd generation)"),
            DfuModelGroup.IPAD_FACE_ID,
        )

    def test_ipad_pro_11_3rd_gen_returns_face_id(self):
        """iPad Pro (11-inch) (3rd generation) -> IPAD_FACE_ID."""
        self.assertEqual(
            group_for_dfu_guide("iPad Pro (11-inch) (3rd generation)"),
            DfuModelGroup.IPAD_FACE_ID,
        )

    def test_ipad_pro_129_3rd_gen_returns_face_id(self):
        """iPad Pro (12.9-inch) (3rd generation) -> IPAD_FACE_ID (Face ID)."""
        self.assertEqual(
            group_for_dfu_guide("iPad Pro (12.9-inch) (3rd generation)"),
            DfuModelGroup.IPAD_FACE_ID,
        )

    def test_ipad_pro_129_5th_gen_returns_face_id(self):
        """iPad Pro (12.9-inch) (5th generation) -> IPAD_FACE_ID."""
        self.assertEqual(
            group_for_dfu_guide("iPad Pro (12.9-inch) (5th generation)"),
            DfuModelGroup.IPAD_FACE_ID,
        )

    def test_ipad_air_4th_gen_returns_face_id(self):
        """iPad Air (4th generation) -> IPAD_FACE_ID (sin boton Home)."""
        self.assertEqual(
            group_for_dfu_guide("iPad Air (4th generation)"),
            DfuModelGroup.IPAD_FACE_ID,
        )

    def test_ipad_air_5th_gen_returns_face_id(self):
        """iPad Air (5th generation) -> IPAD_FACE_ID."""
        self.assertEqual(
            group_for_dfu_guide("iPad Air (5th generation)"),
            DfuModelGroup.IPAD_FACE_ID,
        )

    def test_ipad_mini_6th_gen_returns_face_id(self):
        """iPad mini (6th generation) -> IPAD_FACE_ID (sin boton Home)."""
        self.assertEqual(
            group_for_dfu_guide("iPad mini (6th generation)"),
            DfuModelGroup.IPAD_FACE_ID,
        )

    def test_ipad_10th_gen_returns_face_id(self):
        """iPad (10th generation) -> IPAD_FACE_ID (sin boton Home desde 10a gen)."""
        self.assertEqual(
            group_for_dfu_guide("iPad (10th generation)"),
            DfuModelGroup.IPAD_FACE_ID,
        )


class TestGroupForDfuGuideIpadHomeButton(unittest.TestCase):
    """iPads con boton de inicio -> IPAD_HOME_BUTTON (P6, confianza MEDIA)."""

    def test_ipad_9th_gen_returns_home_button(self):
        """iPad (9th generation) -> IPAD_HOME_BUTTON (tiene boton Home)."""
        self.assertEqual(
            group_for_dfu_guide("iPad (9th generation)"),
            DfuModelGroup.IPAD_HOME_BUTTON,
        )

    def test_ipad_pro_97_returns_home_button(self):
        """iPad Pro (9.7-inch) -> IPAD_HOME_BUTTON (tiene boton Home)."""
        self.assertEqual(
            group_for_dfu_guide("iPad Pro (9.7-inch)"),
            DfuModelGroup.IPAD_HOME_BUTTON,
        )

    def test_ipad_pro_105_returns_home_button(self):
        """iPad Pro (10.5-inch) -> IPAD_HOME_BUTTON (tiene boton Home)."""
        self.assertEqual(
            group_for_dfu_guide("iPad Pro (10.5-inch)"),
            DfuModelGroup.IPAD_HOME_BUTTON,
        )

    def test_ipad_pro_129_2nd_gen_returns_home_button(self):
        """iPad Pro (12.9-inch) (2nd generation) -> IPAD_HOME_BUTTON (boton Home)."""
        self.assertEqual(
            group_for_dfu_guide("iPad Pro (12.9-inch) (2nd generation)"),
            DfuModelGroup.IPAD_HOME_BUTTON,
        )

    def test_ipad_air_3rd_gen_returns_home_button(self):
        """iPad Air (3rd generation) -> IPAD_HOME_BUTTON (boton Home)."""
        self.assertEqual(
            group_for_dfu_guide("iPad Air (3rd generation)"),
            DfuModelGroup.IPAD_HOME_BUTTON,
        )

    def test_ipad_air_2_returns_home_button(self):
        """iPad Air 2 -> IPAD_HOME_BUTTON (boton Home)."""
        self.assertEqual(
            group_for_dfu_guide("iPad Air 2"),
            DfuModelGroup.IPAD_HOME_BUTTON,
        )

    def test_ipad_mini_5th_gen_returns_home_button(self):
        """iPad mini (5th generation) -> IPAD_HOME_BUTTON (boton Home)."""
        self.assertEqual(
            group_for_dfu_guide("iPad mini (5th generation)"),
            DfuModelGroup.IPAD_HOME_BUTTON,
        )

    def test_ipad_mini_bare_returns_home_button(self):
        """iPad mini (sin gen) -> IPAD_HOME_BUTTON (conservador)."""
        self.assertEqual(
            group_for_dfu_guide("iPad mini"),
            DfuModelGroup.IPAD_HOME_BUTTON,
        )


class TestGroupForDfuGuideIpadNoCollisionWithIphone(unittest.TestCase):
    """Los patrones de iPad no deben confundirse con los de iPhone y viceversa."""

    def test_iphone_no_matches_ipad_pattern(self):
        """Un nombre de iPhone no es clasificado como iPad."""
        iphone_result = group_for_dfu_guide("iPhone 15 Pro")
        self.assertEqual(iphone_result, DfuModelGroup.IPHONE_8_AND_LATER)
        self.assertNotIn(iphone_result, (
            DfuModelGroup.IPAD_FACE_ID,
            DfuModelGroup.IPAD_HOME_BUTTON,
        ))

    def test_ipad_no_matches_iphone_pattern(self):
        """Un nombre de iPad no es clasificado como iPhone."""
        ipad_result = group_for_dfu_guide("iPad Pro (11-inch) (3rd generation)")
        self.assertNotIn(ipad_result, (
            DfuModelGroup.IPHONE_8_AND_LATER,
            DfuModelGroup.IPHONE_7,
            DfuModelGroup.IPHONE_6S_AND_EARLIER,
        ))

    def test_iphone_7_not_confused_with_ipad(self):
        """iPhone 7 no debe ser clasificado como iPad."""
        self.assertEqual(group_for_dfu_guide("iPhone 7"), DfuModelGroup.IPHONE_7)

    def test_five_groups_are_all_different(self):
        """Los cinco DfuModelGroup son todos distintos entre si."""
        groups = {
            group_for_dfu_guide("iPhone 15 Pro"),
            group_for_dfu_guide("iPhone 7"),
            group_for_dfu_guide("iPhone 6s"),
            group_for_dfu_guide("iPad Pro (11-inch)"),
            group_for_dfu_guide("iPad (9th generation)"),
        }
        self.assertEqual(len(groups), 5)


if __name__ == "__main__":
    unittest.main()
