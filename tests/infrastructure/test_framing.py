# -*- coding: utf-8 -*-
"""Pruebas de validación de framing en los clientes usbmux y lockdown.

Verifica que _recv_plist / _recv lancen los errores de infraestructura
correctos ante frames malformados (length < mínimo, length > límite),
sin necesitar hardware, sockets reales ni curses.

Se ejecuta con:
    /usr/bin/python3 -m unittest discover
"""
from __future__ import annotations

import io
import struct
import unittest

from pulseboot.infrastructure.errors import LockdownError, UsbmuxProtocolError
from pulseboot.infrastructure.lockdown.client import LockdownClient
from pulseboot.infrastructure.usbmux.client import UsbmuxClient


# ---------------------------------------------------------------------------
# Socket fake respaldado por BytesIO
# ---------------------------------------------------------------------------

class _FakeSocket:
    """Socket fake backed by BytesIO — returns bytes sequentially."""

    def __init__(self, data: bytes) -> None:
        self._buf = io.BytesIO(data)

    def recv(self, n: int) -> bytes:
        """Returns up to n bytes; empty bytes simulates connection close."""
        return self._buf.read(n)


# ---------------------------------------------------------------------------
# Helpers para construir clientes con sockets falsos
# ---------------------------------------------------------------------------

def _usbmux_client(data: bytes) -> UsbmuxClient:
    """UsbmuxClient con socket fake que devuelve data."""
    client = UsbmuxClient()
    client.sock = _FakeSocket(data)
    return client


def _lockdown_client(data: bytes) -> LockdownClient:
    """LockdownClient con socket fake que devuelve data."""
    client = LockdownClient(_FakeSocket(data), {})
    return client


# ===========================================================================
# TestUsbmuxFraming
# ===========================================================================

class TestUsbmuxFraming(unittest.TestCase):
    """Verifica la validación de framing en UsbmuxClient._recv_plist."""

    def test_length_below_header_raises_protocol_error(self) -> None:
        """length < 16 debe lanzar UsbmuxProtocolError."""
        # Craft a header where length=8 (less than the 16-byte header).
        header = struct.pack("<IIII", 8, 1, 8, 1)
        with self.assertRaises(UsbmuxProtocolError):
            _usbmux_client(header)._recv_plist()

    def test_length_equal_to_zero_raises_protocol_error(self) -> None:
        """length=0 debe lanzar UsbmuxProtocolError."""
        header = struct.pack("<IIII", 0, 1, 8, 1)
        with self.assertRaises(UsbmuxProtocolError):
            _usbmux_client(header)._recv_plist()

    def test_oversized_length_raises_protocol_error(self) -> None:
        """length > 16 MiB debe lanzar UsbmuxProtocolError."""
        oversized = UsbmuxClient._MAX_FRAME_SIZE + 1
        header = struct.pack("<IIII", oversized, 1, 8, 1)
        with self.assertRaises(UsbmuxProtocolError):
            _usbmux_client(header)._recv_plist()

    def test_exactly_at_limit_does_not_raise_on_header(self) -> None:
        """length == _MAX_FRAME_SIZE (sin payload real) no lanza por el límite."""
        # The frame length must be >= 16 and <= MAX. With exactly MAX the
        # length check passes; the subsequent _recv_exact will raise
        # UsbmuxProtocolError (connection closed) — not a framing-limit error.
        at_limit = UsbmuxClient._MAX_FRAME_SIZE
        header = struct.pack("<IIII", at_limit, 1, 8, 1)
        # We only care that the ProtocolError raised is NOT from the size guard.
        # (It will raise because the fake socket has no payload bytes.)
        with self.assertRaises(UsbmuxProtocolError) as ctx:
            _usbmux_client(header)._recv_plist()
        # The error message should NOT mention "excede el máximo".
        self.assertNotIn("excede", str(ctx.exception))

    def test_invalid_plist_payload_raises_protocol_error(self) -> None:
        """Payload que no es plist válido debe lanzar UsbmuxProtocolError."""
        payload = b"NOT A PLIST"
        # length = 16-byte header + len(payload)
        length = 16 + len(payload)
        header = struct.pack("<IIII", length, 1, 8, 1)
        with self.assertRaises(UsbmuxProtocolError):
            _usbmux_client(header + payload)._recv_plist()


# ===========================================================================
# TestLockdownFraming
# ===========================================================================

class TestLockdownFraming(unittest.TestCase):
    """Verifica la validación de framing en LockdownClient._recv."""

    def test_zero_length_raises_lockdown_error(self) -> None:
        """length=0 debe lanzar LockdownError."""
        header = struct.pack(">I", 0)
        with self.assertRaises(LockdownError):
            _lockdown_client(header)._recv()

    def test_oversized_length_raises_lockdown_error(self) -> None:
        """length > 16 MiB debe lanzar LockdownError."""
        oversized = LockdownClient._MAX_FRAME_SIZE + 1
        header = struct.pack(">I", oversized)
        with self.assertRaises(LockdownError):
            _lockdown_client(header)._recv()

    def test_exactly_at_limit_does_not_raise_on_size_guard(self) -> None:
        """length == _MAX_FRAME_SIZE pasa el límite; el error es por socket cerrado."""
        at_limit = LockdownClient._MAX_FRAME_SIZE
        header = struct.pack(">I", at_limit)
        with self.assertRaises(LockdownError) as ctx:
            _lockdown_client(header)._recv()
        self.assertNotIn("excede", str(ctx.exception))

    def test_invalid_plist_payload_raises_lockdown_error(self) -> None:
        """Payload que no es plist válido debe lanzar LockdownError."""
        payload = b"GARBAGE"
        header = struct.pack(">I", len(payload))
        with self.assertRaises(LockdownError):
            _lockdown_client(header + payload)._recv()


# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    unittest.main()
