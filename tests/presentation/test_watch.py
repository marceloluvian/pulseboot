# -*- coding: utf-8 -*-
"""Pruebas del modo --watch de la CLI (presentation/cli/runner.py).

Cubre:
    1. diff_detection_results: funcion pura con varios casos (conectar,
       desconectar, cambio de modo, sin cambios, filtro por --udid).
    2. _print_watch_event con --json: cada evento produce una linea JSON valida
       con las claves esperadas.

Sin hardware, sin sockets, sin dependencias externas.
"""
import io
import json
import unittest
from typing import Optional

from pulseboot.domain.entities import DetectionResult, PhysicalDevice, SourceStatus
from pulseboot.domain.enums import DeviceMode
from pulseboot.presentation.cli.runner import WatchEvent, diff_detection_results
from pulseboot.presentation.i18n.catalog import set_lang


def _source_ok() -> list:
    """Returns a minimal list with one available source status."""
    return [SourceStatus(name="usbmux", available=True)]


def _make_device(
    udid: Optional[str],
    mode: DeviceMode,
    location_id: Optional[int] = None,
) -> PhysicalDevice:
    """Builds a PhysicalDevice with the fields needed for diff tests."""
    return PhysicalDevice(
        udid=udid,
        mode=mode,
        dfu_variant=None,
        product_id=None,
        location_id=location_id,
        device_id=None,
        connection_type=None,
        source="usbmux",
        raw_connections=[],
    )


def _result(*devices: PhysicalDevice) -> DetectionResult:
    """Wraps devices into a DetectionResult with one available source."""
    return DetectionResult(devices=list(devices), sources=_source_ok())


class TestDiffDetectionResultsNoChange(unittest.TestCase):
    """diff_detection_results devuelve lista vacia cuando no hay cambios."""

    def test_ambos_vacios(self) -> None:
        """Sin dispositivos en ninguna deteccion: sin eventos."""
        prev = _result()
        curr = _result()
        self.assertEqual(diff_detection_results(prev, curr), [])

    def test_mismo_dispositivo_mismo_modo(self) -> None:
        """Mismo dispositivo, mismo modo en ambas detecciones: sin eventos."""
        dev = _make_device("ABCD1234", DeviceMode.NORMAL)
        prev = _result(dev)
        curr = _result(dev)
        self.assertEqual(diff_detection_results(prev, curr), [])

    def test_dos_dispositivos_sin_cambio(self) -> None:
        """Dos dispositivos, ninguno cambia: sin eventos."""
        d1 = _make_device("UDID1", DeviceMode.NORMAL)
        d2 = _make_device("UDID2", DeviceMode.RECOVERY)
        prev = _result(d1, d2)
        curr = _result(d1, d2)
        self.assertEqual(diff_detection_results(prev, curr), [])


class TestDiffDetectionResultsConnected(unittest.TestCase):
    """diff_detection_results detecta dispositivos nuevos como 'connected'."""

    def test_dispositivo_nuevo(self) -> None:
        """Un dispositivo nuevo en curr genera evento 'connected'."""
        dev = _make_device("ABCD1234", DeviceMode.NORMAL)
        prev = _result()
        curr = _result(dev)
        events = diff_detection_results(prev, curr)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].event_type, "connected")
        self.assertEqual(events[0].device.udid, "ABCD1234")
        self.assertIsNone(events[0].mode_before)
        self.assertEqual(events[0].mode_after, DeviceMode.NORMAL)

    def test_dispositivo_recovery_nuevo(self) -> None:
        """Un dispositivo nuevo en modo Recovery genera evento 'connected'."""
        dev = _make_device(None, DeviceMode.RECOVERY, location_id=0x14200000)
        prev = _result()
        curr = _result(dev)
        events = diff_detection_results(prev, curr)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].event_type, "connected")
        self.assertEqual(events[0].mode_after, DeviceMode.RECOVERY)

    def test_dos_dispositivos_nuevos(self) -> None:
        """Dos dispositivos nuevos generan dos eventos 'connected'."""
        d1 = _make_device("UDID1", DeviceMode.NORMAL)
        d2 = _make_device("UDID2", DeviceMode.DFU)
        prev = _result()
        curr = _result(d1, d2)
        events = diff_detection_results(prev, curr)
        connected = [e for e in events if e.event_type == "connected"]
        self.assertEqual(len(connected), 2)


class TestDiffDetectionResultsDisconnected(unittest.TestCase):
    """diff_detection_results detecta dispositivos ausentes como 'disconnected'."""

    def test_dispositivo_desaparece(self) -> None:
        """Un dispositivo que estaba en prev y no en curr: evento 'disconnected'."""
        dev = _make_device("ABCD1234", DeviceMode.NORMAL)
        prev = _result(dev)
        curr = _result()
        events = diff_detection_results(prev, curr)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].event_type, "disconnected")
        self.assertEqual(events[0].device.udid, "ABCD1234")
        self.assertEqual(events[0].mode_before, DeviceMode.NORMAL)
        self.assertIsNone(events[0].mode_after)

    def test_uno_se_va_otro_queda(self) -> None:
        """Un dispositivo se desconecta; el otro permanece sin cambios."""
        staying = _make_device("UDID_STAYS", DeviceMode.NORMAL)
        leaving = _make_device("UDID_LEAVES", DeviceMode.RECOVERY)
        prev = _result(staying, leaving)
        curr = _result(staying)
        events = diff_detection_results(prev, curr)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].event_type, "disconnected")
        self.assertEqual(events[0].device.udid, "UDID_LEAVES")


class TestDiffDetectionResultsModeChanged(unittest.TestCase):
    """diff_detection_results detecta cambios de modo como 'mode_changed'."""

    def test_normal_a_recovery(self) -> None:
        """Normal -> Recovery genera evento 'mode_changed'."""
        dev_before = _make_device("ABCD1234", DeviceMode.NORMAL)
        dev_after = _make_device("ABCD1234", DeviceMode.RECOVERY)
        prev = _result(dev_before)
        curr = _result(dev_after)
        events = diff_detection_results(prev, curr)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].event_type, "mode_changed")
        self.assertEqual(events[0].mode_before, DeviceMode.NORMAL)
        self.assertEqual(events[0].mode_after, DeviceMode.RECOVERY)

    def test_recovery_a_normal(self) -> None:
        """Recovery -> Normal genera evento 'mode_changed'."""
        dev_before = _make_device("ABCD1234", DeviceMode.RECOVERY)
        dev_after = _make_device("ABCD1234", DeviceMode.NORMAL)
        prev = _result(dev_before)
        curr = _result(dev_after)
        events = diff_detection_results(prev, curr)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].event_type, "mode_changed")
        self.assertEqual(events[0].mode_before, DeviceMode.RECOVERY)
        self.assertEqual(events[0].mode_after, DeviceMode.NORMAL)

    def test_normal_a_dfu(self) -> None:
        """Normal -> DFU genera evento 'mode_changed'."""
        dev_before = _make_device("ABCD1234", DeviceMode.NORMAL, location_id=0x14200000)
        dev_after = _make_device("ABCD1234", DeviceMode.DFU, location_id=0x14200000)
        prev = _result(dev_before)
        curr = _result(dev_after)
        events = diff_detection_results(prev, curr)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].event_type, "mode_changed")
        self.assertEqual(events[0].mode_after, DeviceMode.DFU)


class TestDiffDetectionResultsMixed(unittest.TestCase):
    """diff_detection_results maneja multiples cambios simultaneos."""

    def test_uno_conecta_otro_desconecta(self) -> None:
        """Un dispositivo llega y otro se va en el mismo ciclo."""
        leaving = _make_device("UDID_OUT", DeviceMode.NORMAL)
        arriving = _make_device("UDID_IN", DeviceMode.RECOVERY)
        prev = _result(leaving)
        curr = _result(arriving)
        events = diff_detection_results(prev, curr)
        types = {e.event_type for e in events}
        self.assertIn("connected", types)
        self.assertIn("disconnected", types)
        self.assertEqual(len(events), 2)

    def test_conecta_y_cambia_de_modo(self) -> None:
        """Un dispositivo cambia de modo y otro se conecta."""
        changing_before = _make_device("CHANGER", DeviceMode.NORMAL)
        changing_after = _make_device("CHANGER", DeviceMode.RECOVERY)
        new_dev = _make_device("NEWCOMER", DeviceMode.NORMAL)
        prev = _result(changing_before)
        curr = _result(changing_after, new_dev)
        events = diff_detection_results(prev, curr)
        self.assertEqual(len(events), 2)
        types = {e.event_type for e in events}
        self.assertIn("connected", types)
        self.assertIn("mode_changed", types)


class TestDiffDetectionResultsUdidFilter(unittest.TestCase):
    """diff_detection_results respeta el filtro udid_filter."""

    def test_filtra_eventos_por_udid(self) -> None:
        """Solo retorna eventos del dispositivo con el UDID indicado."""
        target = _make_device("TARGET_UDID", DeviceMode.RECOVERY)
        other = _make_device("OTHER_UDID", DeviceMode.NORMAL)
        prev = _result()
        curr = _result(target, other)
        events = diff_detection_results(prev, curr, udid_filter="TARGET_UDID")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].device.udid, "TARGET_UDID")

    def test_sin_coincidencia_devuelve_vacio(self) -> None:
        """Si el filtro no coincide con ningun dispositivo: lista vacia."""
        dev = _make_device("SOME_UDID", DeviceMode.NORMAL)
        prev = _result()
        curr = _result(dev)
        events = diff_detection_results(prev, curr, udid_filter="NONEXISTENT")
        self.assertEqual(events, [])

    def test_filtro_none_retorna_todos(self) -> None:
        """udid_filter=None (por defecto) no filtra ningun evento."""
        d1 = _make_device("UDID1", DeviceMode.NORMAL)
        d2 = _make_device("UDID2", DeviceMode.RECOVERY)
        prev = _result()
        curr = _result(d1, d2)
        events = diff_detection_results(prev, curr)
        self.assertEqual(len(events), 2)


class TestDiffDetectionResultsLocationIdIdentity(unittest.TestCase):
    """diff_detection_results usa location_id como clave cuando udid es None."""

    def test_dispositivo_sin_udid_identificado_por_location(self) -> None:
        """Dos detecciones del mismo dispositivo sin UDID: sin evento si no cambia."""
        dev1 = _make_device(None, DeviceMode.DFU, location_id=0x14200000)
        dev2 = _make_device(None, DeviceMode.DFU, location_id=0x14200000)
        prev = _result(dev1)
        curr = _result(dev2)
        self.assertEqual(diff_detection_results(prev, curr), [])

    def test_distinto_location_id_es_distinto_dispositivo(self) -> None:
        """Dos dispositivos sin UDID con location_id distinto son dispositivos distintos."""
        dev1 = _make_device(None, DeviceMode.DFU, location_id=0x14200000)
        dev2 = _make_device(None, DeviceMode.DFU, location_id=0x14300000)
        prev = _result(dev1)
        curr = _result(dev2)
        # dev1 desaparece -> disconnected; dev2 aparece -> connected
        events = diff_detection_results(prev, curr)
        types = {e.event_type for e in events}
        self.assertIn("connected", types)
        self.assertIn("disconnected", types)


class TestWatchEventJsonOutput(unittest.TestCase):
    """_print_watch_event con --json produce lineas JSON validas."""

    def setUp(self) -> None:
        set_lang("es")

    def tearDown(self) -> None:
        set_lang("es")

    def _make_args(self, use_json: bool = True, udid: Optional[str] = None):
        """Returns a minimal Namespace that mimics parsed CLI args."""
        import argparse
        ns = argparse.Namespace()
        ns.json = use_json
        ns.udid = udid
        return ns

    def _capture_event(self, event: WatchEvent, use_json: bool = True) -> str:
        """Captures stdout output from _print_watch_event."""
        import io
        from unittest.mock import patch
        from pulseboot.presentation.cli.runner import CliRunner

        # Build a minimal runner (use cases not called in _print_watch_event).
        runner = CliRunner(
            detect_uc=None,
            describe_uc=None,
            enter_uc=None,
            exit_uc=None,
            guide_uc=None,
            forget_uc=None,
            parser=None,
        )
        args = self._make_args(use_json=use_json)
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            runner._print_watch_event(event, args)
        return buf.getvalue().strip()

    def test_connected_json_valido(self) -> None:
        """Evento 'connected' con --json produce JSON valido con claves esperadas."""
        dev = _make_device("ABCD1234", DeviceMode.NORMAL)
        event = WatchEvent(
            event_type="connected",
            device=dev,
            mode_before=None,
            mode_after=DeviceMode.NORMAL,
        )
        output = self._capture_event(event, use_json=True)
        data = json.loads(output)
        self.assertEqual(data["event"], "connected")
        self.assertEqual(data["udid"], "ABCD1234")
        self.assertIn("ts", data)
        self.assertEqual(data["mode"], "Normal")

    def test_disconnected_json_valido(self) -> None:
        """Evento 'disconnected' con --json produce JSON valido."""
        dev = _make_device("ABCD1234", DeviceMode.RECOVERY)
        event = WatchEvent(
            event_type="disconnected",
            device=dev,
            mode_before=DeviceMode.RECOVERY,
            mode_after=None,
        )
        output = self._capture_event(event, use_json=True)
        data = json.loads(output)
        self.assertEqual(data["event"], "disconnected")
        self.assertNotIn("mode", data)

    def test_mode_changed_json_valido(self) -> None:
        """Evento 'mode_changed' con --json incluye mode_before y mode (after)."""
        dev = _make_device("ABCD1234", DeviceMode.RECOVERY)
        event = WatchEvent(
            event_type="mode_changed",
            device=dev,
            mode_before=DeviceMode.NORMAL,
            mode_after=DeviceMode.RECOVERY,
        )
        output = self._capture_event(event, use_json=True)
        data = json.loads(output)
        self.assertEqual(data["event"], "mode_changed")
        self.assertEqual(data["mode"], "Recovery")
        self.assertEqual(data["mode_before"], "Normal")

    def test_json_linea_unica(self) -> None:
        """Cada evento JSON es exactamente una linea (sin saltos internos)."""
        dev = _make_device("ABCD1234", DeviceMode.NORMAL)
        event = WatchEvent(
            event_type="connected",
            device=dev,
            mode_before=None,
            mode_after=DeviceMode.NORMAL,
        )
        output = self._capture_event(event, use_json=True)
        self.assertEqual(output.count("\n"), 0, "El JSON debe ser una sola linea")

    def test_sin_json_produce_texto_legible(self) -> None:
        """Sin --json el evento 'connected' produce texto legible en es-MX."""
        dev = _make_device("ABCD1234", DeviceMode.NORMAL)
        event = WatchEvent(
            event_type="connected",
            device=dev,
            mode_before=None,
            mode_after=DeviceMode.NORMAL,
        )
        output = self._capture_event(event, use_json=False)
        self.assertIn("ABCD1234", output)
        self.assertNotIn("{", output)

    def test_json_en_ingles(self) -> None:
        """El JSON contiene el valor del enum DeviceMode independiente del idioma."""
        set_lang("en")
        dev = _make_device("ABCD1234", DeviceMode.NORMAL)
        event = WatchEvent(
            event_type="connected",
            device=dev,
            mode_before=None,
            mode_after=DeviceMode.NORMAL,
        )
        output = self._capture_event(event, use_json=True)
        data = json.loads(output)
        # DeviceMode.NORMAL.value is the enum value string; should be present.
        self.assertEqual(data["mode"], DeviceMode.NORMAL.value)


class TestWatchParserFlag(unittest.TestCase):
    """--watch aparece en el parser y es False por defecto."""

    def setUp(self) -> None:
        set_lang("es")

    def tearDown(self) -> None:
        set_lang("es")

    def test_watch_default_false(self) -> None:
        """--watch es False por defecto."""
        from pulseboot.presentation.cli.parser import build_parser
        parser = build_parser()
        args = parser.parse_args([])
        self.assertFalse(args.watch)

    def test_watch_flag_activado(self) -> None:
        """--watch activa la bandera."""
        from pulseboot.presentation.cli.parser import build_parser
        parser = build_parser()
        args = parser.parse_args(["--watch"])
        self.assertTrue(args.watch)

    def test_watch_combinable_con_json(self) -> None:
        """--watch combinado con --json no genera conflicto."""
        from pulseboot.presentation.cli.parser import build_parser
        parser = build_parser()
        args = parser.parse_args(["--watch", "--json"])
        self.assertTrue(args.watch)
        self.assertTrue(args.json)

    def test_watch_combinable_con_udid(self) -> None:
        """--watch combinado con --udid no genera conflicto."""
        from pulseboot.presentation.cli.parser import build_parser
        parser = build_parser()
        args = parser.parse_args(["--watch", "--udid", "MYUDID"])
        self.assertTrue(args.watch)
        self.assertEqual(args.udid, "MYUDID")

    def test_watch_key_en_catalogo_es(self) -> None:
        """cli.flag.watch existe en el catalogo es-MX."""
        from pulseboot.presentation.i18n.es_mx import MESSAGES as ES
        self.assertIn("cli.flag.watch", ES)

    def test_watch_key_en_catalogo_en(self) -> None:
        """cli.flag.watch existe en el catalogo en."""
        from pulseboot.presentation.i18n.en import MESSAGES as EN
        self.assertIn("cli.flag.watch", EN)

    def test_runner_watch_keys_existen_ambos_catalogos(self) -> None:
        """Todas las claves runner.watch.* existen en ambos catalogos."""
        from pulseboot.presentation.i18n.es_mx import MESSAGES as ES
        from pulseboot.presentation.i18n.en import MESSAGES as EN
        keys = [
            "runner.watch.header",
            "runner.watch.no_devices",
            "runner.watch.one_device",
            "runner.watch.n_devices",
            "runner.watch.connected",
            "runner.watch.disconnected",
            "runner.watch.mode_changed",
        ]
        for key in keys:
            with self.subTest(key=key):
                self.assertIn(key, ES, f"Falta '{key}' en es-MX")
                self.assertIn(key, EN, f"Falta '{key}' en en")


if __name__ == "__main__":
    unittest.main()
