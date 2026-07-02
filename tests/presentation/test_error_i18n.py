# -*- coding: utf-8 -*-
"""Pruebas del mecanismo i18n de mensajes de error (P4).

Verifica que:
1. str(exc) de errores con message_key sigue devolviendo el texto en es-MX
   original (sin cambios, byte a byte).
2. render_error(exc) usa la clave del catálogo y traduce al idioma activo.
3. render_error(exc) cae al str(exc) cuando la excepción NO tiene message_key.
4. render_error(exc) interpola params correctamente.
5. La paridad de claves del catálogo cubre las nuevas claves de error.

Sin hardware, sin sockets, sin curses, sin dependencias externas.
Corre con:
    /usr/bin/python3 -m unittest tests.presentation.test_error_i18n
"""
import unittest

from pulseboot.domain.errors import (
    DeviceNotFoundError,
    AmbiguousDeviceError,
    PulsebootBaseError,
)
from pulseboot.application.errors import (
    DeviceNotPairedError,
    DeviceNotTrustedError,
    TlsHandshakeError,
    EnterRecoveryError,
    IoctlUnavailableError,
    RecoveryCommandError,
    UsbTransferError,
)
from pulseboot.presentation.i18n.catalog import t, set_lang, get_lang, render_error
from pulseboot.presentation.i18n.es_mx import MESSAGES as ES
from pulseboot.presentation.i18n.en import MESSAGES as EN


# ---------------------------------------------------------------------------
# 1. str(exc) no cambia — el texto es-MX original sigue intacto
# ---------------------------------------------------------------------------

class TestStrExcUnchanged(unittest.TestCase):
    """str(exc) debe devolver el texto en es-MX exacto, independiente de message_key."""

    def test_device_not_found_str_unchanged(self) -> None:
        """DeviceNotFoundError con message_key: str() devuelve el texto es-MX original."""
        exc = DeviceNotFoundError(
            "no hay dispositivos que cumplan el criterio.",
            message_key="error.device_not_found",
        )
        self.assertEqual(str(exc), "no hay dispositivos que cumplan el criterio.")

    def test_ambiguous_device_str_unchanged(self) -> None:
        """AmbiguousDeviceError: str() devuelve el texto es-MX original."""
        exc = AmbiguousDeviceError(
            "hay varios dispositivos; especifica el UDID para elegir uno.",
            message_key="error.ambiguous_device",
        )
        self.assertEqual(
            str(exc),
            "hay varios dispositivos; especifica el UDID para elegir uno.",
        )

    def test_device_not_paired_str_unchanged(self) -> None:
        """DeviceNotPairedError: str() devuelve el texto es-MX original."""
        exc = DeviceNotPairedError(
            "El dispositivo no esta emparejado con esta Mac. "
            "Conecta el dispositivo, desbloquea y acepta 'Confiar' cuando "
            "aparezca el dialogo en la pantalla del telefono, luego reintenta.",
            message_key="error.device_not_paired",
        )
        self.assertIn("no esta emparejado", str(exc))

    def test_enter_recovery_error_str_unchanged(self) -> None:
        """EnterRecoveryError: str() devuelve el texto es-MX original."""
        exc = EnterRecoveryError(
            "El dispositivo no tiene un ID de usbmux asignado; "
            "no se puede abrir el canal con lockdownd.",
            message_key="error.no_device_id",
        )
        self.assertIn("ID de usbmux", str(exc))

    def test_without_message_key_str_unchanged(self) -> None:
        """Excepción sin message_key: str() devuelve el texto pasado."""
        exc = DeviceNotFoundError("texto de prueba sin clave")
        self.assertEqual(str(exc), "texto de prueba sin clave")
        self.assertIsNone(exc.message_key)

    def test_params_dict_is_empty_by_default(self) -> None:
        """Una excepción sin params debe tener params == {}."""
        exc = AmbiguousDeviceError("texto", message_key="error.ambiguous_device")
        self.assertEqual(exc.params, {})

    def test_params_dict_stored_correctly(self) -> None:
        """Una excepción con params debe almacenarlos correctamente."""
        exc = DeviceNotFoundError(
            "no se encontró un dispositivo con UDID foo.",
            message_key="error.device_not_found_by_udid",
            params={"udid": "foo"},
        )
        self.assertEqual(exc.params, {"udid": "foo"})


# ---------------------------------------------------------------------------
# 2. render_error — traduce con el catálogo cuando hay message_key
# ---------------------------------------------------------------------------

class TestRenderErrorWithKey(unittest.TestCase):
    """render_error() usa el catálogo activo cuando la excepción tiene message_key."""

    def setUp(self) -> None:
        set_lang("es")

    def tearDown(self) -> None:
        set_lang("es")

    def test_render_error_es_default(self) -> None:
        """render_error en es-MX devuelve el texto del catálogo es, no str(exc)."""
        exc = AmbiguousDeviceError(
            "hay varios dispositivos; especifica el UDID para elegir uno.",
            message_key="error.ambiguous_device",
        )
        result = render_error(exc)
        # El catálogo es-MX debe tener exactamente este texto.
        expected = ES["error.ambiguous_device"]
        self.assertEqual(result, expected)

    def test_render_error_en_ambiguous_device(self) -> None:
        """render_error en en devuelve la traducción inglesa de AmbiguousDeviceError."""
        set_lang("en")
        exc = AmbiguousDeviceError(
            "hay varios dispositivos; especifica el UDID para elegir uno.",
            message_key="error.ambiguous_device",
        )
        result = render_error(exc)
        expected_en = EN["error.ambiguous_device"]
        self.assertEqual(result, expected_en)
        # Verificar que sí es inglés (no es-MX).
        self.assertNotIn("hay varios", result)

    def test_render_error_en_device_not_found(self) -> None:
        """render_error en en devuelve la traducción inglesa de DeviceNotFoundError."""
        set_lang("en")
        exc = DeviceNotFoundError(
            "no hay dispositivos que cumplan el criterio.",
            message_key="error.device_not_found",
        )
        result = render_error(exc)
        self.assertEqual(result, EN["error.device_not_found"])

    def test_render_error_en_device_not_paired(self) -> None:
        """render_error en en devuelve la traducción inglesa de DeviceNotPairedError."""
        set_lang("en")
        exc = DeviceNotPairedError(
            "El dispositivo no esta emparejado con esta Mac.",
            message_key="error.device_not_paired",
        )
        result = render_error(exc)
        self.assertEqual(result, EN["error.device_not_paired"])
        self.assertNotIn("emparejado", result)

    def test_render_error_en_device_not_trusted(self) -> None:
        """render_error en en devuelve la traducción inglesa de DeviceNotTrustedError."""
        set_lang("en")
        exc = DeviceNotTrustedError(
            "lockdownd rechazó el HostID del host.",
            message_key="error.device_not_trusted",
        )
        result = render_error(exc)
        self.assertEqual(result, EN["error.device_not_trusted"])

    def test_render_error_en_tls_handshake(self) -> None:
        """render_error en en devuelve la traducción inglesa de TlsHandshakeError."""
        set_lang("en")
        exc = TlsHandshakeError(
            "falló el handshake TLS.",
            message_key="error.tls_handshake",
        )
        result = render_error(exc)
        self.assertEqual(result, EN["error.tls_handshake"])

    def test_render_error_en_ioctl_unavailable(self) -> None:
        """render_error en en devuelve la traducción inglesa de IoctlUnavailableError."""
        set_lang("en")
        exc = IoctlUnavailableError(
            "IOKit no está disponible; usa la guía de botones manual.",
            message_key="error.ioctl_unavailable",
        )
        result = render_error(exc)
        self.assertEqual(result, EN["error.ioctl_unavailable"])


# ---------------------------------------------------------------------------
# 3. render_error — fallback a str(exc) cuando no hay message_key
# ---------------------------------------------------------------------------

class TestRenderErrorFallback(unittest.TestCase):
    """render_error() cae a str(exc) cuando la excepción no tiene message_key."""

    def setUp(self) -> None:
        set_lang("es")

    def tearDown(self) -> None:
        set_lang("es")

    def test_fallback_sin_message_key(self) -> None:
        """Excepción propia sin message_key -> render_error devuelve str(exc)."""
        exc = DeviceNotFoundError("texto en es-MX sin clave")
        self.assertEqual(render_error(exc), "texto en es-MX sin clave")

    def test_fallback_excepcion_generica(self) -> None:
        """Excepción genérica (no del proyecto) -> render_error devuelve str(exc)."""
        exc = ValueError("error genérico")
        self.assertEqual(render_error(exc), "error genérico")

    def test_fallback_en_lang_sin_key(self) -> None:
        """Con --lang en y sin message_key, render_error sigue devolviendo str(exc) es-MX."""
        set_lang("en")
        exc = DeviceNotFoundError("texto en es-MX sin clave")
        self.assertEqual(render_error(exc), "texto en es-MX sin clave")

    def test_fallback_application_error_sin_key(self) -> None:
        """ApplicationError sin message_key -> render_error devuelve str(exc)."""
        exc = EnterRecoveryError("fallo inesperado de prueba")
        self.assertIsNone(exc.message_key)
        self.assertEqual(render_error(exc), "fallo inesperado de prueba")


# ---------------------------------------------------------------------------
# 4. render_error — interpolación de params
# ---------------------------------------------------------------------------

class TestRenderErrorParams(unittest.TestCase):
    """render_error() interpola correctamente los params en es y en."""

    def setUp(self) -> None:
        set_lang("es")

    def tearDown(self) -> None:
        set_lang("es")

    def test_params_interpolados_es(self) -> None:
        """render_error en es interpola {udid} correctamente."""
        exc = DeviceNotFoundError(
            "no se encontró un dispositivo con UDID abc123.",
            message_key="error.device_not_found_by_udid",
            params={"udid": "abc123"},
        )
        result = render_error(exc)
        self.assertIn("abc123", result)

    def test_params_interpolados_en(self) -> None:
        """render_error en en interpola {udid} correctamente."""
        set_lang("en")
        exc = DeviceNotFoundError(
            "no se encontró un dispositivo con UDID XY789.",
            message_key="error.device_not_found_by_udid",
            params={"udid": "XY789"},
        )
        result = render_error(exc)
        self.assertIn("XY789", result)
        # Debe ser el texto en inglés.
        self.assertIn("no device found", result)

    def test_params_detail_en_tunnel_failed(self) -> None:
        """render_error en en interpola {detail} en error.tunnel_failed."""
        set_lang("en")
        exc = EnterRecoveryError(
            "No se pudo establecer el canal: conn refused.",
            message_key="error.tunnel_failed",
            params={"detail": "conn refused"},
        )
        result = render_error(exc)
        self.assertIn("conn refused", result)
        self.assertIn("lockdownd", result)

    def test_params_mode_en_device_wrong_mode(self) -> None:
        """render_error en en interpola {mode} en error.device_wrong_mode."""
        set_lang("en")
        exc = DeviceNotFoundError(
            "El dispositivo no está en Recovery ni DFU (modo actual: Normal).",
            message_key="error.device_wrong_mode",
            params={"mode": "Normal"},
        )
        result = render_error(exc)
        self.assertIn("Normal", result)
        self.assertNotIn("Recovery ni DFU", result)  # texto es-MX no debe aparecer


# ---------------------------------------------------------------------------
# 5. Paridad del catálogo — las nuevas claves existen en ambos idiomas
# ---------------------------------------------------------------------------

class TestErrorKeyParity(unittest.TestCase):
    """Las nuevas claves de error deben estar en ambos catálogos (paridad total)."""

    def test_error_keys_present_in_both_catalogs(self) -> None:
        """Todas las claves con prefijo 'error.' deben estar en es-MX y en inglés."""
        error_keys_es = {k for k in ES if k.startswith("error.")}
        error_keys_en = {k for k in EN if k.startswith("error.")}
        self.assertEqual(
            error_keys_es,
            error_keys_en,
            "Las claves de error no tienen paridad entre es-MX y en.",
        )

    def test_total_parity_still_holds(self) -> None:
        """La paridad total del catálogo sigue correcta después de agregar claves de error."""
        es_keys = set(ES.keys())
        en_keys = set(EN.keys())
        self.assertEqual(
            es_keys,
            en_keys,
            f"Claves sin paridad: solo en es={sorted(es_keys - en_keys)}, "
            f"solo en en={sorted(en_keys - es_keys)}",
        )

    def test_error_keys_count_minimum(self) -> None:
        """Deben existir al menos 13 claves de error (las definidas en P4)."""
        error_keys_es = {k for k in ES if k.startswith("error.")}
        self.assertGreaterEqual(len(error_keys_es), 13)

    def test_specific_error_keys_exist(self) -> None:
        """Claves específicas de P4 deben existir en ambos catálogos."""
        expected_keys = [
            "error.device_not_found_by_udid",
            "error.device_not_found",
            "error.ambiguous_device",
            "error.device_no_udid",
            "error.device_not_paired",
            "error.no_device_id",
            "error.tunnel_failed",
            "error.device_wrong_mode",
            "error.device_not_trusted",
            "error.tls_handshake",
            "error.enter_recovery_rejected",
            "error.ioctl_unavailable",
            "error.usb_transfer",
            "error.recovery_command",
        ]
        for key in expected_keys:
            with self.subTest(key=key):
                self.assertIn(key, ES, f"Clave {key} no encontrada en es-MX.")
                self.assertIn(key, EN, f"Clave {key} no encontrada en en.")

    def test_error_values_non_empty(self) -> None:
        """Todos los valores de claves 'error.*' deben ser cadenas no vacías."""
        for key in ES:
            if key.startswith("error."):
                with self.subTest(key=key, lang="es"):
                    self.assertTrue(ES[key], f"Valor vacío en es-MX para {key}")
        for key in EN:
            if key.startswith("error."):
                with self.subTest(key=key, lang="en"):
                    self.assertTrue(EN[key], f"Valor vacío en en para {key}")


# ---------------------------------------------------------------------------
# 6. Herencia — subclases siguen siendo instancias de las jerarquías correctas
# ---------------------------------------------------------------------------

class TestErrorHierarchyIntact(unittest.TestCase):
    """Agregar __init__ no debe romper la jerarquía de herencia."""

    def test_device_not_found_is_domain_error(self) -> None:
        """DeviceNotFoundError sigue siendo DomainError."""
        from pulseboot.domain.errors import DomainError
        exc = DeviceNotFoundError("texto", message_key="error.device_not_found")
        self.assertIsInstance(exc, DomainError)

    def test_ambiguous_device_is_domain_error(self) -> None:
        """AmbiguousDeviceError sigue siendo DomainError."""
        from pulseboot.domain.errors import DomainError
        exc = AmbiguousDeviceError("texto", message_key="error.ambiguous_device")
        self.assertIsInstance(exc, DomainError)

    def test_application_error_inherits_message_key(self) -> None:
        """ApplicationError (y subclases) heredan message_key de la base."""
        exc = DeviceNotPairedError("texto", message_key="error.device_not_paired")
        self.assertEqual(exc.message_key, "error.device_not_paired")

    def test_all_errors_are_base_error(self) -> None:
        """Todos los errores son instancias de PulsebootBaseError."""
        errors = [
            DeviceNotFoundError("a", message_key="error.device_not_found"),
            AmbiguousDeviceError("b", message_key="error.ambiguous_device"),
            DeviceNotPairedError("c", message_key="error.device_not_paired"),
            DeviceNotTrustedError("d", message_key="error.device_not_trusted"),
            TlsHandshakeError("e", message_key="error.tls_handshake"),
            EnterRecoveryError("f", message_key="error.no_device_id"),
            IoctlUnavailableError("g", message_key="error.ioctl_unavailable"),
            RecoveryCommandError("h", message_key="error.recovery_command"),
            UsbTransferError("i", message_key="error.usb_transfer"),
        ]
        for exc in errors:
            with self.subTest(exc=type(exc).__name__):
                self.assertIsInstance(exc, PulsebootBaseError)

    def test_params_mutation_safe(self) -> None:
        """Modificar el dict original después de crear el error no afecta params."""
        original_params = {"udid": "abc"}
        exc = DeviceNotFoundError(
            "texto",
            message_key="error.device_not_found_by_udid",
            params=original_params,
        )
        original_params["udid"] = "mutado"
        # El error debe conservar el valor original.
        self.assertEqual(exc.params["udid"], "abc")


if __name__ == "__main__":
    unittest.main()
