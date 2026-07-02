# -*- coding: utf-8 -*-
"""Pruebas unitarias para pick_device (domain/rules.py).

Verifica la seleccion de dispositivo por UDID y/o want_modes, y todas
las ramas de error: ningun candidato (DeviceNotFoundError) y varios
candidatos sin UDID especificado (AmbiguousDeviceError).
Sin hardware, sin sockets, sin dependencias externas.
"""
import unittest

from pulseboot.domain.entities import PhysicalDevice
from pulseboot.domain.enums import DeviceMode
from pulseboot.domain.errors import AmbiguousDeviceError, DeviceNotFoundError
from pulseboot.domain.rules import pick_device

# ---------------------------------------------------------------------------
# Helper para construir PhysicalDevice de prueba
# ---------------------------------------------------------------------------

UDID_A = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
UDID_B = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
UDID_C = "cccccccccccccccccccccccccccccccccccccccc"


def make_device(
    udid: str = UDID_A,
    mode: DeviceMode = DeviceMode.NORMAL,
    source: str = "usbmux",
) -> PhysicalDevice:
    """Crea un PhysicalDevice minimo para pruebas."""
    return PhysicalDevice(
        udid=udid,
        mode=mode,
        dfu_variant=None,
        product_id=0x12A8,
        location_id=100,
        device_id=1,
        connection_type="USB",
        source=source,
        raw_connections=[],
    )


# ---------------------------------------------------------------------------
# Camino feliz: un solo candidato
# ---------------------------------------------------------------------------

class TestPickDeviceHappyPath(unittest.TestCase):
    """Con exactamente un candidato, pick_device lo devuelve sin error."""

    def test_single_device_no_filter(self):
        """Una lista con un solo dispositivo, sin filtros -> lo devuelve."""
        device = make_device(UDID_A)
        result = pick_device([device])
        self.assertIs(result, device)

    def test_single_device_matching_mode_filter(self):
        """Un dispositivo que coincide con want_modes -> lo devuelve."""
        device = make_device(UDID_A, mode=DeviceMode.RECOVERY)
        result = pick_device([device], want_modes={DeviceMode.RECOVERY})
        self.assertIs(result, device)

    def test_single_device_matching_udid(self):
        """Un dispositivo que coincide con el UDID especificado -> lo devuelve."""
        device = make_device(UDID_A)
        result = pick_device([device], udid=UDID_A)
        self.assertIs(result, device)

    def test_two_devices_filter_by_mode_returns_matching(self):
        """Dos dispositivos, filtro por modo -> devuelve el que coincide."""
        normal = make_device(UDID_A, mode=DeviceMode.NORMAL)
        recovery = make_device(UDID_B, mode=DeviceMode.RECOVERY)
        result = pick_device([normal, recovery], want_modes={DeviceMode.RECOVERY})
        self.assertIs(result, recovery)

    def test_two_devices_filter_by_udid_returns_matching(self):
        """Dos dispositivos, filtro por UDID -> devuelve el que tiene ese UDID."""
        device_a = make_device(UDID_A)
        device_b = make_device(UDID_B)
        result = pick_device([device_a, device_b], udid=UDID_A)
        self.assertIs(result, device_a)

    def test_udid_filter_is_case_insensitive(self):
        """El filtro por UDID no distingue mayusculas/minusculas."""
        udid_lower = "aabb1234ff"
        udid_upper = "AABB1234FF"
        device = make_device(udid=udid_lower)
        result = pick_device([device], udid=udid_upper)
        self.assertIs(result, device)

    def test_want_modes_multiple_modes_returns_matching(self):
        """want_modes puede incluir varios modos; devuelve el que pertenece a alguno."""
        device = make_device(UDID_A, mode=DeviceMode.DFU)
        result = pick_device(
            [device],
            want_modes={DeviceMode.RECOVERY, DeviceMode.DFU},
        )
        self.assertIs(result, device)


# ---------------------------------------------------------------------------
# DeviceNotFoundError
# ---------------------------------------------------------------------------

class TestPickDeviceNotFound(unittest.TestCase):
    """Situaciones en que ningún candidato cumple el criterio -> DeviceNotFoundError."""

    def test_empty_list_raises_not_found(self):
        """Lista vacia -> DeviceNotFoundError."""
        with self.assertRaises(DeviceNotFoundError):
            pick_device([])

    def test_mode_filter_matches_nothing(self):
        """want_modes no coincide con ningun dispositivo -> DeviceNotFoundError."""
        device = make_device(UDID_A, mode=DeviceMode.NORMAL)
        with self.assertRaises(DeviceNotFoundError):
            pick_device([device], want_modes={DeviceMode.RECOVERY})

    def test_udid_filter_no_match_raises_not_found(self):
        """UDID especificado pero ningun dispositivo lo tiene -> DeviceNotFoundError."""
        device = make_device(UDID_A)
        with self.assertRaises(DeviceNotFoundError):
            pick_device([device], udid=UDID_B)

    def test_mode_and_udid_filter_mode_ok_udid_wrong(self):
        """Modo correcto pero UDID incorrecto -> DeviceNotFoundError."""
        device = make_device(UDID_A, mode=DeviceMode.RECOVERY)
        with self.assertRaises(DeviceNotFoundError):
            pick_device(
                [device],
                udid=UDID_B,
                want_modes={DeviceMode.RECOVERY},
            )

    def test_device_not_found_is_domain_error(self):
        """DeviceNotFoundError hereda de DomainError (jerarquia correcta)."""
        from pulseboot.domain.errors import DomainError
        with self.assertRaises(DomainError):
            pick_device([])

    def test_not_found_error_has_message(self):
        """DeviceNotFoundError lleva un mensaje de texto no vacio."""
        try:
            pick_device([])
        except DeviceNotFoundError as exc:
            self.assertTrue(str(exc))
        else:
            self.fail("Se esperaba DeviceNotFoundError")


# ---------------------------------------------------------------------------
# AmbiguousDeviceError
# ---------------------------------------------------------------------------

class TestPickDeviceAmbiguous(unittest.TestCase):
    """Varios candidatos sin UDID especificado -> AmbiguousDeviceError."""

    def test_two_devices_no_udid_raises_ambiguous(self):
        """Dos dispositivos, sin especificar UDID -> AmbiguousDeviceError."""
        device_a = make_device(UDID_A)
        device_b = make_device(UDID_B)
        with self.assertRaises(AmbiguousDeviceError):
            pick_device([device_a, device_b])

    def test_two_devices_matching_mode_no_udid_raises_ambiguous(self):
        """Dos dispositivos con el mismo modo filtrado, sin UDID -> AmbiguousDeviceError."""
        device_a = make_device(UDID_A, mode=DeviceMode.RECOVERY)
        device_b = make_device(UDID_B, mode=DeviceMode.RECOVERY)
        with self.assertRaises(AmbiguousDeviceError):
            pick_device([device_a, device_b], want_modes={DeviceMode.RECOVERY})

    def test_three_devices_one_mode_match_two_candidates_raises_ambiguous(self):
        """Tres dispositivos; dos coinciden con el modo -> AmbiguousDeviceError."""
        normal = make_device(UDID_A, mode=DeviceMode.NORMAL)
        rec1 = make_device(UDID_B, mode=DeviceMode.RECOVERY)
        rec2 = make_device(UDID_C, mode=DeviceMode.RECOVERY)
        with self.assertRaises(AmbiguousDeviceError):
            pick_device([normal, rec1, rec2], want_modes={DeviceMode.RECOVERY})

    def test_ambiguous_error_is_domain_error(self):
        """AmbiguousDeviceError hereda de DomainError (jerarquia correcta)."""
        from pulseboot.domain.errors import DomainError
        device_a = make_device(UDID_A)
        device_b = make_device(UDID_B)
        with self.assertRaises(DomainError):
            pick_device([device_a, device_b])

    def test_ambiguous_error_has_message(self):
        """AmbiguousDeviceError lleva un mensaje de texto no vacio."""
        device_a = make_device(UDID_A)
        device_b = make_device(UDID_B)
        try:
            pick_device([device_a, device_b])
        except AmbiguousDeviceError as exc:
            self.assertTrue(str(exc))
        else:
            self.fail("Se esperaba AmbiguousDeviceError")


# ---------------------------------------------------------------------------
# Interaccion want_modes + udid
# ---------------------------------------------------------------------------

class TestPickDeviceCombinedFilters(unittest.TestCase):
    """want_modes y udid se aplican juntos (primero modo, luego UDID)."""

    def test_mode_filter_then_udid_returns_correct(self):
        """Dos Recovery distintos; filtro por modo + UDID especifico -> el correcto."""
        rec_a = make_device(UDID_A, mode=DeviceMode.RECOVERY)
        rec_b = make_device(UDID_B, mode=DeviceMode.RECOVERY)
        result = pick_device(
            [rec_a, rec_b],
            udid=UDID_B,
            want_modes={DeviceMode.RECOVERY},
        )
        self.assertIs(result, rec_b)

    def test_mode_filter_excludes_then_udid_not_found(self):
        """want_modes excluye un dispositivo que tiene el UDID buscado -> DeviceNotFoundError."""
        device = make_device(UDID_A, mode=DeviceMode.NORMAL)
        with self.assertRaises(DeviceNotFoundError):
            pick_device([device], udid=UDID_A, want_modes={DeviceMode.RECOVERY})


if __name__ == "__main__":
    unittest.main()
