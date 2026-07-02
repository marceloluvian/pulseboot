# -*- coding: utf-8 -*-
"""Pruebas del parser CLI de Pulseboot (presentation/cli/parser.py).

Verifica que los flags del contrato CLI (RNF-07) se definen correctamente
y que --verbose/-v se acepta como flag aditivo sin romper los demás flags
ni los códigos de salida 0/1/2/130.
Sin hardware, sin TUI, sin sockets, sin dependencias externas.
"""
import unittest

from pulseboot.presentation.i18n.catalog import set_lang


class TestBuildParser(unittest.TestCase):
    """build_parser() genera todos los flags del contrato CLI."""

    def setUp(self) -> None:
        set_lang("es")

    def tearDown(self) -> None:
        set_lang("es")

    def _make_parser(self):
        from pulseboot.presentation.cli.parser import build_parser
        return build_parser()

    # --verbose / -v -----------------------------------------------------------

    def test_verbose_default_false(self) -> None:
        """--verbose es False por defecto."""
        parser = self._make_parser()
        args = parser.parse_args([])
        self.assertFalse(args.verbose)

    def test_verbose_long_flag(self) -> None:
        """--verbose activa la bandera."""
        parser = self._make_parser()
        args = parser.parse_args(["--verbose"])
        self.assertTrue(args.verbose)

    def test_verbose_short_flag(self) -> None:
        """-v activa la bandera (alias de --verbose)."""
        parser = self._make_parser()
        args = parser.parse_args(["-v"])
        self.assertTrue(args.verbose)

    def test_verbose_con_status_no_tui(self) -> None:
        """--verbose combinado con --status --no-tui funciona sin conflicto."""
        parser = self._make_parser()
        args = parser.parse_args(["--status", "--no-tui", "--verbose"])
        self.assertTrue(args.status)
        self.assertTrue(args.no_tui)
        self.assertTrue(args.verbose)

    def test_verbose_con_diagnose(self) -> None:
        """--verbose combinado con --diagnose --no-tui -v funciona."""
        parser = self._make_parser()
        args = parser.parse_args(["--diagnose", "--no-tui", "-v"])
        self.assertTrue(args.diagnose)
        self.assertTrue(args.no_tui)
        self.assertTrue(args.verbose)

    def test_verbose_no_altera_lang_en(self) -> None:
        """--verbose no interfiere con --lang en."""
        parser = self._make_parser()
        args = parser.parse_args(["--status", "--no-tui", "--lang", "en", "--verbose"])
        self.assertEqual(args.lang, "en")
        self.assertTrue(args.verbose)

    # Contrato existente (regresión) -------------------------------------------

    def test_flags_contrato_originales(self) -> None:
        """Los flags del contrato original siguen funcionando sin --verbose."""
        parser = self._make_parser()
        args = parser.parse_args([
            "--status", "--json", "--no-tui", "--lang", "en", "--udid", "ABCD",
        ])
        self.assertTrue(args.status)
        self.assertTrue(args.json)
        self.assertTrue(args.no_tui)
        self.assertEqual(args.lang, "en")
        self.assertEqual(args.udid, "ABCD")
        self.assertFalse(args.verbose)

    # Paridad i18n --------------------------------------------------------------

    def test_verbose_key_en_catalogo_es(self) -> None:
        """cli.flag.verbose existe en el catálogo es-MX."""
        from pulseboot.presentation.i18n.es_mx import MESSAGES as ES
        self.assertIn("cli.flag.verbose", ES)

    def test_verbose_key_en_catalogo_en(self) -> None:
        """cli.flag.verbose existe en el catálogo en."""
        from pulseboot.presentation.i18n.en import MESSAGES as EN
        self.assertIn("cli.flag.verbose", EN)


if __name__ == "__main__":
    unittest.main()
