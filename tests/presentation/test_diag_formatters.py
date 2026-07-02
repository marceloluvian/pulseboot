# -*- coding: utf-8 -*-
"""Tests for the diagnostics formatting helpers in presentation/cli/formatters.py.

Covers:
    1. DeviceDiagnostics entity carries raw numeric fields (not formatted strings).
    2. format_battery() produces correct es-MX and EN strings, including None cases.
    3. format_storage() produces correct es-MX and EN strings, bytes-to-GB
       conversion, None cases, and boundary values.

No hardware, no sockets, no external dependencies.
Run with:
    /usr/bin/python3 -m unittest tests.presentation.test_diag_formatters
"""
from __future__ import annotations

import unittest

from pulseboot.domain.entities import DeviceDiagnostics
from pulseboot.presentation.cli.formatters import format_battery, format_storage
from pulseboot.presentation.i18n.catalog import set_lang


class TestDeviceDiagnosticsRawFields(unittest.TestCase):
    """DeviceDiagnostics carries raw numeric data, not formatted strings."""

    def test_default_fields_are_none(self) -> None:
        """All optional fields default to None."""
        d = DeviceDiagnostics()
        self.assertIsNone(d.battery_level)
        self.assertIsNone(d.is_charging)
        self.assertIsNone(d.storage_used_bytes)
        self.assertIsNone(d.storage_total_bytes)

    def test_battery_fields_accept_int_and_bool(self) -> None:
        """battery_level accepts int; is_charging accepts bool."""
        d = DeviceDiagnostics(battery_level=72, is_charging=True)
        self.assertEqual(d.battery_level, 72)
        self.assertIs(d.is_charging, True)

    def test_storage_fields_accept_int(self) -> None:
        """storage_used_bytes and storage_total_bytes accept int values."""
        d = DeviceDiagnostics(storage_used_bytes=28_000_000_000, storage_total_bytes=128_000_000_000)
        self.assertEqual(d.storage_used_bytes, 28_000_000_000)
        self.assertEqual(d.storage_total_bytes, 128_000_000_000)

    def test_no_battery_string_field(self) -> None:
        """DeviceDiagnostics no longer has a 'battery' str field."""
        d = DeviceDiagnostics()
        self.assertFalse(hasattr(d, "battery"))

    def test_no_storage_string_field(self) -> None:
        """DeviceDiagnostics no longer has a 'storage' str field."""
        d = DeviceDiagnostics()
        self.assertFalse(hasattr(d, "storage"))

    def test_is_frozen(self) -> None:
        """DeviceDiagnostics is immutable (frozen=True)."""
        d = DeviceDiagnostics(battery_level=50)
        with self.assertRaises(Exception):
            d.battery_level = 99  # type: ignore[misc]


class TestFormatBatteryEs(unittest.TestCase):
    """format_battery() output in es-MX (default language)."""

    def setUp(self) -> None:
        set_lang("es")

    def tearDown(self) -> None:
        set_lang("es")

    def test_charging_produces_spanish_suffix(self) -> None:
        """72% charging -> '72% (cargando)' in es-MX."""
        self.assertEqual(format_battery(72, True), "72% (cargando)")

    def test_not_charging_produces_plain_percent(self) -> None:
        """72% not charging -> '72%' in es-MX."""
        self.assertEqual(format_battery(72, False), "72%")

    def test_unknown_charging_produces_plain_percent(self) -> None:
        """Charging unknown (None) -> plain percent, no suffix."""
        self.assertEqual(format_battery(50, None), "50%")

    def test_zero_percent(self) -> None:
        """0% is a valid level and formats correctly."""
        self.assertEqual(format_battery(0, False), "0%")

    def test_hundred_percent(self) -> None:
        """100% is a valid level and formats correctly."""
        self.assertEqual(format_battery(100, True), "100% (cargando)")

    def test_none_level_returns_none(self) -> None:
        """None level -> None (unknown battery level)."""
        self.assertIsNone(format_battery(None, True))
        self.assertIsNone(format_battery(None, False))
        self.assertIsNone(format_battery(None, None))


class TestFormatBatteryEn(unittest.TestCase):
    """format_battery() output in English."""

    def setUp(self) -> None:
        set_lang("en")

    def tearDown(self) -> None:
        set_lang("es")

    def test_charging_produces_english_suffix(self) -> None:
        """72% charging -> '72% (charging)' in EN."""
        self.assertEqual(format_battery(72, True), "72% (charging)")

    def test_not_charging_produces_plain_percent(self) -> None:
        """72% not charging -> '72%' in EN."""
        self.assertEqual(format_battery(72, False), "72%")

    def test_unknown_charging_produces_plain_percent(self) -> None:
        """Charging unknown (None) -> plain percent in EN."""
        self.assertEqual(format_battery(50, None), "50%")

    def test_charging_suffix_is_english_not_spanish(self) -> None:
        """The charging suffix in EN must not contain 'cargando'."""
        result = format_battery(80, True)
        self.assertIsNotNone(result)
        self.assertNotIn("cargando", result)
        self.assertIn("charging", result)

    def test_none_level_returns_none(self) -> None:
        """None level -> None regardless of language."""
        self.assertIsNone(format_battery(None, True))


class TestFormatStorageEs(unittest.TestCase):
    """format_storage() output in es-MX (default language)."""

    def setUp(self) -> None:
        set_lang("es")

    def tearDown(self) -> None:
        set_lang("es")

    def test_used_and_total_produces_spanish_text(self) -> None:
        """28 GB used of 128 GB -> '28.0 GB usados de 128.0 GB' in es-MX."""
        result = format_storage(128_000_000_000, 28_000_000_000)
        self.assertEqual(result, "28.0 GB usados de 128.0 GB")

    def test_used_none_produces_total_only(self) -> None:
        """No used bytes -> total only ('128.0 GB')."""
        result = format_storage(128_000_000_000, None)
        self.assertEqual(result, "128.0 GB")

    def test_used_exceeds_total_produces_total_only(self) -> None:
        """Inconsistent used > total -> total only."""
        result = format_storage(128_000_000_000, 200_000_000_000)
        self.assertEqual(result, "128.0 GB")

    def test_none_total_returns_none(self) -> None:
        """None total -> None."""
        self.assertIsNone(format_storage(None, 0))
        self.assertIsNone(format_storage(None, None))

    def test_zero_total_returns_none(self) -> None:
        """Zero total -> None (unusable)."""
        self.assertIsNone(format_storage(0, 0))

    def test_negative_used_treated_as_missing(self) -> None:
        """Negative used_bytes -> total only (invalid value)."""
        result = format_storage(128_000_000_000, -1)
        self.assertEqual(result, "128.0 GB")

    def test_bytes_to_gb_conversion(self) -> None:
        """Bytes are correctly converted to decimal GB (1e9 divisor)."""
        result = format_storage(64_000_000_000, 32_000_000_000)
        self.assertIsNotNone(result)
        self.assertIn("32.0", result)
        self.assertIn("64.0", result)

    def test_zero_used_bytes(self) -> None:
        """Zero used bytes (all space available) formats as '0.0 GB used of X GB'."""
        result = format_storage(128_000_000_000, 0)
        self.assertIsNotNone(result)
        self.assertIn("0.0", result)
        self.assertIn("128.0", result)


class TestFormatStorageEn(unittest.TestCase):
    """format_storage() output in English."""

    def setUp(self) -> None:
        set_lang("en")

    def tearDown(self) -> None:
        set_lang("es")

    def test_used_and_total_produces_english_text(self) -> None:
        """28 GB used of 128 GB -> '28.0 GB used of 128.0 GB' in EN."""
        result = format_storage(128_000_000_000, 28_000_000_000)
        self.assertEqual(result, "28.0 GB used of 128.0 GB")

    def test_used_none_produces_total_only(self) -> None:
        """No used bytes -> total only in EN."""
        result = format_storage(128_000_000_000, None)
        self.assertEqual(result, "128.0 GB")

    def test_english_text_contains_no_spanish(self) -> None:
        """EN output must not contain 'usados' or 'de'."""
        result = format_storage(128_000_000_000, 28_000_000_000)
        self.assertIsNotNone(result)
        self.assertNotIn("usados", result)
        self.assertIn("used of", result)

    def test_none_total_returns_none(self) -> None:
        """None total -> None regardless of language."""
        self.assertIsNone(format_storage(None, None))


class TestFormatHelpersI18nSwitch(unittest.TestCase):
    """Switching language mid-session produces the correct output."""

    def setUp(self) -> None:
        set_lang("es")

    def tearDown(self) -> None:
        set_lang("es")

    def test_battery_switches_language(self) -> None:
        """Battery text switches correctly between es and en."""
        es_result = format_battery(72, True)
        set_lang("en")
        en_result = format_battery(72, True)
        self.assertIn("cargando", es_result)
        self.assertIn("charging", en_result)
        self.assertNotIn("cargando", en_result)

    def test_storage_switches_language(self) -> None:
        """Storage text switches correctly between es and en."""
        es_result = format_storage(128_000_000_000, 28_000_000_000)
        set_lang("en")
        en_result = format_storage(128_000_000_000, 28_000_000_000)
        self.assertIn("usados", es_result)
        self.assertIn("used of", en_result)
        self.assertNotIn("usados", en_result)


if __name__ == "__main__":
    unittest.main()
