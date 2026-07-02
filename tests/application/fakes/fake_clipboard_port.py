# -*- coding: utf-8 -*-
"""Fake de ClipboardPort para pruebas sin tocar el portapapeles real.

FakeClipboardPort registra los textos escritos y permite simular fallas
(devolver False) o violaciones de contrato (levantar una excepcion).
"""
from __future__ import annotations

from typing import List


class FakeClipboardPort:
    """Implementa ClipboardPort en memoria (subtipado estructural).

    Atributos:
        written:     lista de textos recibidos por write_text.
        result:      valor que devuelve write_text (True por defecto).
        raise_error: si es True, write_text levanta RuntimeError para
                     simular una violacion del contrato "nunca lanza".
    """

    def __init__(self, result: bool = True, raise_error: bool = False) -> None:
        """Inicializa el fake con el comportamiento deseado."""
        self.written: List[str] = []
        self.result: bool = result
        self.raise_error: bool = raise_error

    def write_text(self, text: str) -> bool:
        """Registra el texto y devuelve el resultado configurado."""
        if self.raise_error:
            raise RuntimeError("falla simulada del portapapeles")
        self.written.append(text)
        return self.result
