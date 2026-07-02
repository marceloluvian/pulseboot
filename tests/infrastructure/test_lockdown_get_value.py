# -*- coding: utf-8 -*-
"""Pruebas de LockdownClient.get_value con y sin dominio.

Verifica, con un socket falso y sin hardware:
    - Retrocompatibilidad: sin domain, la petición lleva solo Key (sin Domain).
    - Con domain, la petición GetValue incluye el campo Domain.
    - key=None omite Key (lectura de todo el dominio).
    - Respuestas con Error degradan a None sin lanzar.

Se ejecuta con:
    /usr/bin/python3 -m unittest discover
"""
from __future__ import annotations

import io
import plistlib
import struct
import unittest

from pulseboot.infrastructure.lockdown.client import LockdownClient


class _ScriptedSocket:
    """Fake socket: captures sent bytes and replays framed plist responses."""

    def __init__(self, responses: list) -> None:
        frames = b""
        for resp in responses:
            body = plistlib.dumps(resp, fmt=plistlib.FMT_XML)
            frames += struct.pack(">I", len(body)) + body
        self._buf = io.BytesIO(frames)
        self.sent = b""

    def sendall(self, data: bytes) -> None:
        self.sent += data

    def recv(self, n: int) -> bytes:
        return self._buf.read(n)


def _sent_request(sock: _ScriptedSocket) -> dict:
    """Decode the single lockdown request written to the fake socket."""
    (length,) = struct.unpack(">I", sock.sent[:4])
    return plistlib.loads(sock.sent[4:4 + length])


class TestGetValueDomain(unittest.TestCase):
    """Cubre la petición GetValue con el parámetro opcional domain."""

    def test_without_domain_sends_key_only(self) -> None:
        """Sin domain: la petición lleva Key y NO lleva Domain (retrocompatible)."""
        sock = _ScriptedSocket([{"Value": "18.5"}])
        client = LockdownClient(sock, {})

        result = client.get_value("ProductVersion")

        self.assertEqual(result, "18.5")
        req = _sent_request(sock)
        self.assertEqual(req.get("Request"), "GetValue")
        self.assertEqual(req.get("Key"), "ProductVersion")
        self.assertNotIn("Domain", req)

    def test_with_domain_includes_domain_field(self) -> None:
        """Con domain: la petición incluye Domain y Key."""
        sock = _ScriptedSocket([{"Value": 72}])
        client = LockdownClient(sock, {})

        result = client.get_value(
            "BatteryCurrentCapacity", domain="com.apple.mobile.battery"
        )

        self.assertEqual(result, 72)
        req = _sent_request(sock)
        self.assertEqual(req.get("Request"), "GetValue")
        self.assertEqual(req.get("Domain"), "com.apple.mobile.battery")
        self.assertEqual(req.get("Key"), "BatteryCurrentCapacity")

    def test_domain_without_key_omits_key(self) -> None:
        """key=None: la petición lleva Domain pero NO lleva Key."""
        value = {"TotalDiskCapacity": 128000000000}
        sock = _ScriptedSocket([{"Value": value}])
        client = LockdownClient(sock, {})

        result = client.get_value(None, domain="com.apple.disk_usage")

        self.assertEqual(result, value)
        req = _sent_request(sock)
        self.assertEqual(req.get("Domain"), "com.apple.disk_usage")
        self.assertNotIn("Key", req)

    def test_error_response_returns_none(self) -> None:
        """Respuesta con Error (dominio/clave rechazados) degrada a None sin lanzar."""
        sock = _ScriptedSocket([{"Error": "GetProhibited"}])
        client = LockdownClient(sock, {})

        result = client.get_value(
            "BatteryCurrentCapacity", domain="com.apple.mobile.battery"
        )

        self.assertIsNone(result)

    def test_missing_value_field_returns_none(self) -> None:
        """Respuesta sin campo Value degrada a None."""
        sock = _ScriptedSocket([{"Request": "GetValue"}])
        client = LockdownClient(sock, {})

        result = client.get_value("ProductVersion")

        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
