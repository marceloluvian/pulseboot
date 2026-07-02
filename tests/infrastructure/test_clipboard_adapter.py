# -*- coding: utf-8 -*-
"""Pruebas de humo de MacClipboard (infrastructure/clipboard/adapter.py).

IMPORTANTE: esta suite NO escribe en el portapapeles real. Llamar a
write_text tocaria el pasteboard del sistema cuando hay sesion grafica, y
en sesiones headless dependeria del entorno. Por eso aqui solo se verifica:
    1. El modulo importa y el adaptador se construye sin lanzar.
    2. El adaptador cumple estructuralmente con ClipboardPort.
    3. El flag available es un booleano honesto (True o False, sin crashear).

La validacion REAL de escritura/lectura del portapapeles es MANUAL y
requiere una sesion con interfaz grafica (ver docstring del adaptador).
"""
from __future__ import annotations

import unittest

from pulseboot.application.ports import ClipboardPort
from pulseboot.infrastructure.clipboard.adapter import MacClipboard


class TestMacClipboardSmoke(unittest.TestCase):
    """Construccion defensiva: nunca lanza, aun sin GUI ni frameworks."""

    def test_constructs_without_raising(self) -> None:
        """MacClipboard() se construye sin lanzar en cualquier entorno."""
        try:
            clipboard = MacClipboard()
        except Exception as exc:  # pragma: no cover
            self.fail(f"MacClipboard() nunca debe lanzar; lanzo: {exc!r}")
        self.assertIsInstance(clipboard.available, bool)

    def test_satisfies_clipboard_port_protocol(self) -> None:
        """MacClipboard cumple estructuralmente con ClipboardPort."""
        self.assertIsInstance(MacClipboard(), ClipboardPort)

    def test_write_text_returns_false_when_unavailable(self) -> None:
        """Con available=False forzado, write_text degrada a False sin lanzar."""
        clipboard = MacClipboard()
        clipboard.available = False
        self.assertFalse(clipboard.write_text("no-debe-escribirse"))


if __name__ == "__main__":
    unittest.main()
