# -*- coding: utf-8 -*-
"""Implementacion falsa del puerto IBootSource para pruebas de Application.

Permite simular dispositivos en bootloader y fuente IOKit caida sin ctypes.
"""
from __future__ import annotations

from typing import Optional

from pulseboot.domain.entities import BootloaderDevices, SourceStatus


class FakeIBootSource:
    """Implementacion de prueba configurable del puerto IBootSource.

    Simula la enumeracion de dispositivos en Recovery/DFU por IOKit.
    Sin IOKit real ni ctypes.

    Parametros:
        devices:    lista de RawBootloaderDevice que list_bootloader_devices
                    devuelve cuando available=True.
        available:  si False, list_bootloader_devices devuelve
                    status.available=False y devices=[].
    """

    def __init__(
        self,
        devices: Optional[list] = None,
        available: bool = True,
    ) -> None:
        self._devices: list = devices or []
        self._available: bool = available

    def list_bootloader_devices(self) -> BootloaderDevices:
        """Devuelve los dispositivos configurados o una fuente caida."""
        status = SourceStatus(name="iokit", available=self._available)
        devs = list(self._devices) if self._available else []
        return BootloaderDevices(status=status, devices=devs)
