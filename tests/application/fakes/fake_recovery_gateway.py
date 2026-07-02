# -*- coding: utf-8 -*-
"""Implementacion falsa del puerto RecoveryGateway para pruebas de Application.

Permite simular enter_recovery exitoso o fallido con cualquier ApplicationError.
Sin sockets reales ni protocolo lockdown.
"""
from __future__ import annotations

from typing import Optional

from pulseboot.domain.entities import PairRecord


class FakeRecoveryGateway:
    """Implementacion de prueba configurable del puerto RecoveryGateway.

    Simula la orquestacion lockdown + EnterRecovery. Cuando raise_on_enter
    es None, enter_recovery regresa sin error. Cuando esta configurado con
    una excepcion, la lanza tal cual (tipicamente DeviceNotTrustedError,
    TlsHandshakeError o EnterRecoveryError).

    Parametros:
        raise_on_enter:  excepcion que enter_recovery lanzara, o None para exito.
    """

    def __init__(
        self,
        raise_on_enter: Optional[Exception] = None,
    ) -> None:
        self._raise_on_enter: Optional[Exception] = raise_on_enter
        # Registro de llamadas para verificacion en tests.
        self.enter_calls: list = []

    def enter_recovery(self, tunnel_socket: object, pair_record: PairRecord) -> None:
        """Registra la llamada y lanza la excepcion configurada, o retorna sin error."""
        self.enter_calls.append((tunnel_socket, pair_record))
        if self._raise_on_enter is not None:
            raise self._raise_on_enter
