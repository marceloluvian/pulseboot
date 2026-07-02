# -*- coding: utf-8 -*-
"""Tests for device_actions.py: pure logic and TuiApp integration.

Covers:
  - build_actions per DeviceMode (labels, enabled, resets, best_effort, accel)
  - first_enabled_index / next_enabled_index navigation helpers
  - Enter key in list focus -> actions tab transition
  - Esc in detail panel -> returns focus to list
  - Up/Down keys navigate _action_idx in the actions tab
  - _dispatch_action mapping (guide, diagnose, forget, refresh, enter/exit dialogs)
  - Confirmations for reset operations open dialog with button_focus=0 (Cancelar)

No curses terminal is required. All tests run headless via fakes and a
_MockStdscr that no-ops every curses call.
"""
from __future__ import annotations

import curses
import dataclasses
import unittest
from typing import Any, Optional

from pulseboot.presentation.tui.screens.device_actions import (
    Action,
    build_actions,
    first_enabled_index,
    next_enabled_index,
)
from pulseboot.presentation.tui.app import TuiApp, _compute_layout
from pulseboot.domain.entities import (
    DetectionResult,
    PhysicalDevice,
    SourceStatus,
)
from pulseboot.domain.enums import DeviceMode, DfuVariant, DfuModelGroup
from pulseboot.application.results import OperationResult


# ---------------------------------------------------------------------------
# Minimal fakes (signatures match what TuiApp actually calls)
# ---------------------------------------------------------------------------

class _FakeDetectUC:
    def __init__(self, devices: list, sources: Optional[list] = None) -> None:
        self._result = DetectionResult(
            devices=list(devices),
            sources=sources or [
                SourceStatus("usbmux", True),
                SourceStatus("iokit", True),
            ],
        )
        self.execute_count: int = 0

    def execute(self) -> DetectionResult:
        self.execute_count += 1
        return self._result


class _FakeEnterUC:
    """EnterRecoveryUseCase fake: records the call, no side effects."""

    def __init__(self) -> None:
        self.execute_count: int = 0

    def execute(self, udid: Optional[str] = None) -> None:
        self.execute_count += 1


class _FakeExitUC:
    """ExitRecoveryUseCase fake: always returns success."""

    _DEFAULT = OperationResult(success=True, message_key="exit.recovery_ok")

    def __init__(self) -> None:
        self.execute_count: int = 0

    def execute(self, device: Any) -> OperationResult:
        self.execute_count += 1
        return self._DEFAULT


class _FakeGuideUC:
    """GuideDfuUseCase fake: returns a fixed model group."""

    def execute(self, product_name: Optional[str]) -> DfuModelGroup:
        return DfuModelGroup.IPHONE_8_AND_LATER


class _FakeForgetUC:
    """ForgetDeviceUseCase fake: accepts location_id, records the call."""

    _DEFAULT = OperationResult(success=True, message_key="forget.ok")

    def __init__(self) -> None:
        self.execute_count: int = 0

    def execute(self, location_id: Optional[int]) -> OperationResult:
        self.execute_count += 1
        return self._DEFAULT


class _FakeDescribeUC:
    """DescribeDeviceUseCase fake: returns the device enriched with no extra data."""

    def execute(self, device: PhysicalDevice) -> PhysicalDevice:
        return dataclasses.replace(device, product_type=None, product_name=None)


class _FakeCopyUdidUC:
    """CopyUdidUseCase fake: records the device and returns a fixed result."""

    def __init__(self, result: bool = True) -> None:
        self.execute_count: int = 0
        self.last_device: Optional[PhysicalDevice] = None
        self._result = result

    def execute(self, device: Optional[PhysicalDevice]) -> bool:
        self.execute_count += 1
        self.last_device = device
        return self._result


class _MockStdscr:
    """Minimal curses.window double: all calls are no-ops."""

    def erase(self) -> None:
        pass

    def refresh(self) -> None:
        pass

    def getmaxyx(self) -> tuple:
        return (24, 80)

    def addstr(self, *args: Any, **kwargs: Any) -> None:
        pass

    def move(self, *args: Any) -> None:
        pass

    def clrtoeol(self) -> None:
        pass


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_app(**kwargs: Any) -> TuiApp:
    return TuiApp(
        detect_uc=kwargs.get("detect_uc", _FakeDetectUC([])),
        describe_uc=kwargs.get("describe_uc", _FakeDescribeUC()),
        enter_uc=kwargs.get("enter_uc", _FakeEnterUC()),
        exit_uc=kwargs.get("exit_uc", _FakeExitUC()),
        guide_uc=kwargs.get("guide_uc", _FakeGuideUC()),
        forget_uc=kwargs.get("forget_uc", _FakeForgetUC()),
        copy_udid_uc=kwargs.get("copy_udid_uc", None),
    )


def _make_device(
    mode: DeviceMode = DeviceMode.NORMAL,
    udid: str = "test-udid-001",
    **kwargs: Any,
) -> PhysicalDevice:
    return PhysicalDevice(
        udid=udid,
        mode=mode,
        dfu_variant=kwargs.get("dfu_variant", None),
        product_id=kwargs.get("product_id", 0x12A8),
        location_id=kwargs.get("location_id", 1234),
        device_id=kwargs.get("device_id", 1),
        connection_type="USB",
        source="usbmux",
        raw_connections=[],
    )


def _test_layout() -> dict:
    return _compute_layout(24, 80)


# ===========================================================================
# TestBuildActions — per-mode action lists
# ===========================================================================

class TestBuildActionsNoDevice(unittest.TestCase):
    """build_actions returns only [refresh] when has_device=False."""

    def setUp(self) -> None:
        self.actions = build_actions(
            mode=None,
            dfu_variant=None,
            has_device=False,
            diagnose_available=True,
        )

    def test_single_action_refresh(self) -> None:
        ids = [a.id for a in self.actions]
        self.assertEqual(ids, ["refresh"])

    def test_refresh_is_enabled(self) -> None:
        self.assertTrue(self.actions[0].enabled)

    def test_refresh_accel_is_r(self) -> None:
        self.assertEqual(self.actions[0].accel, "r")


class TestBuildActionsNormal(unittest.TestCase):
    """build_actions in NORMAL mode."""

    def setUp(self) -> None:
        self.actions_with_diag = build_actions(
            mode=DeviceMode.NORMAL,
            dfu_variant=None,
            has_device=True,
            diagnose_available=True,
        )
        self.actions_no_diag = build_actions(
            mode=DeviceMode.NORMAL,
            dfu_variant=None,
            has_device=True,
            diagnose_available=False,
        )

    def _by_id(self, actions, action_id: str) -> Action:
        return next(a for a in actions if a.id == action_id)

    def test_action_order(self) -> None:
        ids = [a.id for a in self.actions_with_diag]
        self.assertEqual(
            ids,
            ["enter_recovery", "guide", "diagnose", "copy_udid", "forget", "refresh"],
        )

    def test_enter_recovery_resets_and_no_be(self) -> None:
        a = self._by_id(self.actions_with_diag, "enter_recovery")
        self.assertTrue(a.enabled)
        self.assertTrue(a.resets)
        self.assertFalse(a.best_effort)
        self.assertEqual(a.accel, "e")

    def test_diagnose_enabled_when_available(self) -> None:
        a = self._by_id(self.actions_with_diag, "diagnose")
        self.assertTrue(a.enabled)

    def test_diagnose_disabled_when_not_available(self) -> None:
        a = self._by_id(self.actions_no_diag, "diagnose")
        self.assertFalse(a.enabled)

    def test_guide_accel_is_d(self) -> None:
        a = self._by_id(self.actions_with_diag, "guide")
        self.assertEqual(a.accel, "d")
        self.assertFalse(a.resets)
        self.assertFalse(a.best_effort)

    def test_forget_accel_is_o(self) -> None:
        a = self._by_id(self.actions_with_diag, "forget")
        self.assertEqual(a.accel, "o")

    def test_refresh_accel_is_r(self) -> None:
        a = self._by_id(self.actions_with_diag, "refresh")
        self.assertEqual(a.accel, "r")


class TestBuildActionsRecovery(unittest.TestCase):
    """build_actions in RECOVERY mode."""

    def setUp(self) -> None:
        self.actions = build_actions(
            mode=DeviceMode.RECOVERY,
            dfu_variant=None,
            has_device=True,
            diagnose_available=True,
        )

    def _by_id(self, action_id: str) -> Action:
        return next(a for a in self.actions if a.id == action_id)

    def test_action_order(self) -> None:
        ids = [a.id for a in self.actions]
        self.assertEqual(
            ids,
            ["exit_recovery", "guide", "diagnose", "copy_udid", "forget", "refresh"],
        )

    def test_exit_recovery_is_best_effort_and_resets(self) -> None:
        a = self._by_id("exit_recovery")
        self.assertTrue(a.enabled)
        self.assertTrue(a.resets)
        self.assertTrue(a.best_effort)
        self.assertEqual(a.accel, "x")

    def test_diagnose_disabled_in_recovery(self) -> None:
        a = self._by_id("diagnose")
        self.assertFalse(a.enabled)


class TestBuildActionsDfu(unittest.TestCase):
    """build_actions in DFU mode."""

    def setUp(self) -> None:
        self.actions = build_actions(
            mode=DeviceMode.DFU,
            dfu_variant=DfuVariant.DFU,
            has_device=True,
            diagnose_available=False,
        )

    def _by_id(self, action_id: str) -> Action:
        return next(a for a in self.actions if a.id == action_id)

    def test_action_order(self) -> None:
        ids = [a.id for a in self.actions]
        self.assertEqual(
            ids,
            ["exit_dfu", "guide", "diagnose", "copy_udid", "forget", "refresh"],
        )

    def test_exit_dfu_is_best_effort_and_resets(self) -> None:
        a = self._by_id("exit_dfu")
        self.assertTrue(a.enabled)
        self.assertTrue(a.resets)
        self.assertTrue(a.best_effort)
        self.assertEqual(a.accel, "x")

    def test_diagnose_disabled_in_dfu(self) -> None:
        a = self._by_id("diagnose")
        self.assertFalse(a.enabled)


class TestBuildActionsUnknown(unittest.TestCase):
    """build_actions in UNKNOWN mode omits enter/exit/diagnose."""

    def setUp(self) -> None:
        self.actions = build_actions(
            mode=DeviceMode.UNKNOWN,
            dfu_variant=None,
            has_device=True,
            diagnose_available=True,
            has_udid=True,
            copy_available=True,
        )

    def test_action_order(self) -> None:
        ids = [a.id for a in self.actions]
        self.assertEqual(ids, ["guide", "copy_udid", "forget", "refresh"])

    def test_all_actions_enabled(self) -> None:
        for a in self.actions:
            self.assertTrue(a.enabled, msg=f"Accion '{a.id}' debe estar habilitada en UNKNOWN.")


class TestBuildActionsCopyUdid(unittest.TestCase):
    """copy_udid: presente en todos los modos; habilitada solo con UDID + UC."""

    _MODES = (
        DeviceMode.NORMAL,
        DeviceMode.RECOVERY,
        DeviceMode.DFU,
        DeviceMode.UNKNOWN,
    )

    def _build(self, mode: DeviceMode, has_udid: bool, copy_available: bool) -> list:
        return build_actions(
            mode=mode,
            dfu_variant=DfuVariant.DFU if mode == DeviceMode.DFU else None,
            has_device=True,
            diagnose_available=True,
            has_udid=has_udid,
            copy_available=copy_available,
        )

    def _copy_action(self, actions: list) -> Action:
        return next(a for a in actions if a.id == "copy_udid")

    def test_present_in_all_modes(self) -> None:
        for mode in self._MODES:
            with self.subTest(mode=mode):
                actions = self._build(mode, has_udid=True, copy_available=True)
                self.assertIn("copy_udid", [a.id for a in actions])

    def test_enabled_when_udid_and_uc_available(self) -> None:
        for mode in self._MODES:
            with self.subTest(mode=mode):
                a = self._copy_action(self._build(mode, True, True))
                self.assertTrue(a.enabled)

    def test_disabled_when_udid_is_none(self) -> None:
        for mode in self._MODES:
            with self.subTest(mode=mode):
                a = self._copy_action(self._build(mode, False, True))
                self.assertFalse(a.enabled)

    def test_disabled_when_uc_not_wired(self) -> None:
        a = self._copy_action(self._build(DeviceMode.NORMAL, True, False))
        self.assertFalse(a.enabled)

    def test_absent_without_device(self) -> None:
        actions = build_actions(
            mode=None,
            dfu_variant=None,
            has_device=False,
            diagnose_available=False,
            has_udid=False,
            copy_available=True,
        )
        self.assertNotIn("copy_udid", [a.id for a in actions])

    def test_does_not_reset_and_not_best_effort(self) -> None:
        a = self._copy_action(self._build(DeviceMode.NORMAL, True, True))
        self.assertFalse(a.resets)
        self.assertFalse(a.best_effort)
        self.assertEqual(a.accel, "c")
        self.assertEqual(a.label_key, "tui.actions.copy_udid")


# ===========================================================================
# TestFirstEnabledIndex
# ===========================================================================

class TestFirstEnabledIndex(unittest.TestCase):
    """first_enabled_index returns the index of the first enabled Action."""

    def _make_action(self, action_id: str, enabled: bool) -> Action:
        return Action(id=action_id, label_key="", enabled=enabled,
                      resets=False, best_effort=False, accel="")

    def test_empty_list_returns_zero(self) -> None:
        self.assertEqual(first_enabled_index([]), 0)

    def test_all_enabled_returns_zero(self) -> None:
        actions = [self._make_action("a", True), self._make_action("b", True)]
        self.assertEqual(first_enabled_index(actions), 0)

    def test_first_disabled_returns_second(self) -> None:
        actions = [self._make_action("a", False), self._make_action("b", True)]
        self.assertEqual(first_enabled_index(actions), 1)

    def test_all_disabled_falls_back_to_zero(self) -> None:
        actions = [self._make_action("a", False), self._make_action("b", False)]
        self.assertEqual(first_enabled_index(actions), 0)

    def test_only_last_enabled(self) -> None:
        actions = [
            self._make_action("a", False),
            self._make_action("b", False),
            self._make_action("c", True),
        ]
        self.assertEqual(first_enabled_index(actions), 2)


# ===========================================================================
# TestNextEnabledIndex
# ===========================================================================

class TestNextEnabledIndex(unittest.TestCase):
    """next_enabled_index navigates forward/backward, skipping disabled rows."""

    def _action(self, action_id: str, enabled: bool) -> Action:
        return Action(id=action_id, label_key="", enabled=enabled,
                      resets=False, best_effort=False, accel="")

    def _all_enabled(self, count: int) -> list:
        return [self._action(str(i), True) for i in range(count)]

    def _with_disabled_at(self, count: int, disabled_indices: list) -> list:
        return [
            self._action(str(i), i not in disabled_indices)
            for i in range(count)
        ]

    def test_empty_returns_zero(self) -> None:
        self.assertEqual(next_enabled_index([], 0, 1), 0)

    def test_move_down_all_enabled(self) -> None:
        actions = self._all_enabled(3)
        self.assertEqual(next_enabled_index(actions, 0, 1), 1)
        self.assertEqual(next_enabled_index(actions, 1, 1), 2)

    def test_move_up_all_enabled(self) -> None:
        actions = self._all_enabled(3)
        self.assertEqual(next_enabled_index(actions, 2, -1), 1)
        self.assertEqual(next_enabled_index(actions, 1, -1), 0)

    def test_wraparound_down(self) -> None:
        actions = self._all_enabled(3)
        self.assertEqual(next_enabled_index(actions, 2, 1), 0)

    def test_wraparound_up(self) -> None:
        actions = self._all_enabled(3)
        self.assertEqual(next_enabled_index(actions, 0, -1), 2)

    def test_skip_disabled_moving_down(self) -> None:
        # indices: 0=enabled, 1=disabled, 2=enabled
        actions = self._with_disabled_at(3, [1])
        self.assertEqual(next_enabled_index(actions, 0, 1), 2)

    def test_skip_disabled_moving_up(self) -> None:
        # indices: 0=enabled, 1=disabled, 2=enabled
        actions = self._with_disabled_at(3, [1])
        self.assertEqual(next_enabled_index(actions, 2, -1), 0)

    def test_all_disabled_keeps_position(self) -> None:
        actions = [self._action("a", False), self._action("b", False)]
        self.assertEqual(next_enabled_index(actions, 0, 1), 0)
        self.assertEqual(next_enabled_index(actions, 0, -1), 0)


# ===========================================================================
# TestEnterKeyNavigation — Enter/Esc key state transitions in TuiApp
# ===========================================================================

class TestEnterKeyNavigation(unittest.TestCase):
    """Verifies Enter (list->actions) and Esc (detail->list) key transitions."""

    def test_enter_with_no_device_does_not_change_focus(self) -> None:
        """[Enter] in list with no device: focus stays in list."""
        app = _make_app()
        app._focus = "list"
        app._handle_key(ord("\n"), None, {})
        self.assertEqual(app._focus, "list")

    def test_enter_with_device_switches_to_detail_and_actions(self) -> None:
        """[Enter] in list with a selected device -> focus=detail, tab=actions."""
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        app._focus = "list"
        app._active_tab = "detail"   # start on a different tab to confirm reset

        app._handle_key(ord("\n"), None, {})

        self.assertEqual(app._focus, "detail")
        self.assertEqual(app._active_tab, "actions")

    def test_enter_sets_action_idx_to_first_enabled(self) -> None:
        """[Enter] from list sets _action_idx to the first enabled action."""
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        app._focus = "list"
        app._action_idx = 99   # garbage value before transition

        app._handle_key(ord("\n"), None, {})

        # For NORMAL mode with diagnose_available=False (no diagnose_uc wired),
        # first enabled is 0 (enter_recovery).
        self.assertEqual(app._action_idx, 0)

    def test_carriage_return_also_triggers_navigation(self) -> None:
        """[CR] is treated the same as [LF] for Enter."""
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        app._focus = "list"

        app._handle_key(ord("\r"), None, {})

        self.assertEqual(app._focus, "detail")
        self.assertEqual(app._active_tab, "actions")

    def test_esc_in_detail_returns_focus_to_list(self) -> None:
        """[Esc] in detail panel -> focus returns to list."""
        app = _make_app()
        app._focus = "detail"
        app._handle_key(27, None, {})
        self.assertEqual(app._focus, "list")

    def test_esc_in_list_keeps_focus(self) -> None:
        """[Esc] in list panel does not change focus."""
        app = _make_app()
        app._focus = "list"
        app._handle_key(27, None, {})
        self.assertEqual(app._focus, "list")


# ===========================================================================
# TestActionsTabNavigation — Up/Down move _action_idx
# ===========================================================================

class TestActionsTabNavigation(unittest.TestCase):
    """Up/Down keys navigate _action_idx only when focus=detail, tab=actions."""

    def _app_with_normal_device(self) -> TuiApp:
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        app._focus = "detail"
        app._active_tab = "actions"
        app._action_idx = 0
        return app

    def test_down_arrow_increments_action_idx(self) -> None:
        """[Down] moves highlight to the next enabled action."""
        app = self._app_with_normal_device()
        initial = app._action_idx
        app._handle_key(curses.KEY_DOWN, None, {})
        self.assertGreater(app._action_idx, initial)

    def test_up_arrow_decrements_with_wraparound(self) -> None:
        """[Up] from index 0 wraps to the last enabled action."""
        app = self._app_with_normal_device()
        app._action_idx = 0
        app._handle_key(curses.KEY_UP, None, {})
        # Wrap up from 0 in a 5-action NORMAL list -> should land on a positive index.
        self.assertGreater(app._action_idx, 0)

    def test_j_key_acts_as_down(self) -> None:
        """[j] behaves like [Down] in the actions tab."""
        app = self._app_with_normal_device()
        before = app._action_idx
        app._handle_key(ord("j"), None, {})
        self.assertGreater(app._action_idx, before)

    def test_k_key_acts_as_up(self) -> None:
        """[k] behaves like [Up] in the actions tab."""
        app = self._app_with_normal_device()
        app._action_idx = 0
        app._handle_key(ord("k"), None, {})
        self.assertGreater(app._action_idx, 0)

    def test_navigation_ignored_when_focus_is_list(self) -> None:
        """Up/Down in list focus navigates device selection, not action_idx."""
        device = _make_device(mode=DeviceMode.NORMAL)
        second = _make_device(udid="test-udid-002", location_id=5678)
        app = _make_app()
        app._devices = [device, second]
        app._selected_idx = 0
        app._focus = "list"
        app._action_idx = 0

        # Pressing DOWN moves the device selection; _action_idx must stay at 0.
        # Inject the device into the enriched cache so _enrich_selected has
        # no missing product_type to look up.
        app._enriched_cache["test-udid-002"] = second
        app._handle_key(curses.KEY_DOWN, None, {})

        # action_idx should not change; device selection moves instead.
        self.assertEqual(app._action_idx, 0)


# ===========================================================================
# TestDispatchAction — mapping action IDs to handlers
# ===========================================================================

class TestDispatchActionNavigation(unittest.TestCase):
    """guide and diagnose dispatch -> change active tab without touching infra."""

    def _app_with_device(self, mode: DeviceMode = DeviceMode.NORMAL) -> TuiApp:
        device = _make_device(mode=mode)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        return app

    def test_dispatch_guide_switches_to_guide_tab(self) -> None:
        app = self._app_with_device()
        layout = _test_layout()
        app._dispatch_action("guide", None, layout)
        self.assertEqual(app._active_tab, "guide")
        self.assertEqual(app._focus, "detail")

    def test_dispatch_diagnose_switches_to_diagnose_tab(self) -> None:
        app = self._app_with_device()
        layout = _test_layout()
        app._dispatch_action("diagnose", None, layout)
        self.assertEqual(app._active_tab, "diagnose")
        self.assertEqual(app._focus, "detail")

    def test_dispatch_refresh_calls_detect(self) -> None:
        detect_uc = _FakeDetectUC([_make_device()])
        app = _make_app(detect_uc=detect_uc)
        app._devices = [_make_device()]
        app._selected_idx = 0
        layout = _test_layout()
        app._dispatch_action("refresh", None, layout)
        self.assertGreaterEqual(detect_uc.execute_count, 1)

    def test_dispatch_forget_calls_forget_uc(self) -> None:
        forget_uc = _FakeForgetUC()
        device = _make_device()
        app = _make_app(forget_uc=forget_uc)
        app._devices = [device]
        app._selected_idx = 0
        layout = _test_layout()
        app._dispatch_action("forget", None, layout)
        self.assertEqual(forget_uc.execute_count, 1)


class TestDispatchActionConfirmations(unittest.TestCase):
    """enter_recovery and exit_recovery/exit_dfu dispatch -> dialog with button_focus=0."""

    def test_dispatch_enter_recovery_opens_dialog_on_cancel(self) -> None:
        """Dispatching enter_recovery with a NORMAL device opens a confirmation dialog
        with the default focus on the Cancel button (index 0)."""
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        layout = _test_layout()

        app._dispatch_action("enter_recovery", _MockStdscr(), layout)

        self.assertIsNotNone(app._dialog)
        self.assertEqual(
            app._dialog["button_focus"],
            0,
            "El foco del dialogo debe quedar en Cancelar (indice 0).",
        )

    def test_dispatch_exit_recovery_opens_dialog_on_cancel(self) -> None:
        """Dispatching exit_recovery with a RECOVERY device opens a confirmation dialog
        with the default focus on the Cancel button."""
        device = _make_device(mode=DeviceMode.RECOVERY)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        layout = _test_layout()

        app._dispatch_action("exit_recovery", _MockStdscr(), layout)

        self.assertIsNotNone(app._dialog)
        self.assertEqual(app._dialog["button_focus"], 0)

    def test_dispatch_exit_dfu_opens_dialog_on_cancel(self) -> None:
        """Dispatching exit_dfu with a DFU device opens a confirmation dialog
        with the default focus on the Cancel button."""
        device = _make_device(mode=DeviceMode.DFU)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        layout = _test_layout()

        app._dispatch_action("exit_dfu", _MockStdscr(), layout)

        self.assertIsNotNone(app._dialog)
        self.assertEqual(app._dialog["button_focus"], 0)

    def test_dispatch_enter_recovery_noop_on_recovery_device(self) -> None:
        """enter_recovery does nothing when the device is already in Recovery."""
        device = _make_device(mode=DeviceMode.RECOVERY)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        layout = _test_layout()

        app._dispatch_action("enter_recovery", None, layout)

        self.assertIsNone(app._dialog)

    def test_dispatch_exit_recovery_noop_on_normal_device(self) -> None:
        """exit_recovery does nothing when the device is in Normal mode."""
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        layout = _test_layout()

        app._dispatch_action("exit_recovery", None, layout)

        self.assertIsNone(app._dialog)

    def test_dispatch_with_no_selected_device_does_not_crash(self) -> None:
        """All dispatch branches are safe when no device is selected."""
        app = _make_app()
        layout = _test_layout()
        for action_id in ("enter_recovery", "exit_recovery", "exit_dfu", "forget"):
            with self.subTest(action_id=action_id):
                app._dispatch_action(action_id, None, layout)
                # No exception; no dialog opened.
                self.assertIsNone(app._dialog)


# ===========================================================================
# TestEnterKeyDispatch — Enter key while on actions tab executes focused action
# ===========================================================================

class TestEnterKeyDispatch(unittest.TestCase):
    """Enter key in detail/actions focus dispatches the highlighted action."""

    def test_enter_on_guide_action_switches_tab(self) -> None:
        """When action_idx points to 'guide', Enter dispatches guide -> tab=guide."""
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        app._focus = "detail"
        app._active_tab = "actions"
        # NORMAL actions: [enter_recovery, guide, diagnose, forget, refresh]
        # Set action_idx to 1 (guide).
        app._action_idx = 1

        app._handle_key(ord("\n"), _MockStdscr(), _test_layout())

        self.assertEqual(app._active_tab, "guide")

    def test_enter_on_disabled_action_does_not_dispatch(self) -> None:
        """Enter on a disabled action (diagnose in NORMAL without UC) is a no-op."""
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app()  # diagnose_uc not wired -> diagnose disabled
        app._devices = [device]
        app._selected_idx = 0
        app._focus = "detail"
        app._active_tab = "actions"
        # NORMAL actions index 2 is diagnose (disabled when diagnose_uc=None).
        app._action_idx = 2
        original_tab = app._active_tab

        app._handle_key(ord("\n"), None, _test_layout())

        # Tab must not have changed since action was disabled.
        self.assertEqual(app._active_tab, original_tab)

    def test_enter_blocked_while_operation_active(self) -> None:
        """Enter in actions tab does nothing while _operation_active=True."""
        device = _make_device(mode=DeviceMode.NORMAL)
        app = _make_app()
        app._devices = [device]
        app._selected_idx = 0
        app._focus = "detail"
        app._active_tab = "actions"
        app._action_idx = 1   # guide
        app._operation_active = True

        app._handle_key(ord("\n"), None, _test_layout())

        # Active tab must remain "actions" (guide dispatch was blocked).
        self.assertEqual(app._active_tab, "actions")


# ===========================================================================
# TestDispatchCopyUdid — copy_udid dispatch and [c] accelerator
# ===========================================================================

class TestDispatchCopyUdid(unittest.TestCase):
    """copy_udid dispatch: llama al caso de uso y reporta en la linea de estado."""

    def _app_with_device(self, copy_uc: Any, udid: Optional[str] = "test-udid-001") -> TuiApp:
        device = _make_device(udid=udid)
        app = _make_app(copy_udid_uc=copy_uc)
        app._devices = [device]
        app._selected_idx = 0
        return app

    def test_dispatch_calls_use_case_with_selected_device(self) -> None:
        copy_uc = _FakeCopyUdidUC(result=True)
        app = self._app_with_device(copy_uc)

        app._dispatch_action("copy_udid", None, _test_layout())

        self.assertEqual(copy_uc.execute_count, 1)
        self.assertEqual(copy_uc.last_device.udid, "test-udid-001")

    def test_dispatch_success_sets_ok_status(self) -> None:
        from pulseboot.presentation.i18n.catalog import t
        copy_uc = _FakeCopyUdidUC(result=True)
        app = self._app_with_device(copy_uc)

        app._dispatch_action("copy_udid", None, _test_layout())

        self.assertEqual(app._status_msg, t("tui.status.udid_copied"))
        self.assertEqual(app._status_level, "ok")

    def test_dispatch_failure_sets_err_status(self) -> None:
        from pulseboot.presentation.i18n.catalog import t
        copy_uc = _FakeCopyUdidUC(result=False)
        app = self._app_with_device(copy_uc)

        app._dispatch_action("copy_udid", None, _test_layout())

        self.assertEqual(app._status_msg, t("tui.status.copy_failed"))
        self.assertEqual(app._status_level, "err")

    def test_dispatch_without_uc_does_not_crash(self) -> None:
        """Sin CopyUdidUseCase inyectado, el dispatch no truena ni abre dialogo."""
        app = self._app_with_device(copy_uc=None)
        app._copy_udid_uc = None

        app._dispatch_action("copy_udid", None, _test_layout())

        self.assertIsNone(app._dialog)

    def test_dispatch_without_device_does_not_call_uc(self) -> None:
        copy_uc = _FakeCopyUdidUC()
        app = _make_app(copy_udid_uc=copy_uc)

        app._dispatch_action("copy_udid", None, _test_layout())

        self.assertEqual(copy_uc.execute_count, 0)

    def test_c_key_triggers_copy(self) -> None:
        """[c] con dispositivo seleccionado ejecuta el caso de uso."""
        copy_uc = _FakeCopyUdidUC(result=True)
        app = self._app_with_device(copy_uc)

        app._handle_key(ord("c"), None, _test_layout())

        self.assertEqual(copy_uc.execute_count, 1)

    def test_c_key_without_uc_is_noop(self) -> None:
        """[c] sin caso de uso inyectado no truena y no cambia el estado."""
        app = self._app_with_device(copy_uc=None)
        before = app._status_msg

        app._handle_key(ord("c"), None, _test_layout())

        self.assertEqual(app._status_msg, before)

    def test_c_key_blocked_while_operation_active(self) -> None:
        """[c] no ejecuta nada mientras hay una operacion bloqueante activa."""
        copy_uc = _FakeCopyUdidUC()
        app = self._app_with_device(copy_uc)
        app._operation_active = True

        app._handle_key(ord("c"), None, _test_layout())

        self.assertEqual(copy_uc.execute_count, 0)


if __name__ == "__main__":
    unittest.main()
