# -*- coding: utf-8 -*-
"""Implementacion falsa del puerto IBootGateway para pruebas de Application.

Permite simular el envio de comandos al iBoot con exito o con errores de
IOKit/transfer, sin ctypes ni control transfers reales.
"""
from __future__ import annotations

from typing import Optional


class FakeIBootGateway:
    """Implementacion de prueba configurable del puerto IBootGateway.

    Cuando raise_on_send es None, send_commands retorna sin error. Cuando esta
    configurado con una excepcion (IoctlUnavailableError, RecoveryCommandError
    o UsbTransferError de Application), la lanza tal cual.

    Parametros:
        raise_on_send:  excepcion que send_commands lanzara, o None para exito.
    """

    def __init__(
        self,
        raise_on_send: Optional[Exception] = None,
    ) -> None:
        self._raise_on_send: Optional[Exception] = raise_on_send
        # Registro de llamadas para verificacion en tests.
        self.send_calls: list = []

    def send_commands(
        self,
        location_id: Optional[int],
        product_ids: frozenset,
        commands: list,
    ) -> None:
        """Registra la llamada y lanza la excepcion configurada, o retorna sin error."""
        self.send_calls.append((location_id, product_ids, list(commands)))
        if self._raise_on_send is not None:
            raise self._raise_on_send
