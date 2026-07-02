# -*- coding: utf-8 -*-
"""Implementacion falsa del puerto UsbmuxPort para pruebas de Application.

Permite configurar las respuestas que el adaptador real devolveria sin
abrir sockets reales ni conectarse a usbmuxd.
"""
from __future__ import annotations

from typing import Optional

from pulseboot.domain.entities import (
    PairRecord,
    SourceStatus,
    UsbConnection,
    UsbmuxConnections,
)


class FakeUsbmuxPort:
    """Implementacion de prueba configurable del puerto UsbmuxPort.

    Simula conexiones exitosas, fuente caida, pair records presentes o
    ausentes y apertura de tunel exitosa o con error. Sin sockets reales
    ni protocolo usbmux.

    Parametros:
        connections:      lista de UsbConnection que list_connections devuelve
                          cuando available=True.
        available:        si False, list_connections devuelve
                          status.available=False y connections=[].
        pair_records:     mapa udid -> PairRecord para read_pair_record;
                          si el udid no esta, devuelve None.
        tunnel_socket:    objeto devuelto por open_lockdown_tunnel.
        raise_on_tunnel:  si es una excepcion, open_lockdown_tunnel la lanza
                          en lugar de devolver el socket.
    """

    def __init__(
        self,
        connections: Optional[list] = None,
        available: bool = True,
        pair_records: Optional[dict] = None,
        tunnel_socket: object = None,
        raise_on_tunnel: Optional[Exception] = None,
    ) -> None:
        self._connections: list = connections or []
        self._available: bool = available
        self._pair_records: dict = pair_records or {}
        self._tunnel_socket: object = tunnel_socket
        self._raise_on_tunnel: Optional[Exception] = raise_on_tunnel
        # Registro de llamadas para verificacion en tests.
        self.tunnel_calls: list = []

    def list_connections(self) -> UsbmuxConnections:
        """Devuelve las conexiones configuradas o una fuente caida."""
        status = SourceStatus(name="usbmux", available=self._available)
        conns = list(self._connections) if self._available else []
        return UsbmuxConnections(status=status, connections=conns)

    def read_pair_record(self, udid: str) -> Optional[PairRecord]:
        """Devuelve el pair record del UDID dado, o None si no esta configurado."""
        return self._pair_records.get(udid)

    def open_lockdown_tunnel(self, device_id: int) -> object:
        """Registra la llamada y devuelve el socket configurado (o lanza)."""
        self.tunnel_calls.append(device_id)
        if self._raise_on_tunnel is not None:
            raise self._raise_on_tunnel
        return self._tunnel_socket
