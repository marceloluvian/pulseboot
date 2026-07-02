# -*- coding: utf-8 -*-
"""Pruebas del catálogo i18n de la capa Presentation (P3).

Cubre:
    1. Paridad de claves: mismo conjunto exacto en es-MX y en.
    2. Salida por defecto (es-MX) sin cambios observables en el formatter.
    3. Función t() con interpolación de parámetros.
    4. Cambio de idioma con set_lang() / get_lang().
    5. Degradación a "[key]" para claves desconocidas.

Estas pruebas no abren curses, no requieren hardware y corren con:
    /usr/bin/python3 -m unittest tests.presentation.test_i18n
"""
import unittest

from pulseboot.presentation.i18n.catalog import t, set_lang, get_lang
from pulseboot.presentation.i18n.es_mx import MESSAGES as ES
from pulseboot.presentation.i18n.en import MESSAGES as EN


class TestCatalogParity(unittest.TestCase):
    """Verifica que ambos catálogos tengan exactamente las mismas claves."""

    def test_same_key_set(self) -> None:
        """Las claves de es-MX y en deben ser idénticas."""
        es_keys = set(ES.keys())
        en_keys = set(EN.keys())
        missing_in_en = es_keys - en_keys
        missing_in_es = en_keys - es_keys
        self.assertEqual(
            missing_in_en,
            set(),
            f"Claves presentes en es pero no en en: {sorted(missing_in_en)}",
        )
        self.assertEqual(
            missing_in_es,
            set(),
            f"Claves presentes en en pero no en es: {sorted(missing_in_es)}",
        )

    def test_no_empty_values_es(self) -> None:
        """Ningún valor del catálogo es-MX debe ser la cadena vacía."""
        empty = [k for k, v in ES.items() if not v]
        self.assertEqual(empty, [], f"Valores vacíos en es-MX: {empty}")

    def test_no_empty_values_en(self) -> None:
        """Ningún valor del catálogo en debe ser la cadena vacía."""
        empty = [k for k, v in EN.items() if not v]
        self.assertEqual(empty, [], f"Valores vacíos en en: {empty}")

    def test_key_count_matches(self) -> None:
        """Ambos catálogos deben tener el mismo número de claves."""
        self.assertEqual(len(ES), len(EN))


class TestDefaultEsOutput(unittest.TestCase):
    """Verifica que la salida es-MX de las funciones de formato no cambió."""

    def setUp(self) -> None:
        set_lang("es")

    def tearDown(self) -> None:
        set_lang("es")

    def test_no_devices_text_unchanged(self) -> None:
        """fmt.no_devices debe ser idéntico al texto original."""
        self.assertEqual(t("fmt.no_devices"), "Sin dispositivos detectados.")

    def test_devices_count_interpolation_es(self) -> None:
        """fmt.devices_count debe formatear correctamente en es."""
        result = t("fmt.devices_count", count=2)
        self.assertEqual(result, "Dispositivos detectados: 2")

    def test_column_headers_es(self) -> None:
        """Las cabeceras de columna originales en es-MX deben mantenerse."""
        self.assertEqual(t("fmt.col.udid"), "UDID")
        self.assertEqual(t("fmt.col.mode"), "Modo")
        self.assertEqual(t("fmt.col.variant"), "Variante")
        self.assertEqual(t("fmt.col.connection"), "Conexión")
        self.assertEqual(t("fmt.col.source"), "Origen")

    def test_status_initializing_es(self) -> None:
        """El mensaje de inicio de la TUI debe ser el original."""
        self.assertEqual(t("tui.status.initializing"), "Iniciando...")

    def test_in_progress_bar_es(self) -> None:
        """El segmento de progreso de la barra debe contener 'progreso'."""
        result = t("tui.bar.in_progress")
        self.assertIn("progreso", result)

    def test_status_bar_quit_es(self) -> None:
        """El segmento de salir debe ser '[q] salir' en es."""
        self.assertEqual(t("tui.bar.quit_long"), "[q] salir")

    def test_tab_labels_es(self) -> None:
        """Las etiquetas de pestaña originales deben mantenerse."""
        self.assertEqual(t("tui.tab.detail"), "Detalle")
        self.assertEqual(t("tui.tab.guide"), "Guía")
        self.assertEqual(t("tui.tab.log"), "Bitácora")

    def test_dialog_buttons_es(self) -> None:
        """Los botones del diálogo deben ser los originales en es."""
        self.assertEqual(t("tui.dialog.cancel"), "[ Cancelar ]")
        self.assertEqual(t("tui.dialog.confirm"), "[ Confirmar ]")

    def test_guide_dfu_enter_group_a_starts_with_grupo(self) -> None:
        """La guía DFU grupo A en es debe comenzar con 'Grupo A'."""
        guide_a = t("guide.dfu_enter.group_a")
        self.assertIn("Grupo A", guide_a)

    def test_guide_exit_group_b_starts_with_grupo(self) -> None:
        """La guía de salida grupo B en es debe comenzar con 'Grupo B'."""
        guide_b = t("guide.exit.group_b")
        self.assertIn("Grupo B", guide_b)

    def test_main_interrupted_es(self) -> None:
        """El mensaje de interrupción debe ser el original."""
        self.assertEqual(t("main.interrupted"), "\nInterrumpido por el usuario.")


class TestTFunction(unittest.TestCase):
    """Pruebas de la función t() con interpolación y cambio de idioma."""

    def setUp(self) -> None:
        set_lang("es")

    def tearDown(self) -> None:
        set_lang("es")

    def test_basic_lookup_es(self) -> None:
        """t() debe devolver el texto en es por defecto."""
        self.assertEqual(t("fmt.no_devices"), "Sin dispositivos detectados.")

    def test_param_interpolation_count(self) -> None:
        """t() debe interpolar {count} correctamente."""
        result = t("fmt.devices_count", count=5)
        self.assertEqual(result, "Dispositivos detectados: 5")

    def test_param_interpolation_time_name(self) -> None:
        """t() debe interpolar múltiples parámetros en la misma clave."""
        result = t("tui.op.forget.success_log", time="12:00:00", name="iPhone")
        self.assertIn("12:00:00", result)
        self.assertIn("iPhone", result)

    def test_param_interpolation_idx_n(self) -> None:
        """t() debe interpolar {idx} y {n} en tui.status.nth_device."""
        result = t("tui.status.nth_device", idx=2, n=3)
        self.assertEqual(result, "Dispositivo 2 de 3 seleccionado")

    def test_missing_key_returns_bracket_marker(self) -> None:
        """t() con clave desconocida debe devolver '[clave]' sin levantar."""
        result = t("this.key.does.not.exist")
        self.assertEqual(result, "[this.key.does.not.exist]")

    def test_missing_param_returns_template(self) -> None:
        """t() con parámetro faltante debe devolver el template sin interpolar."""
        result = t("fmt.devices_count")  # sin 'count'
        # Debe devolver el template intacto (no lanzar KeyError).
        self.assertIn("{count}", result)

    def test_change_language_to_en(self) -> None:
        """set_lang('en') debe cambiar la salida de t()."""
        set_lang("en")
        result = t("fmt.no_devices")
        self.assertEqual(result, "No devices detected.")

    def test_change_language_back_to_es(self) -> None:
        """Cambiar a 'en' y volver a 'es' debe restablecer la salida original."""
        set_lang("en")
        set_lang("es")
        result = t("fmt.no_devices")
        self.assertEqual(result, "Sin dispositivos detectados.")

    def test_get_lang_default(self) -> None:
        """get_lang() debe devolver 'es' por defecto."""
        self.assertEqual(get_lang(), "es")

    def test_get_lang_after_set(self) -> None:
        """get_lang() debe devolver 'en' después de set_lang('en')."""
        set_lang("en")
        self.assertEqual(get_lang(), "en")

    def test_invalid_lang_falls_back_to_es(self) -> None:
        """set_lang() con un código inválido debe dejar el idioma en 'es'."""
        set_lang("fr")
        self.assertEqual(get_lang(), "es")
        result = t("fmt.no_devices")
        self.assertEqual(result, "Sin dispositivos detectados.")

    def test_en_guide_group_a_starts_with_group(self) -> None:
        """La guía DFU grupo A en en debe comenzar con 'Group A'."""
        set_lang("en")
        guide_a = t("guide.dfu_enter.group_a")
        self.assertIn("Group A", guide_a)

    def test_en_tab_labels(self) -> None:
        """Las etiquetas de pestaña en en deben ser 'Detail', 'Guide', 'Log'."""
        set_lang("en")
        self.assertEqual(t("tui.tab.detail"), "Detail")
        self.assertEqual(t("tui.tab.guide"), "Guide")
        self.assertEqual(t("tui.tab.log"), "Log")

    def test_en_bar_in_progress_contains_progress(self) -> None:
        """El segmento de progreso en en debe contener 'progress'."""
        set_lang("en")
        result = t("tui.bar.in_progress")
        self.assertIn("progress", result)

    def test_en_status_lang_changed(self) -> None:
        """tui.status.lang_changed en en debe contener 'English'."""
        set_lang("en")
        result = t("tui.status.lang_changed")
        self.assertIn("English", result)

    def test_es_status_lang_changed(self) -> None:
        """tui.status.lang_changed en es debe contener 'español'."""
        result = t("tui.status.lang_changed")
        self.assertIn("español", result)

    def test_help_overlay_title_es(self) -> None:
        """El título del overlay en es debe ser ' Ayuda '."""
        self.assertEqual(t("tui.help.title"), " Ayuda ")

    def test_help_overlay_title_en(self) -> None:
        """El título del overlay en en debe ser ' Help '."""
        set_lang("en")
        self.assertEqual(t("tui.help.title"), " Help ")


class TestOperationResultI18n(unittest.TestCase):
    """Verifica que OperationResult de ExitRecovery y ForgetDevice se renderiza en i18n.

    Prueba que las claves devueltas por los casos de uso se resuelven
    correctamente en ambos idiomas vía t(key, **params), sin texto duro.
    Sin hardware, sin sockets, sin dependencias externas.
    """

    def setUp(self) -> None:
        set_lang("es")

    def tearDown(self) -> None:
        set_lang("es")

    def test_exit_recovery_ok_clave_existe_en_catalogo(self) -> None:
        """La clave 'exit.recovery_ok' existe en ambos catálogos."""
        from pulseboot.presentation.i18n.es_mx import MESSAGES as ES
        from pulseboot.presentation.i18n.en import MESSAGES as EN
        self.assertIn("exit.recovery_ok", ES)
        self.assertIn("exit.recovery_ok", EN)

    def test_exit_recovery_ok_se_renderiza_en_espanol(self) -> None:
        """La clave 'exit.recovery_ok' se renderiza en español con texto es-MX."""
        set_lang("es")
        msg_es = t("exit.recovery_ok")
        self.assertIn("saliendo", msg_es)

    def test_exit_recovery_ok_se_renderiza_en_ingles(self) -> None:
        """La clave 'exit.recovery_ok' se renderiza en inglés bajo lang=en."""
        set_lang("en")
        msg_en = t("exit.recovery_ok")
        # El texto inglés no debe contener palabras clave en español.
        self.assertNotIn("saliendo", msg_en)
        self.assertGreater(len(msg_en), 0)

    def test_exit_command_fail_interpola_exc_en_espanol(self) -> None:
        """La clave 'exit.command_fail' interpola {exc} en español."""
        set_lang("es")
        msg = t("exit.command_fail", exc="timeout")
        self.assertIn("timeout", msg)
        self.assertIn("Falló", msg)

    def test_exit_command_fail_interpola_exc_en_ingles(self) -> None:
        """La clave 'exit.command_fail' interpola {exc} en inglés."""
        set_lang("en")
        msg = t("exit.command_fail", exc="timeout")
        self.assertIn("timeout", msg)
        self.assertNotIn("Falló", msg)

    def test_exit_result_via_use_case_se_renderiza_en_ingles(self) -> None:
        """OperationResult de ExitRecovery se renderiza en inglés bajo lang=en."""
        from pulseboot.application.use_cases.exit_recovery import ExitRecoveryUseCase
        from pulseboot.domain.entities import PhysicalDevice
        from pulseboot.domain.enums import DeviceMode
        from tests.application.fakes.fake_iboot_gateway import FakeIBootGateway
        from tests.application.fakes.fake_usb_enumerator import FakeUsbEnumerator

        device = PhysicalDevice(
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
        uc = ExitRecoveryUseCase(
            iboot_gateway=FakeIBootGateway(),
            usb_enumerator=FakeUsbEnumerator(reenumerate_result=False),
        )

        result = uc.execute(device=device)

        # Renderizar en inglés: el texto debe ser en inglés, no en español.
        set_lang("en")
        msg_en = t(result.message_key, **result.params)
        self.assertNotIn("saliendo", msg_en)
        self.assertGreater(len(msg_en), 0)

        # Restaurar a español y verificar que el mismo resultado rinde en español.
        set_lang("es")
        msg_es = t(result.message_key, **result.params)
        self.assertIn("saliendo", msg_es)

    def test_forget_ok_se_renderiza_en_ingles(self) -> None:
        """OperationResult de ForgetDevice (éxito) se renderiza en inglés."""
        from pulseboot.application.use_cases.forget_device import ForgetDeviceUseCase
        from tests.application.fakes.fake_usb_enumerator import FakeUsbEnumerator

        uc = ForgetDeviceUseCase(
            usb_enumerator=FakeUsbEnumerator(reenumerate_result=True),
        )

        result = uc.execute(location_id=1000)

        set_lang("en")
        msg_en = t(result.message_key, **result.params)
        # El texto en inglés no debe contener "emitió" (español).
        self.assertNotIn("emitió", msg_en)
        self.assertGreater(len(msg_en), 0)

    def test_paridad_claves_exit_y_forget_en_ambos_catalogos(self) -> None:
        """Todas las claves exit.* y forget.* existen en es-MX y en."""
        from pulseboot.presentation.i18n.es_mx import MESSAGES as ES
        from pulseboot.presentation.i18n.en import MESSAGES as EN
        expected_keys = [
            "exit.recovery_ok",
            "exit.iokit_down",
            "exit.command_fail",
            "exit.dfu_reenumerate_ok",
            "exit.dfu_reenumerate_fail",
            "exit.dfu_no_location",
            "forget.no_location",
            "forget.ok",
            "forget.fail",
        ]
        for key in expected_keys:
            with self.subTest(key=key):
                self.assertIn(key, ES, f"Clave '{key}' falta en es-MX")
                self.assertIn(key, EN, f"Clave '{key}' falta en en")


class TestStatusBarIntegration(unittest.TestCase):
    """Verifica que build_status_bar() usa correctamente el catálogo."""

    def setUp(self) -> None:
        set_lang("es")

    def tearDown(self) -> None:
        set_lang("es")

    def test_no_device_bar_es_contains_tab(self) -> None:
        """La barra sin dispositivo en es debe contener '[Tab]'."""
        from pulseboot.presentation.tui.widgets.status_bar import build_status_bar
        bar = build_status_bar(None, None, 80)
        self.assertIn("[Tab]", bar)

    def test_no_device_bar_es_contains_quit(self) -> None:
        """La barra sin dispositivo en es debe contener '[q]'."""
        from pulseboot.presentation.tui.widgets.status_bar import build_status_bar
        bar = build_status_bar(None, None, 80)
        self.assertIn("[q]", bar)

    def test_no_device_bar_en_contains_quit(self) -> None:
        """La barra sin dispositivo en en debe contener '[q]'."""
        from pulseboot.presentation.tui.widgets.status_bar import build_status_bar
        set_lang("en")
        bar = build_status_bar(None, None, 80)
        self.assertIn("[q]", bar)

    def test_operation_bar_es_contains_progreso(self) -> None:
        """La barra en progreso en es debe contener 'progreso'."""
        from pulseboot.presentation.tui.widgets.status_bar import build_status_bar
        bar = build_status_bar(None, None, 80, operation_active=True)
        self.assertIn("progreso", bar)

    def test_operation_bar_en_contains_progress(self) -> None:
        """La barra en progreso en en debe contener 'progress'."""
        from pulseboot.presentation.tui.widgets.status_bar import build_status_bar
        set_lang("en")
        bar = build_status_bar(None, None, 80, operation_active=True)
        self.assertIn("progress", bar)


if __name__ == "__main__":
    unittest.main()
