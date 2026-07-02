# -*- coding: utf-8 -*-
"""Pruebas de CopyUdidUseCase (application/use_cases/copy_device_id.py).

Verifica con un fake de ClipboardPort (sin tocar el portapapeles real):
    1. Copia el UDID del dispositivo y devuelve True.
    2. Dispositivo sin UDID -> False, sin escribir nada.
    3. Dispositivo None -> False, sin escribir nada.
    4. El puerto devuelve False -> el caso de uso devuelve False.
    5. El puerto levanta una excepcion -> degrada a False, NUNCA lanza.

Sin hardware, sin GUI, sin dependencias externas.
"""
from __future__ import annotations

import unittest

from pulseboot.application.ports import ClipboardPort
from pulseboot.application.use_cases.copy_device_id import CopyUdidUseCase
from pulseboot.domain.entities import PhysicalDevice
from pulseboot.domain.enums import DeviceMode, DfuVariant

from tests.application.fakes.fake_clipboard_port import FakeClipboardPort


# ---------------------------------------------------------------------------
# Helpers para construir dispositivos de prueba
# ---------------------------------------------------------------------------

def _device(
    udid: str | None = "UDID-COPY-001",
    mode: DeviceMode = DeviceMode.NORMAL,
) -> PhysicalDevice:
    """Crea un PhysicalDevice minimo para las pruebas."""
    return PhysicalDevice(
        udid=udid,
        mode=mode,
        dfu_variant=DfuVariant.DFU if mode == DeviceMode.DFU else None,
        product_id=0x12A8,
        location_id=0x0,
        device_id=1 if mode == DeviceMode.NORMAL else None,
        connection_type="USB" if mode == DeviceMode.NORMAL else None,
        source="usbmux" if mode == DeviceMode.NORMAL else "iokit",
        raw_connections=[],
    )


# ---------------------------------------------------------------------------
# Pruebas
# ---------------------------------------------------------------------------

class TestCopyUdidSuccess(unittest.TestCase):
    """Camino feliz: el UDID llega al portapapeles y se devuelve True."""

    def test_copies_udid_and_returns_true(self) -> None:
        """El caso de uso escribe exactamente el UDID y devuelve True."""
        clipboard = FakeClipboardPort(result=True)
        uc = CopyUdidUseCase(clipboard_port=clipboard)

        result = uc.execute(_device(udid="ABC123DEF456"))

        self.assertTrue(result)
        self.assertEqual(clipboard.written, ["ABC123DEF456"])

    def test_works_in_recovery_mode_with_udid(self) -> None:
        """El modo del dispositivo no importa: solo importa que haya UDID."""
        clipboard = FakeClipboardPort(result=True)
        uc = CopyUdidUseCase(clipboard_port=clipboard)

        result = uc.execute(_device(udid="SERIAL-RECOVERY", mode=DeviceMode.RECOVERY))

        self.assertTrue(result)
        self.assertEqual(clipboard.written, ["SERIAL-RECOVERY"])

    def test_fake_satisfies_clipboard_port_protocol(self) -> None:
        """El fake cumple estructuralmente con ClipboardPort."""
        self.assertIsInstance(FakeClipboardPort(), ClipboardPort)


class TestCopyUdidNoUdid(unittest.TestCase):
    """Sin UDID no hay nada que copiar: False sin tocar el puerto."""

    def test_udid_none_returns_false(self) -> None:
        """Dispositivo con udid=None -> False y el puerto no se invoca."""
        clipboard = FakeClipboardPort(result=True)
        uc = CopyUdidUseCase(clipboard_port=clipboard)

        result = uc.execute(_device(udid=None, mode=DeviceMode.DFU))

        self.assertFalse(result)
        self.assertEqual(clipboard.written, [])

    def test_device_none_returns_false(self) -> None:
        """Dispositivo None -> False y el puerto no se invoca."""
        clipboard = FakeClipboardPort(result=True)
        uc = CopyUdidUseCase(clipboard_port=clipboard)

        result = uc.execute(None)

        self.assertFalse(result)
        self.assertEqual(clipboard.written, [])


class TestCopyUdidPortFailure(unittest.TestCase):
    """Fallas del puerto: degradan a False, nunca se propagan."""

    def test_port_returns_false_propagates_false(self) -> None:
        """Si write_text devuelve False, el caso de uso devuelve False."""
        clipboard = FakeClipboardPort(result=False)
        uc = CopyUdidUseCase(clipboard_port=clipboard)

        result = uc.execute(_device())

        self.assertFalse(result)
        # El puerto SI fue invocado; la falla ocurrio en la escritura.
        self.assertEqual(len(clipboard.written), 1)

    def test_port_raising_never_propagates(self) -> None:
        """Si write_text lanza (violacion de contrato), degrada a False."""
        clipboard = FakeClipboardPort(raise_error=True)
        uc = CopyUdidUseCase(clipboard_port=clipboard)

        try:
            result = uc.execute(_device())
        except Exception as exc:  # pragma: no cover
            self.fail(f"CopyUdidUseCase nunca debe lanzar; lanzo: {exc!r}")

        self.assertFalse(result)


if __name__ == "__main__":
    unittest.main()
