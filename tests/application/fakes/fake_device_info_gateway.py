# -*- coding: utf-8 -*-
"""Implementacion falsa del puerto DeviceInfoGateway para pruebas de Application.

Permite simular get_product_type devolviendo un ProductType conocido, uno
fuera de la tabla o None (consulta fallida/no disponible). Permite simular
get_diagnostics devolviendo un DeviceDiagnostics conocido o None. Sin sockets.
"""
from __future__ import annotations

from typing import Optional

from pulseboot.domain.entities import DeviceDiagnostics


class FakeDeviceInfoGateway:
    """Implementacion de prueba configurable del puerto DeviceInfoGateway.

    get_product_type() busca el udid en el mapa configurado y devuelve el
    ProductType correspondiente, o None si el udid no esta en el mapa
    (simula tanto la ausencia del dato como un fallo de infraestructura
    best-effort). Nunca lanza.

    get_diagnostics() devuelve el DeviceDiagnostics configurado (o None)
    para el udid dado. Si raise_on_diagnose es True, lanza RuntimeError
    para probar el manejo de excepciones en DiagnoseDeviceUseCase.

    Parametros:
        product_types:       mapa udid -> ProductType (str).
        diagnostics:         mapa udid -> DeviceDiagnostics (o None).
        raise_on_diagnose:   si True, get_diagnostics() lanza RuntimeError.
    """

    def __init__(
        self,
        product_types: Optional[dict] = None,
        diagnostics: Optional[dict] = None,
        raise_on_diagnose: bool = False,
    ) -> None:
        self._product_types: dict = product_types or {}
        self._diagnostics: dict = diagnostics or {}
        self._raise_on_diagnose: bool = raise_on_diagnose
        # Registro de udids consultados para verificacion en tests.
        self.calls: list = []
        self.diagnose_calls: list = []

    def get_product_type(self, udid: str) -> Optional[str]:
        """Busca el udid en el mapa configurado y devuelve el ProductType o None."""
        self.calls.append(udid)
        return self._product_types.get(udid)

    def get_diagnostics(self, udid: str) -> Optional[DeviceDiagnostics]:
        """Devuelve el DeviceDiagnostics configurado para el udid, o None (RF-12, P7)."""
        self.diagnose_calls.append(udid)
        if self._raise_on_diagnose:
            raise RuntimeError("fallo simulado en get_diagnostics")
        return self._diagnostics.get(udid)
