# -*- coding: utf-8 -*-
"""Pruebas headless de la máquina de estados de TuiApp.

Verifica transiciones de estado puras (selección, foco, pestaña activa,
apertura/cierre de diálogo, guardrails de operación, enriquecimiento con caché,
olvidar dispositivo) SIN abrir curses ni un terminal real.

Cómo se evita curses aquí:
  - TuiApp.__init__ no abre ninguna ventana curses; solo guarda los UC.
  - Los métodos de estado (_move_selection, _toggle_focus, _handle_key, etc.)
    no llaman a win.addstr ni a curses.initscr.
  - _do_enter_recovery y _do_exit_recovery sí llaman a stdscr.erase/refresh;
    se pasan mocks con esos métodos como no-ops.
  - _do_forget no usa stdscr; se puede pasar None.
  - _handle_key y _handle_dialog_key usan stdscr solo cuando se confirma la
    acción destructiva; los tests de cancelación pasan None con seguridad.

Requisito de ejecución:
    /usr/bin/python3 -m unittest discover
    (sin hardware conectado, sin terminal curses, sin pip)
"""
from __future__ import annotations

import dataclasses
import unittest
from typing import Any, Optional

# ---------------------------------------------------------------------------
# Imports de la app
# ---------------------------------------------------------------------------

from pulseboot.presentation.tui.app import TuiApp, _compute_layout
from pulseboot.presentation.tui.screens.device_list import compute_scroll
from pulseboot.presentation.tui.widgets.status_bar import build_status_bar
from pulseboot.domain.entities import (
    DetectionResult,
    PhysicalDevice,
    SourceStatus,
)
from pulseboot.domain.enums import DeviceMode, DfuVariant, DfuModelGroup
from pulseboot.application.errors import (
    DeviceNotPairedError,
    IoctlUnavailableError,
)
from pulseboot.application.results import OperationResult


# ---------------------------------------------------------------------------
# Fakes de casos de uso (mínimos; solo la interfaz que TuiApp utiliza)
# ---------------------------------------------------------------------------

class _FakeDetectUC:
    """Fake de DetectDevicesUseCase: devuelve un resultado prefijado."""

    def __init__(
        self,
        devices: list,
        sources: Optional[list] = None,
    ) -> None:
        self._result = DetectionResult(
            devices=list(devices),
            sources=sources or [
                SourceStatus("usbmux", True),
                SourceStatus("iokit", True),
            ],
        )
        self.execute_count: int = 0

    def execute(self) -> DetectionResult:
        """Devuelve el resultado configurado."""
        self.execute_count += 1
        return self._result


class _FakeDescribeUC:
    """Fake de DescribeDeviceUseCase: enriquece con datos prefijados."""

    def __init__(
        self,
        product_type: Optional[str] = None,
        product_name: Optional[str] = None,
    ) -> None:
        self._pt = product_type
        self._pn = product_name
        self.execute_count: int = 0

    def execute(self, device: PhysicalDevice) -> PhysicalDevice:
        """Devuelve el device enriquecido con los datos configurados."""
        self.execute_count += 1
        return dataclasses.replace(device, product_type=self._pt, product_name=self._pn)


class _FakeEnterUC:
    """Fake de EnterRecoveryUseCase: éxito o lanza la excepción configurada."""

    def __init__(self, raise_exc: Optional[Exception] = None) -> None:
        self._exc = raise_exc
        self.execute_count: int = 0

    def execute(self, udid: Optional[str] = None) -> None:
        """Registra la llamada y opcionalmente lanza."""
        self.execute_count += 1
        if self._exc is not None:
            raise self._exc


class _FakeExitUC:
    """Fake de ExitRecoveryUseCase: devuelve el OperationResult configurado."""

    _DEFAULT = OperationResult(success=True, message_key="exit.recovery_ok")

    def __init__(self, result: "OperationResult | None" = None) -> None:
        self._result: OperationResult = result if result is not None else self._DEFAULT
        self.execute_count: int = 0

    def execute(self, device: PhysicalDevice) -> OperationResult:
        """Registra la llamada y devuelve el resultado configurado."""
        self.execute_count += 1
        return self._result


class _FakeGuideUC:
    """Fake de GuideDfuUseCase: devuelve siempre el grupo más común."""

    def execute(self, product_name: Optional[str]) -> DfuModelGroup:
        """Devuelve IPHONE_8_AND_LATER como valor por defecto."""
        return DfuModelGroup.IPHONE_8_AND_LATER


class _FakeForgetUC:
    """Fake de ForgetDeviceUseCase: devuelve el OperationResult configurado."""

    _DEFAULT = OperationResult(success=True, message_key="forget.ok")

    def __init__(self, result: "OperationResult | None" = None) -> None:
        self._result: OperationResult = result if result is not None else self._DEFAULT
        self.execute_count: int = 0

    def execute(self, location_id: Optional[int]) -> OperationResult:
        """Registra la llamada y devuelve el resultado configurado."""
        self.execute_count += 1
        return self._result


# ---------------------------------------------------------------------------
# Mock mínimo de ventana curses para operaciones destructivas
# ---------------------------------------------------------------------------

class _MockStdscr:
    """Objeto que simula curses.window para pruebas: todas las llamadas son no-ops."""

    def erase(self) -> None:
        """No-op: simula borrar la pantalla."""

    def refresh(self) -> None:
        """No-op: simula refrescar la pantalla."""

    def getmaxyx(self) -> tuple:
        """Devuelve dimensiones fijas suficientes para _compute_layout."""
        return (24, 80)

    def addstr(self, *args: Any, **kwargs: Any) -> None:
        """No-op: simula escribir texto en la pantalla."""

    def move(self, *args: Any) -> None:
        """No-op."""

    def clrtoeol(self) -> None:
        """No-op."""


# ---------------------------------------------------------------------------
# Helpers de construcción
# ---------------------------------------------------------------------------

def _make_app(**kwargs: Any) -> TuiApp:
    """Construye un TuiApp con fakes inyectados."""
    return TuiApp(
        detect_uc=kwargs.get("detect_uc", _FakeDetectUC([])),
        describe_uc=kwargs.get("describe_uc", _FakeDescribeUC()),
        enter_uc=kwargs.get("enter_uc", _FakeEnterUC()),
        exit_uc=kwargs.get("exit_uc", _FakeExitUC()),
        guide_uc=kwargs.get("guide_uc", _FakeGuideUC()),
        forget_uc=kwargs.get("forget_uc", _FakeForgetUC()),
    )


def _make_device(
    mode: DeviceMode = DeviceMode.NORMAL,
    udid: str = "test-udid-001",
    location_id: int = 1234,
    **kwargs: Any,
) -> PhysicalDevice:
    """Construye un PhysicalDevice de prueba con valores por defecto."""
    return PhysicalDevice(
        udid=udid,
        mode=mode,
        dfu_variant=kwargs.get("dfu_variant", None),
        product_id=kwargs.get("product_id", 0x12A8),
        location_id=location_id,
        device_id=kwargs.get("device_id", 1),
        connection_type="USB",
        source="usbmux",
        raw_connections=[],
    )


def _test_layout() -> dict:
    """Layout válido de 24x80 para pasar a los métodos que lo requieren."""
    return _compute_layout(24, 80)


# ===========================================================================
# TestTuiAppInitialState
# ===========================================================================

class TestTuiAppInitialState(unittest.TestCase):
    """Verifica el estado inicial de TuiApp justo después de la construcción."""

    def setUp(self) -> None:
        self.app = _make_app()

    def test_focus_starts_on_list(self) -> None:
        """El foco arranca en el panel de lista [C]."""
        self.assertEqual(self.app._focus, "list")

    def test_active_tab_starts_on_actions(self) -> None:
        """La pestaña activa del panel [D] arranca en 'actions' (nueva pestaña por defecto)."""
        self.assertEqual(self.app._active_tab, "actions")

    def test_devices_list_starts_empty(self) -> None:
        """La lista de dispositivos arranca vacía."""
        self.assertEqual(self.app._devices, [])

    def test_selected_index_starts_at_zero(self) -> None:
        """El índice de selección arranca en 0."""
        self.assertEqual(self.app._selected_idx, 0)

    def test_no_dialog_initially(self) -> None:
        """No hay diálogo abierto al iniciar."""
        self.assertIsNone(self.app._dialog)

    def test_help_overlay_hidden_initially(self) -> None:
        """El overlay de ayuda no se muestra al iniciar."""
        self.assertFalse(self.app._show_help)

    def test_operation_not_active_initially(self) -> None:
        """No hay operación en curso al iniciar."""
        self.assertFalse(self.app._operation_active)

    def test_operation_resets_false_initially(self) -> None:
        """El guardrail de reinicio arranca desactivado."""
        self.assertFalse(self.app._operation_resets)

    def test_quit_confirm_pending_false_initially(self) -> None:
        """El doble-q para salir arranca sin confirmar."""
        self.assertFalse(self.app._quit_confirm_pending)

    def test_excluded_set_starts_empty(self) -> None:
        """El conjunto de exclusión arranca vacío."""
        self.assertEqual(self.app._excluded_set, set())


# ===========================================================================
# TestTuiAppSelectedDevice
# ===========================================================================

class TestTuiAppSelectedDevice(unittest.TestCase):
    """Verifica el helper _selected_device."""

    def test_returns_none_when_list_empty(self) -> None:
        app = _make_app()
        self.assertIsNone(app._selected_device())

    def test_returns_correct_device(self) -> None:
        app = _make_app()
        d0 = _make_device(udid="a")
        d1 = _make_device(udid="b")
        app._devices = [d0, d1]
        app._selected_idx = 1
        self.assertEqual(app._selected_device().udid, "b")

    def test_returns_none_when_index_out_of_bounds(self) -> None:
        """Si _selected_idx es mayor que la lista, devuelve None."""
        app = _make_app()
        app._devices = [_make_device()]
        app._selected_idx = 5
        self.assertIsNone(app._selected_device())

    def test_returns_none_when_negative_index(self) -> None:
        """Si _selected_idx es negativo, devuelve None."""
        app = _make_app()
        app._devices = [_make_device()]
        app._selected_idx = -1
        self.assertIsNone(app._selected_device())


# ===========================================================================
# TestTuiAppNavigation
# ===========================================================================

class TestTuiAppNavigation(unittest.TestCase):
    """Verifica la navegación por teclado: selección y foco."""

    def _app_with_n_devices(self, n: int = 3) -> TuiApp:
        """Crea un app con n dispositivos en la lista."""
        app = _make_app()
        app._devices = [_make_device(udid=f"udid-{i}", location_id=i) for i in range(n)]
        app._selected_idx = 0
        return app

    # -- _move_selection --

    def test_move_forward(self) -> None:
        app = self._app_with_n_devices(3)
        app._move_selection(1)
        self.assertEqual(app._selected_idx, 1)

    def test_move_backward(self) -> None:
        app = self._app_with_n_devices(3)
        app._selected_idx = 2
        app._move_selection(-1)
        self.assertEqual(app._selected_idx, 1)

    def test_move_wraps_forward(self) -> None:
        """Moverse más allá del último elemento vuelve al primero."""
        app = self._app_with_n_devices(3)
        app._selected_idx = 2
        app._move_selection(1)
        self.assertEqual(app._selected_idx, 0)

    def test_move_wraps_backward(self) -> None:
        """Moverse antes del primer elemento va al último."""
        app = self._app_with_n_devices(3)
        app._selected_idx = 0
        app._move_selection(-1)
        self.assertEqual(app._selected_idx, 2)

    def test_move_no_op_on_empty_list(self) -> None:
        """No cambia el índice si la lista está vacía."""
        app = _make_app()
        app._move_selection(1)
        self.assertEqual(app._selected_idx, 0)

    def test_move_single_element(self) -> None:
        """Con un solo elemento, el índice no cambia."""
        app = _make_app()
        app._devices = [_make_device()]
        app._selected_idx = 0
        app._move_selection(1)
        self.assertEqual(app._selected_idx, 0)

    # -- _toggle_focus --

    def test_toggle_focus_list_to_detail(self) -> None:
        app = _make_app()
        app._focus = "list"
        app._toggle_focus()
        self.assertEqual(app._focus, "detail")

    def test_toggle_focus_detail_to_list(self) -> None:
        app = _make_app()
        app._focus = "detail"
        app._toggle_focus()
        self.assertEqual(app._focus, "list")

    def test_toggle_focus_twice_returns_to_original(self) -> None:
        app = _make_app()
        app._focus = "list"
        app._toggle_focus()
        app._toggle_focus()
        self.assertEqual(app._focus, "list")

    # -- tabs --

    def test_next_tab_cycles_forward(self) -> None:
        """Ciclo adelante: actions->detail->guide->log->diagnose->actions (5 pestanas)."""
        app = _make_app()
        app._active_tab = "actions"
        app._next_tab()
        self.assertEqual(app._active_tab, "detail")
        app._next_tab()
        self.assertEqual(app._active_tab, "guide")
        app._next_tab()
        self.assertEqual(app._active_tab, "log")
        app._next_tab()
        self.assertEqual(app._active_tab, "diagnose")
        app._next_tab()
        self.assertEqual(app._active_tab, "actions")

    def test_prev_tab_cycles_backward(self) -> None:
        """Ciclo atras: actions->diagnose->log->guide->detail->actions (5 pestanas)."""
        app = _make_app()
        app._active_tab = "actions"
        app._prev_tab()
        self.assertEqual(app._active_tab, "diagnose")
        app._prev_tab()
        self.assertEqual(app._active_tab, "log")
        app._prev_tab()
        self.assertEqual(app._active_tab, "guide")
        app._prev_tab()
        self.assertEqual(app._active_tab, "detail")
        app._prev_tab()
        self.assertEqual(app._active_tab, "actions")

    def test_set_active_tab_direct(self) -> None:
        app = _make_app()
        app._set_active_tab("log")
        self.assertEqual(app._active_tab, "log")


# ===========================================================================
# TestTuiAppHandleKey – teclas no destructivas
# ===========================================================================

class TestTuiAppHandleKey(unittest.TestCase):
    """Verifica _handle_key para teclas que no necesitan curses real."""

    def test_q_returns_false(self) -> None:
        """[q] devuelve False (detiene el bucle)."""
        app = _make_app()
        result = app._handle_key(ord("q"), None, {})
        self.assertFalse(result)

    def test_question_mark_shows_help(self) -> None:
        """[?] activa el overlay de ayuda."""
        app = _make_app()
        result = app._handle_key(ord("?"), None, {})
        self.assertTrue(result)
        self.assertTrue(app._show_help)

    def test_r_triggers_refresh(self) -> None:
        """[r] llama a _auto_refresh (el detect_uc se invoca)."""
        detect_uc = _FakeDetectUC([_make_device()])
        app = _make_app(detect_uc=detect_uc)
        app._handle_key(ord("r"), None, {})
        self.assertGreaterEqual(detect_uc.execute_count, 1)

    def test_tab_toggles_focus(self) -> None:
        """[Tab] alterna el foco entre list y detail."""
        app = _make_app()
        app._focus = "list"
        app._handle_key(ord("\t"), None, {})
        self.assertEqual(app._focus, "detail")

    def test_d_opens_guide_tab(self) -> None:
        """[d] activa la pestaña Guía y pone el foco en detail."""
        app = _make_app()
        app._handle_key(ord("d"), None, {})
        self.assertEqual(app._active_tab, "guide")
        self.assertEqual(app._focus, "detail")

    def test_e_no_effect_when_no_device(self) -> None:
        """[e] sin dispositivo seleccionado no abre diálogo."""
        app = _make_app()
        app._handle_key(ord("e"), None, {})
        self.assertIsNone(app._dialog)

    def test_e_no_effect_on_recovery_device(self) -> None:
        """[e] no abre diálogo si el dispositivo está en Recovery."""
        device = _make_device(mode=DeviceMode.RECOVERY)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        app._handle_key(ord("e"), None, {})
        self.assertIsNone(app._dialog)

    def test_x_no_effect_on_normal_device(self) -> None:
        """[x] no abre diálogo si el dispositivo está en Normal."""
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        app._handle_key(ord("x"), None, {})
        self.assertIsNone(app._dialog)

    def test_quit_confirm_resets_on_non_q_key(self) -> None:
        """Cualquier tecla distinta de [q] resetea el pending de doble-q."""
        app = _make_app()
        app._operation_active = True
        app._operation_resets = True
        app._quit_confirm_pending = True
        app._handle_key(ord("r"), None, {})
        self.assertFalse(app._quit_confirm_pending)


# ===========================================================================
# TestTuiAppDialogOpen
# ===========================================================================

class TestTuiAppDialogOpen(unittest.TestCase):
    """Verifica la apertura de diálogos de confirmación."""

    def test_enter_recovery_dialog_opens_for_normal_device(self) -> None:
        """[e] abre el diálogo cuando el dispositivo está en modo Normal."""
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        app._handle_key(ord("e"), None, {})
        self.assertIsNotNone(app._dialog)

    def test_dialog_default_focus_is_cancelar(self) -> None:
        """El diálogo abre con el foco en Cancelar (button_focus = 0)."""
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        app._open_dialog_enter(device, None, {})
        self.assertEqual(app._dialog["button_focus"], 0)

    def test_exit_recovery_dialog_opens_for_recovery_device(self) -> None:
        """[x] abre el diálogo cuando el dispositivo está en Recovery."""
        device = _make_device(mode=DeviceMode.RECOVERY)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        app._handle_key(ord("x"), None, {})
        self.assertIsNotNone(app._dialog)
        self.assertEqual(app._dialog["button_focus"], 0)

    def test_exit_dfu_dialog_opens_for_dfu_device(self) -> None:
        """[x] abre el diálogo cuando el dispositivo está en DFU."""
        device = _make_device(mode=DeviceMode.DFU, dfu_variant=DfuVariant.DFU)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        app._handle_key(ord("x"), None, {})
        self.assertIsNotNone(app._dialog)
        self.assertEqual(app._dialog["button_focus"], 0)

    def test_dialog_not_opened_when_operation_active(self) -> None:
        """Las teclas [e], [x], [k] no abren diálogo cuando hay operación en curso."""
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        app._operation_active = True

        for key in (ord("e"), ord("x")):
            app._handle_key(key, None, {})
            self.assertIsNone(app._dialog, f"Diálogo inesperadamente abierto para tecla '{chr(key)}'")


# ===========================================================================
# TestTuiAppDialogKeys
# ===========================================================================

class TestTuiAppDialogKeys(unittest.TestCase):
    """Verifica el manejo de teclas dentro del diálogo de confirmación."""

    def _open_dialog(self, app: TuiApp, device: PhysicalDevice) -> None:
        """Abre un diálogo de confirmación de enter_recovery."""
        app._open_dialog_enter(device, None, {})

    def test_esc_closes_dialog(self) -> None:
        """Esc (27) cierra el diálogo sin confirmar."""
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app()
        self._open_dialog(app, device)
        self.assertIsNotNone(app._dialog)
        app._handle_dialog_key(27, None, {})
        self.assertIsNone(app._dialog)

    def test_q_closes_dialog(self) -> None:
        """[q] dentro del diálogo lo cierra sin confirmar."""
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app()
        self._open_dialog(app, device)
        app._handle_dialog_key(ord("q"), None, {})
        self.assertIsNone(app._dialog)

    def test_tab_toggles_button_focus(self) -> None:
        """Tab alterna el foco entre Cancelar (0) y Confirmar (1)."""
        app = _make_app()
        app._dialog = {"title": "T", "body": [], "button_focus": 0, "on_confirm": None}
        app._handle_dialog_key(ord("\t"), None, {})
        self.assertEqual(app._dialog["button_focus"], 1)
        app._handle_dialog_key(ord("\t"), None, {})
        self.assertEqual(app._dialog["button_focus"], 0)

    def test_enter_on_cancelar_does_not_call_callback(self) -> None:
        """Enter con foco en Cancelar (0) cierra el diálogo sin ejecutar la acción."""
        callback_calls: list = []

        def dummy_callback(s: Any, l: Any) -> None:
            callback_calls.append(True)

        app = _make_app()
        app._dialog = {"title": "T", "body": [], "button_focus": 0, "on_confirm": dummy_callback}
        app._handle_dialog_key(ord("\n"), None, {})
        self.assertIsNone(app._dialog)
        self.assertEqual(len(callback_calls), 0)

    def test_enter_on_confirmar_calls_callback_with_fake(self) -> None:
        """Enter con foco en Confirmar (1) ejecuta el callback (con fakes)."""
        callback_calls: list = []

        def dummy_callback(s: Any, l: Any) -> None:
            callback_calls.append(True)

        app = _make_app()
        app._dialog = {"title": "T", "body": [], "button_focus": 1, "on_confirm": dummy_callback}
        app._handle_dialog_key(ord("\n"), None, {})
        self.assertIsNone(app._dialog)
        self.assertEqual(len(callback_calls), 1)

    def test_dialog_returns_true(self) -> None:
        """_handle_dialog_key siempre devuelve True (continúa el bucle)."""
        app = _make_app()
        app._dialog = {"title": "T", "body": [], "button_focus": 0, "on_confirm": None}
        result = app._handle_dialog_key(27, None, {})
        self.assertTrue(result)


# ===========================================================================
# TestTuiAppOperationGuardrails
# ===========================================================================

class TestTuiAppOperationGuardrails(unittest.TestCase):
    """Verifica que las teclas peligrosas se bloquean durante una operación."""

    def test_e_blocked_during_operation(self) -> None:
        """[e] no abre diálogo cuando _operation_active=True."""
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        app._operation_active = True
        app._handle_key(ord("e"), None, {})
        self.assertIsNone(app._dialog)

    def test_x_blocked_during_operation(self) -> None:
        """[x] no abre diálogo cuando _operation_active=True."""
        device = _make_device(mode=DeviceMode.RECOVERY)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        app._operation_active = True
        app._handle_key(ord("x"), None, {})
        self.assertIsNone(app._dialog)

    def test_o_blocked_during_operation(self) -> None:
        """[o] no llama a forget_uc cuando _operation_active=True."""
        forget_uc = _FakeForgetUC()
        device = _make_device()
        app = _make_app(forget_uc=forget_uc)
        app._devices = [device]
        app._selected_idx = 0
        app._operation_active = True
        app._handle_key(ord("o"), None, {})
        self.assertEqual(forget_uc.execute_count, 0)

    def test_q_double_press_exits_during_operation(self) -> None:
        """Durante operación, la primera [q] advierte; la segunda sale."""
        app = _make_app()
        app._operation_active = True
        app._operation_resets = True

        # Primera pulsación: solo muestra advertencia, continúa.
        result1 = app._handle_key(ord("q"), None, {})
        self.assertTrue(result1)
        self.assertTrue(app._quit_confirm_pending)

        # Segunda pulsación: sale del bucle.
        result2 = app._handle_key(ord("q"), None, {})
        self.assertFalse(result2)

    def test_q_exits_immediately_when_no_operation(self) -> None:
        """Sin operación activa, una sola [q] sale inmediatamente."""
        app = _make_app()
        result = app._handle_key(ord("q"), None, {})
        self.assertFalse(result)


# ===========================================================================
# TestTuiAppAutoRefresh
# ===========================================================================

class TestTuiAppAutoRefresh(unittest.TestCase):
    """Verifica el ciclo de detección automática y actualización de estado."""

    def test_refresh_populates_devices(self) -> None:
        """_auto_refresh actualiza la lista de dispositivos."""
        device = _make_device()
        detect_uc = _FakeDetectUC([device])
        app = _make_app(detect_uc=detect_uc)
        app._auto_refresh()
        self.assertEqual(len(app._devices), 1)
        self.assertEqual(detect_uc.execute_count, 1)

    def test_refresh_with_empty_result(self) -> None:
        """_auto_refresh maneja correctamente una lista vacía."""
        detect_uc = _FakeDetectUC([])
        app = _make_app(detect_uc=detect_uc)
        app._auto_refresh()
        self.assertEqual(len(app._devices), 0)

    def test_refresh_preserves_selection_by_udid(self) -> None:
        """Tras el refresco, la selección se mantiene en el mismo UDID."""
        d1 = _make_device(udid="udid-1", location_id=1)
        d2 = _make_device(udid="udid-2", location_id=2)
        detect_uc = _FakeDetectUC([d1, d2])
        app = _make_app(detect_uc=detect_uc)
        app._devices = [d1, d2]
        app._selected_idx = 1  # seleccionar d2

        app._auto_refresh()

        self.assertEqual(app._devices[app._selected_idx].udid, "udid-2")

    def test_refresh_updates_sources(self) -> None:
        """_auto_refresh actualiza la lista de SourceStatus."""
        sources = [
            SourceStatus("usbmux", False, detail="usbmuxd no respondió"),
            SourceStatus("iokit", True),
        ]
        detect_uc = _FakeDetectUC([], sources=sources)
        app = _make_app(detect_uc=detect_uc)
        app._auto_refresh()
        self.assertEqual(len(app._sources), 2)
        self.assertFalse(app._sources[0].available)

    def test_refresh_does_not_crash_on_exception(self) -> None:
        """Si detect_uc lanza, _auto_refresh no propaga la excepción."""

        class _BrokenDetectUC:
            def execute(self) -> DetectionResult:
                raise RuntimeError("Simulación de fallo de hardware")

        app = _make_app(detect_uc=_BrokenDetectUC())
        # No debe lanzar
        try:
            app._auto_refresh()
        except Exception as exc:
            self.fail(f"_auto_refresh propagó una excepción inesperada: {exc}")

    def test_refresh_clamps_selected_idx_when_list_shrinks(self) -> None:
        """Si la lista se reduce, el índice de selección se ajusta al nuevo máximo."""
        d0 = _make_device(udid="udid-0", location_id=0)
        d1 = _make_device(udid="udid-1", location_id=1)

        # Primera detección: 2 dispositivos
        detect_uc = _FakeDetectUC([d0, d1])
        app = _make_app(detect_uc=detect_uc)
        app._devices = [d0, d1]
        app._selected_idx = 1  # selección válida ahora

        # Segunda detección: solo 1 dispositivo
        detect_uc._result = DetectionResult(
            devices=[d0],
            sources=[SourceStatus("usbmux", True), SourceStatus("iokit", True)],
        )
        app._auto_refresh()

        self.assertLess(app._selected_idx, len(app._devices))


# ===========================================================================
# TestTuiAppEnrichmentCache
# ===========================================================================

class TestTuiAppEnrichmentCache(unittest.TestCase):
    """Verifica el enriquecimiento bajo demanda y el caché por UDID."""

    def test_enrich_populates_cache(self) -> None:
        """_enrich_selected llena el caché con product_type y product_name."""
        describe_uc = _FakeDescribeUC(product_type="iPhone15,2", product_name="iPhone 15 Pro")
        device = _make_device(mode=DeviceMode.NORMAL, udid="cache-udid-abc")
        app = _make_app(describe_uc=describe_uc)
        app._devices = [device]
        app._selected_idx = 0

        app._enrich_selected()

        self.assertIn("cache-udid-abc", app._enriched_cache)
        pt, pn, paired = app._enriched_cache["cache-udid-abc"]
        self.assertEqual(pt, "iPhone15,2")
        self.assertEqual(pn, "iPhone 15 Pro")
        # paired es None porque no se inyecto check_pairing_uc en _make_app().
        self.assertIsNone(paired)

    def test_enrich_not_called_twice_for_same_device(self) -> None:
        """El describe_uc solo se llama una vez por UDID gracias al caché."""
        describe_uc = _FakeDescribeUC(product_type="iPhone15,2")
        device = _make_device(mode=DeviceMode.NORMAL, udid="cache-udid-once")
        app = _make_app(describe_uc=describe_uc)
        app._devices = [device]
        app._selected_idx = 0

        app._enrich_selected()
        app._enrich_selected()  # segunda llamada debe usar caché

        self.assertEqual(describe_uc.execute_count, 1)

    def test_enrich_skips_recovery_device(self) -> None:
        """No se llama al describe_uc para dispositivos en Recovery."""
        describe_uc = _FakeDescribeUC(product_type="iPhone15,2")
        device = _make_device(mode=DeviceMode.RECOVERY, udid="rec-udid")
        app = _make_app(describe_uc=describe_uc)
        app._devices = [device]
        app._selected_idx = 0

        app._enrich_selected()

        self.assertEqual(describe_uc.execute_count, 0)

    def test_enrich_skips_dfu_device(self) -> None:
        """No se llama al describe_uc para dispositivos en DFU."""
        describe_uc = _FakeDescribeUC(product_type="iPhone15,2")
        device = _make_device(mode=DeviceMode.DFU, udid=None)
        app = _make_app(describe_uc=describe_uc)
        app._devices = [device]
        app._selected_idx = 0

        app._enrich_selected()

        self.assertEqual(describe_uc.execute_count, 0)

    def test_cache_reapplied_on_refresh(self) -> None:
        """El caché se re-aplica a los devices nuevos en cada _auto_refresh."""
        device = _make_device(mode=DeviceMode.NORMAL, udid="cache-refresh-udid")
        describe_uc = _FakeDescribeUC(product_type="iPhone15,2", product_name="iPhone 15 Pro")
        detect_uc = _FakeDetectUC([device])

        app = _make_app(detect_uc=detect_uc, describe_uc=describe_uc)
        app._auto_refresh()  # primer refresco: enriquece y cachea

        # Segundo refresco: el caché debe re-aplicarse sin llamar al describe_uc de nuevo.
        calls_before = describe_uc.execute_count
        app._auto_refresh()
        calls_after = describe_uc.execute_count

        self.assertEqual(calls_before, calls_after)
        # El device en la lista debe tener product_name del caché.
        self.assertEqual(app._devices[0].product_name, "iPhone 15 Pro")


# ===========================================================================
# TestTuiAppForget
# ===========================================================================

class TestTuiAppForget(unittest.TestCase):
    """Verifica la acción olvidar: limpieza de vista + llamada al UC."""

    def test_forget_removes_device_from_list(self) -> None:
        """El dispositivo olvidado desaparece de _devices."""
        d0 = _make_device(udid="a", location_id=1)
        d1 = _make_device(udid="b", location_id=2)
        forget_uc = _FakeForgetUC(result=OperationResult(success=True, message_key="forget.ok"))
        app = _make_app(forget_uc=forget_uc)
        app._devices = [d0, d1]
        app._selected_idx = 0

        app._do_forget(d0, None, {})

        self.assertEqual(len(app._devices), 1)
        self.assertEqual(app._devices[0].udid, "b")

    def test_forget_adjusts_selection_at_last_item(self) -> None:
        """Si se olvida el último item, el índice baja al nuevo máximo."""
        devices = [_make_device(udid=f"u{i}", location_id=i) for i in range(3)]
        forget_uc = _FakeForgetUC(result=OperationResult(success=True, message_key="forget.ok"))
        app = _make_app(forget_uc=forget_uc)
        app._devices = list(devices)
        app._selected_idx = 2  # último

        app._do_forget(devices[2], None, {})

        self.assertEqual(app._selected_idx, 1)
        self.assertLess(app._selected_idx, len(app._devices))

    def test_forget_all_devices_leaves_empty_list(self) -> None:
        """Olvidar el único dispositivo deja la lista vacía e índice en 0."""
        device = _make_device()
        forget_uc = _FakeForgetUC(result=OperationResult(success=True, message_key="forget.ok"))
        app = _make_app(forget_uc=forget_uc)
        app._devices = [device]
        app._selected_idx = 0

        app._do_forget(device, None, {})

        self.assertEqual(len(app._devices), 0)
        self.assertEqual(app._selected_idx, 0)

    def test_forget_calls_use_case_with_location_id(self) -> None:
        """_do_forget invoca forget_uc.execute(location_id)."""
        device = _make_device(location_id=9876)
        forget_uc = _FakeForgetUC(result=OperationResult(success=True, message_key="forget.ok"))
        app = _make_app(forget_uc=forget_uc)
        app._devices = [device]
        app._selected_idx = 0

        app._do_forget(device, None, {})

        self.assertEqual(forget_uc.execute_count, 1)

    def test_forget_via_o_key(self) -> None:
        """[o] llama a _do_forget independientemente del foco."""
        device = _make_device()
        forget_uc = _FakeForgetUC(result=OperationResult(success=True, message_key="forget.ok"))
        app = _make_app(forget_uc=forget_uc)
        app._devices = [device]
        app._selected_idx = 0

        app._handle_key(ord("o"), None, {})

        self.assertEqual(forget_uc.execute_count, 1)

    def test_k_in_list_focus_moves_selection_up(self) -> None:
        """[k] con foco en list mueve la selección hacia arriba (vim-up), no olvida."""
        device0 = _make_device(udid="u0", location_id=0)
        device1 = _make_device(udid="u1", location_id=1)
        forget_uc = _FakeForgetUC(result=OperationResult(success=True, message_key="forget.ok"))
        app = _make_app(forget_uc=forget_uc)
        app._devices = [device0, device1]
        app._selected_idx = 1
        app._focus = "list"

        app._handle_key(ord("k"), None, {})

        # La selección subió (vim-up); forget no fue llamado.
        self.assertEqual(app._selected_idx, 0)
        self.assertEqual(forget_uc.execute_count, 0)


# ===========================================================================
# TestTuiAppDoEnterRecovery
# ===========================================================================

class TestTuiAppDoEnterRecovery(unittest.TestCase):
    """Verifica _do_enter_recovery con fakes (sin hardware real)."""

    def _mock_call(self, app: TuiApp, device: PhysicalDevice) -> None:
        """Llama a _do_enter_recovery con mock stdscr y layout válido."""
        app._do_enter_recovery(device, _MockStdscr(), _test_layout())

    def test_calls_enter_uc(self) -> None:
        """_do_enter_recovery llama al caso de uso EnterRecoveryUseCase."""
        enter_uc = _FakeEnterUC()
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app(enter_uc=enter_uc)
        app._devices = [device]

        self._mock_call(app, device)

        self.assertEqual(enter_uc.execute_count, 1)

    def test_operation_flag_resets_after_success(self) -> None:
        """_operation_active vuelve a False tras una operación exitosa."""
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app(enter_uc=_FakeEnterUC())
        self._mock_call(app, device)
        self.assertFalse(app._operation_active)
        self.assertFalse(app._operation_resets)

    def test_operation_flag_resets_after_pairing_error(self) -> None:
        """_operation_active vuelve a False incluso con DeviceNotPairedError."""
        device = _make_device(mode=DeviceMode.NORMAL)
        enter_uc = _FakeEnterUC(raise_exc=DeviceNotPairedError("sin par"))
        app = _make_app(enter_uc=enter_uc)
        self._mock_call(app, device)
        self.assertFalse(app._operation_active)

    def test_status_set_to_error_on_exception(self) -> None:
        """Tras un error, la línea de estado refleja el nivel 'err'."""
        device = _make_device(mode=DeviceMode.NORMAL)
        enter_uc = _FakeEnterUC(raise_exc=DeviceNotPairedError("sin par"))
        app = _make_app(enter_uc=enter_uc)
        self._mock_call(app, device)
        self.assertEqual(app._status_level, "err")

    def test_log_entry_added_on_success(self) -> None:
        """Se agrega una entrada al log cuando la operación es exitosa."""
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app(enter_uc=_FakeEnterUC())
        app._log.clear()
        self._mock_call(app, device)
        self.assertGreater(len(app._log), 0)


# ===========================================================================
# TestTuiAppDoExitRecovery
# ===========================================================================

class TestTuiAppDoExitRecovery(unittest.TestCase):
    """Verifica _do_exit_recovery con fakes (sin hardware real)."""

    def _mock_call(self, app: TuiApp, device: PhysicalDevice) -> None:
        app._do_exit_recovery(device, _MockStdscr(), _test_layout())

    def test_calls_exit_uc_for_recovery_device(self) -> None:
        """_do_exit_recovery llama al caso de uso con el dispositivo."""
        device = _make_device(mode=DeviceMode.RECOVERY)
        exit_uc = _FakeExitUC(result=OperationResult(success=True, message_key="exit.recovery_ok"))
        app = _make_app(exit_uc=exit_uc)
        self._mock_call(app, device)
        self.assertEqual(exit_uc.execute_count, 1)

    def test_calls_exit_uc_for_dfu_device(self) -> None:
        """_do_exit_recovery también funciona con un dispositivo en DFU."""
        device = _make_device(mode=DeviceMode.DFU, dfu_variant=DfuVariant.DFU)
        exit_uc = _FakeExitUC(result=OperationResult(success=True, message_key="exit.recovery_ok"))
        app = _make_app(exit_uc=exit_uc)
        self._mock_call(app, device)
        self.assertEqual(exit_uc.execute_count, 1)

    def test_operation_flag_resets_after_success(self) -> None:
        """_operation_active vuelve a False tras una salida exitosa."""
        device = _make_device(mode=DeviceMode.RECOVERY)
        app = _make_app(exit_uc=_FakeExitUC(result=OperationResult(success=True, message_key="exit.recovery_ok")))
        self._mock_call(app, device)
        self.assertFalse(app._operation_active)

    def test_operation_flag_resets_after_failure(self) -> None:
        """_operation_active vuelve a False incluso con resultado (False, ...)."""
        device = _make_device(mode=DeviceMode.RECOVERY)
        app = _make_app(exit_uc=_FakeExitUC(result=OperationResult(success=False, message_key="exit.iokit_down")))
        self._mock_call(app, device)
        self.assertFalse(app._operation_active)

    def test_failed_exit_opens_guide_tab(self) -> None:
        """Un resultado (False, ...) activa la pestaña Guía para instrucciones manuales."""
        device = _make_device(mode=DeviceMode.RECOVERY)
        app = _make_app(exit_uc=_FakeExitUC(result=OperationResult(success=False, message_key="exit.iokit_down")))
        app._active_tab = "detail"
        self._mock_call(app, device)
        self.assertEqual(app._active_tab, "guide")

    def test_dfu_exit_opens_guide_tab_immediately(self) -> None:
        """Para DFU, la pestaña Guía se abre antes de intentar la salida."""
        device = _make_device(mode=DeviceMode.DFU)
        exit_uc = _FakeExitUC(result=OperationResult(success=True, message_key="exit.recovery_ok"))
        app = _make_app(exit_uc=exit_uc)
        app._active_tab = "detail"
        self._mock_call(app, device)
        # Para DFU siempre termina en la pestaña Guía (se abre al inicio)
        self.assertEqual(app._active_tab, "guide")

    def test_best_effort_result_is_logged(self) -> None:
        """El resultado de best-effort se registra en el log."""
        device = _make_device(mode=DeviceMode.RECOVERY)
        app = _make_app(exit_uc=_FakeExitUC(result=OperationResult(success=False, message_key="exit.iokit_down")))
        app._log.clear()
        self._mock_call(app, device)
        self.assertGreater(len(app._log), 0)


# ===========================================================================
# TestComputeScroll
# ===========================================================================

class TestComputeScroll(unittest.TestCase):
    """Verifica la función de cálculo de scroll para la lista de dispositivos."""

    def test_no_scroll_when_all_fit(self) -> None:
        """Si todos los items caben, el offset es 0."""
        self.assertEqual(compute_scroll(0, 3, 10), 0)

    def test_no_scroll_when_exactly_fits(self) -> None:
        """Si items == visible, el offset es 0."""
        self.assertEqual(compute_scroll(2, 5, 5), 0)

    def test_scroll_when_more_items_than_visible(self) -> None:
        """Con más items que filas visibles se aplica desplazamiento."""
        # 20 items, 10 visibles, seleccionado el 15 → offset hacia 15.
        offset = compute_scroll(15, 20, 10)
        # El seleccionado debe estar dentro del rango visible.
        self.assertLessEqual(offset, 15)
        self.assertGreaterEqual(offset + 10 - 1, 15)

    def test_scroll_does_not_exceed_max_offset(self) -> None:
        """El offset nunca supera total - visible."""
        offset = compute_scroll(19, 20, 10)
        self.assertLessEqual(offset, 20 - 10)

    def test_returns_zero_for_negative_selected(self) -> None:
        """Índice negativo devuelve offset 0."""
        self.assertEqual(compute_scroll(-1, 5, 3), 0)

    def test_returns_zero_for_zero_visible(self) -> None:
        """visible=0 devuelve offset 0 (guardia añadida)."""
        self.assertEqual(compute_scroll(5, 10, 0), 0)

    def test_returns_zero_for_negative_visible(self) -> None:
        """visible negativo devuelve offset 0 (guardia añadida)."""
        self.assertEqual(compute_scroll(5, 10, -2), 0)

    def test_scroll_zero_for_selected_at_start(self) -> None:
        """Seleccionado en 0 con lista grande → offset 0."""
        self.assertEqual(compute_scroll(0, 100, 10), 0)


# ===========================================================================
# TestBuildStatusBar
# ===========================================================================

class TestBuildStatusBar(unittest.TestCase):
    """Verifica la construcción del texto de la barra de atajos."""

    def test_no_device_shows_tab_and_quit(self) -> None:
        """Sin dispositivo, la barra incluye [Tab] y [q]."""
        text = build_status_bar(None, None, 80)
        self.assertIn("[Tab]", text)
        self.assertIn("[q]", text)

    def test_normal_mode_with_list_focus_shows_enter_actions(self) -> None:
        """Con foco en lista y modo Normal, la barra muestra [Enter] (navegacion)."""
        text = build_status_bar(DeviceMode.NORMAL, None, 80, focus="list")
        self.assertIn("[Enter]", text)

    def test_recovery_mode_with_list_focus_shows_enter_actions(self) -> None:
        """Con foco en lista y modo Recovery, la barra muestra [Enter] (navegacion)."""
        text = build_status_bar(DeviceMode.RECOVERY, None, 80, focus="list")
        self.assertIn("[Enter]", text)

    def test_dfu_mode_with_list_focus_shows_enter_actions(self) -> None:
        """Con foco en lista y modo DFU, la barra muestra [Enter] (navegacion)."""
        text = build_status_bar(DeviceMode.DFU, None, 80, focus="list")
        self.assertIn("[Enter]", text)

    def test_normal_mode_with_detail_focus_shows_legacy_bar(self) -> None:
        """Con foco en panel detalle (no acciones), la barra muestra [e] enter recovery."""
        text = build_status_bar(
            DeviceMode.NORMAL, None, 80,
            focus="detail", active_tab="detail",
        )
        self.assertIn("[e]", text)

    def test_recovery_mode_with_detail_focus_shows_legacy_bar(self) -> None:
        """Con foco en panel detalle (no acciones), la barra muestra [x]."""
        text = build_status_bar(
            DeviceMode.RECOVERY, None, 80,
            focus="detail", active_tab="detail",
        )
        self.assertIn("[x]", text)

    def test_actions_tab_focus_shows_execute_hint(self) -> None:
        """Con foco en la pestana acciones, la barra muestra [Enter] ejecutar."""
        text = build_status_bar(
            DeviceMode.NORMAL, None, 80,
            focus="detail", active_tab="actions",
        )
        self.assertIn("[Enter]", text)

    def test_operation_active_hides_device_actions(self) -> None:
        """Durante una operación, [e] no aparece en la barra."""
        text = build_status_bar(DeviceMode.NORMAL, None, 80, operation_active=True)
        self.assertNotIn("[e]", text)

    def test_operation_active_shows_in_progress(self) -> None:
        """Durante una operación, la barra indica que hay algo en curso."""
        text = build_status_bar(DeviceMode.NORMAL, None, 80, operation_active=True)
        self.assertIn("progreso", text)

    def test_zero_width_returns_empty(self) -> None:
        """Ancho 0 devuelve cadena vacía sin lanzar."""
        text = build_status_bar(None, None, 0)
        self.assertEqual(text, "")

    def test_result_does_not_exceed_width(self) -> None:
        """La barra nunca supera el ancho dado."""
        for width in (10, 40, 80, 120):
            text = build_status_bar(DeviceMode.NORMAL, None, width)
            self.assertLessEqual(
                len(text), width,
                f"Barra de {len(text)} chars supera el ancho de {width}",
            )

    def test_unknown_mode_no_enter_no_exit(self) -> None:
        """El modo Unknown no muestra [e] ni [x]."""
        text = build_status_bar(DeviceMode.UNKNOWN, None, 80)
        self.assertNotIn("[e]", text)
        self.assertNotIn("[x]", text)


# ===========================================================================
# TestTuiAppApplyEnrichmentCache
# ===========================================================================

class TestTuiAppApplyEnrichmentCache(unittest.TestCase):
    """Verifica el helper _apply_enrichment_cache directamente."""

    def test_cached_device_gets_enriched_values(self) -> None:
        """Un device cuyo UDID está en caché recibe product_type/product_name."""
        device = _make_device(udid="cached-001")
        app = _make_app()
        # El cache ahora es una 3-tupla: (product_type, product_name, paired).
        app._enriched_cache["cached-001"] = ("iPhone15,2", "iPhone 15 Pro", None)

        result = app._apply_enrichment_cache([device])

        self.assertEqual(result[0].product_type, "iPhone15,2")
        self.assertEqual(result[0].product_name, "iPhone 15 Pro")
        self.assertIsNone(result[0].paired)

    def test_uncached_device_unchanged(self) -> None:
        """Un device sin UDID en caché no se modifica."""
        device = _make_device(udid="not-in-cache")
        app = _make_app()

        result = app._apply_enrichment_cache([device])

        self.assertIsNone(result[0].product_type)
        self.assertIsNone(result[0].product_name)

    def test_none_udid_device_unchanged(self) -> None:
        """Un device con udid=None no se toca (no puede estar en caché)."""
        device = _make_device(mode=DeviceMode.DFU, udid=None)
        app = _make_app()

        result = app._apply_enrichment_cache([device])

        self.assertIsNone(result[0].udid)
        self.assertIsNone(result[0].product_type)


# ===========================================================================
# TestFocusAttributeLogic
# ===========================================================================

class TestFocusAttributeLogic(unittest.TestCase):
    """Verifica la lógica de selección de atributo de foco (sin abrir curses).

    Las funciones auxiliares _header_attr, _item_attr_for y _tab_attr no
    abren ninguna ventana curses; usan únicamente las constantes A_BOLD,
    A_DIM, etc. disponibles al importar el módulo. Se prueba exclusivamente
    el camino monocromo (colors_available() == False por defecto en tests).
    """

    # ------------------------------------------------------------------
    # Importaciones diferidas para no contaminar el módulo si curses falla
    # ------------------------------------------------------------------

    @classmethod
    def setUpClass(cls) -> None:
        """Importa los helpers de foco una sola vez para todos los tests."""
        import curses as _curses
        from pulseboot.presentation.tui.screens.device_list import (
            _header_attr,
            _item_attr_for,
        )
        from pulseboot.presentation.tui.screens.device_detail import _tab_attr

        cls._curses = _curses
        cls._header_attr = staticmethod(_header_attr)
        cls._item_attr_for = staticmethod(_item_attr_for)
        cls._tab_attr = staticmethod(_tab_attr)

    # ------------------------------------------------------------------
    # _header_attr (monocromo)
    # ------------------------------------------------------------------

    def test_header_focused_mono_is_bold_reverse(self) -> None:
        """En monocromo, el encabezado enfocado devuelve A_BOLD | A_REVERSE."""
        attr = self._header_attr(focused=True)
        expected = self._curses.A_BOLD | self._curses.A_REVERSE
        self.assertEqual(attr, expected)

    def test_header_not_focused_mono_is_dim(self) -> None:
        """En monocromo, el encabezado sin foco devuelve A_DIM."""
        attr = self._header_attr(focused=False)
        self.assertEqual(attr, self._curses.A_DIM)

    # ------------------------------------------------------------------
    # _item_attr_for (monocromo)
    # ------------------------------------------------------------------

    def test_item_selected_focused_is_mode_reverse(self) -> None:
        """Seleccionado + panel enfocado → mode_attr | A_REVERSE."""
        mode_attr = 0
        attr = self._item_attr_for(is_selected=True, list_focused=True, mode_attr=mode_attr)
        self.assertEqual(attr, mode_attr | self._curses.A_REVERSE)

    def test_item_selected_not_focused_is_mode_bold(self) -> None:
        """Seleccionado + panel NO enfocado → mode_attr | A_BOLD."""
        mode_attr = 0
        attr = self._item_attr_for(is_selected=True, list_focused=False, mode_attr=mode_attr)
        self.assertEqual(attr, mode_attr | self._curses.A_BOLD)

    def test_item_not_selected_focused_is_mode_attr(self) -> None:
        """No seleccionado + panel enfocado → mode_attr (sin modificar)."""
        mode_attr = 0
        attr = self._item_attr_for(is_selected=False, list_focused=True, mode_attr=mode_attr)
        self.assertEqual(attr, mode_attr)

    def test_item_not_selected_not_focused_is_mode_dim(self) -> None:
        """No seleccionado + panel NO enfocado → mode_attr | A_DIM."""
        mode_attr = 0
        attr = self._item_attr_for(is_selected=False, list_focused=False, mode_attr=mode_attr)
        self.assertEqual(attr, mode_attr | self._curses.A_DIM)

    def test_item_attrs_differ_between_focused_and_not_focused(self) -> None:
        """Los atributos del mismo estado (seleccionado) difieren según el foco."""
        mode_attr = 0
        focused = self._item_attr_for(True, True, mode_attr)
        not_focused = self._item_attr_for(True, False, mode_attr)
        self.assertNotEqual(focused, not_focused)

    # ------------------------------------------------------------------
    # _tab_attr (monocromo)
    # ------------------------------------------------------------------

    def test_tab_active_focused_mono_is_reverse(self) -> None:
        """En monocromo, pestaña activa + panel enfocado → A_REVERSE."""
        attr = self._tab_attr(is_active=True, focused=True)
        self.assertEqual(attr, self._curses.A_REVERSE)

    def test_tab_active_not_focused_is_bold(self) -> None:
        """Pestaña activa + panel NO enfocado → A_BOLD."""
        attr = self._tab_attr(is_active=True, focused=False)
        self.assertEqual(attr, self._curses.A_BOLD)

    def test_tab_inactive_focused_is_normal(self) -> None:
        """Pestaña inactiva + panel enfocado → A_NORMAL."""
        attr = self._tab_attr(is_active=False, focused=True)
        self.assertEqual(attr, self._curses.A_NORMAL)

    def test_tab_inactive_not_focused_is_dim(self) -> None:
        """Pestaña inactiva + panel NO enfocado → A_DIM."""
        attr = self._tab_attr(is_active=False, focused=False)
        self.assertEqual(attr, self._curses.A_DIM)

    def test_tab_attrs_differ_across_all_four_states(self) -> None:
        """Los cuatro estados de pestaña producen atributos distintos."""
        a1 = self._tab_attr(True, True)    # activa+enfocada
        a2 = self._tab_attr(True, False)   # activa+no enfocada
        a3 = self._tab_attr(False, True)   # inactiva+enfocada
        a4 = self._tab_attr(False, False)  # inactiva+no enfocada
        self.assertEqual(len({a1, a2, a3, a4}), 4, "Los cuatro atributos deben ser distintos")


# ===========================================================================
# TestTuiAppForgetExclusion
# ===========================================================================

class TestTuiAppForgetExclusion(unittest.TestCase):
    """Verifica que los dispositivos olvidados no reaparezcan en el auto-refresco."""

    def test_forgotten_device_not_shown_in_next_poll(self) -> None:
        """Tras olvidar, el dispositivo no reaparece en el siguiente poll."""
        device = _make_device(udid="excl-001", location_id=1)
        detect_uc = _FakeDetectUC([device])
        forget_uc = _FakeForgetUC(result=OperationResult(success=True, message_key="forget.ok"))
        app = _make_app(detect_uc=detect_uc, forget_uc=forget_uc)
        app._auto_refresh()
        self.assertEqual(len(app._devices), 1)

        # El usuario olvida el dispositivo.
        app._do_forget(device, None, {})
        self.assertIn("excl-001", app._excluded_set)

        # El siguiente poll sigue detectando el dispositivo, pero no lo muestra.
        app._auto_refresh()
        self.assertEqual(len(app._devices), 0)

    def test_r_key_clears_excluded_set_and_reshows_device(self) -> None:
        """[r] limpia el conjunto de excluidos y vuelve a mostrar el dispositivo."""
        device = _make_device(udid="excl-002", location_id=2)
        detect_uc = _FakeDetectUC([device])
        forget_uc = _FakeForgetUC(result=OperationResult(success=True, message_key="forget.ok"))
        app = _make_app(detect_uc=detect_uc, forget_uc=forget_uc)
        app._auto_refresh()

        app._do_forget(device, None, {})
        self.assertEqual(len(app._devices), 0)

        # [r] debe limpiar excluidos y volver a mostrar el dispositivo.
        app._handle_key(ord("r"), None, {})
        self.assertEqual(len(app._excluded_set), 0)
        self.assertEqual(len(app._devices), 1)

    def test_device_removed_from_excluded_when_physically_disconnected(self) -> None:
        """Si el dispositivo se desconecta físicamente, su clave sale del conjunto."""
        device = _make_device(udid="excl-003", location_id=3)
        detect_uc = _FakeDetectUC([device])
        forget_uc = _FakeForgetUC(result=OperationResult(success=True, message_key="forget.ok"))
        app = _make_app(detect_uc=detect_uc, forget_uc=forget_uc)
        app._auto_refresh()

        app._do_forget(device, None, {})
        self.assertIn("excl-003", app._excluded_set)

        # El dispositivo se desconecta físicamente (ya no aparece en la detección).
        detect_uc._result = DetectionResult(
            devices=[],
            sources=[SourceStatus("usbmux", True), SourceStatus("iokit", True)],
        )
        app._auto_refresh()
        # La clave debe salir del conjunto al dejar de ser detectada.
        self.assertNotIn("excl-003", app._excluded_set)

    def test_r_clears_enrichment_and_diagnostics_cache(self) -> None:
        """[r] invalida _enriched_cache y _diagnostics_cache."""
        app = _make_app()
        app._enriched_cache["some-udid"] = ("iPhone15,2", "iPhone 15 Pro", True)
        app._diagnostics_cache["some-udid"] = None

        app._handle_key(ord("r"), None, {})

        self.assertEqual(len(app._enriched_cache), 0)
        self.assertEqual(len(app._diagnostics_cache), 0)


# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    unittest.main()
