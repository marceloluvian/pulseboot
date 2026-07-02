# -*- coding: utf-8 -*-
"""Implementacion falsa del puerto UsbEnumerator para pruebas de Application.

Permite simular la re-enumeracion USB exitosa (True) o fallida/no-aplicable
(False) sin IOKit ni ctypes.
"""
from __future__ import annotations


class FakeUsbEnumerator:
    """Implementacion de prueba configurable del puerto UsbEnumerator.

    reenumerate() devuelve el resultado configurado en el constructor
    (True = intento emitido, False = no aplica o fallo). Nunca lanza.

    Parametros:
        reenumerate_result:  valor bool que reenumerate devolvera siempre.
    """

    def __init__(self, reenumerate_result: bool = True) -> None:
        self._result: bool = reenumerate_result
        # Registro de location_ids pasados para verificacion en tests.
        self.reenumerate_calls: list = []

    def reenumerate(self, location_id: int) -> bool:
        """Registra el location_id y devuelve el resultado configurado."""
        self.reenumerate_calls.append(location_id)
        return self._result
