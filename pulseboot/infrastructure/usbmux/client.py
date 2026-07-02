# -*- coding: utf-8 -*-
"""usbmuxd client for macOS (AF_UNIX socket, 16-byte LE framing, plist).

Implements the usbmux protocol subset needed to detect devices and open
tunnels to lockdownd:
  - ListDevices
  - ReadPairRecord
  - Connect (tunnel to lockdownd)
  - detach_socket (hands off the raw socket to LockdownClient)
"""
from __future__ import annotations

import plistlib
import socket
import struct

from pulseboot.domain.constants import USBMUXD_SOCKET
from pulseboot.infrastructure.errors import (
    UsbmuxConnError,
    UsbmuxProtocolError,
)

# ---------------------------------------------------------------------------
# usbmux protocol constants
# ---------------------------------------------------------------------------
# Confidence: HIGH — from usbmuxd-proto.h and pymobiledevice3/usbmux.py.
_USBMUX_VERSION_PLIST: int = 1   # version = PLIST (vs BINARY = 0)
_USBMUX_MSG_PLIST: int = 8       # message type MESSAGE_PLIST

# Client identification fields in usbmux messages (informational).
_PROG_NAME: str = "pulseboot"
_CLIENT_VERSION: str = "pulseboot 1.0"


class UsbmuxClient:
    """Minimal usbmuxd client over its macOS AF_UNIX socket.

    Implements the usbmux protocol subset needed: ListDevices, Connect,
    ReadPairRecord. Framing is a 16-byte header (length, version, message,
    tag) in little-endian followed by an XML plist payload.
    """

    def __init__(self, sock_path: str = USBMUXD_SOCKET) -> None:
        """Store the socket path; does not connect until connect() is called."""
        self.sock_path: str = sock_path
        self.sock: socket.socket | None = None
        self._tag: int = 0

    def connect(self) -> None:
        """Open the connection to the usbmuxd socket. Raises UsbmuxConnError on failure."""
        try:
            self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self.sock.settimeout(15)
            self.sock.connect(self.sock_path)
        except Exception as exc:
            raise UsbmuxConnError(
                "no se pudo conectar al socket de usbmuxd ({}): {}".format(
                    self.sock_path, exc
                )
            ) from exc

    def close(self) -> None:
        """Close the socket if open (silent)."""
        if self.sock is not None:
            try:
                self.sock.close()
            except Exception:
                pass  # best-effort: do not re-raise on close
            self.sock = None

    def __enter__(self) -> "UsbmuxClient":
        self.connect()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    # -- usbmux framing ---------------------------------------------------

    def _next_tag(self) -> int:
        """Return an incrementing tag to correlate requests with responses."""
        self._tag += 1
        return self._tag

    def _send_plist(self, payload: dict) -> int:
        """Package payload (dict) as a plist and send it with its header.

        Returns the tag used for this request.
        """
        tag = self._next_tag()
        body = plistlib.dumps(payload, fmt=plistlib.FMT_XML)
        header = struct.pack(
            "<IIII", 16 + len(body), _USBMUX_VERSION_PLIST,
            _USBMUX_MSG_PLIST, tag,
        )
        self.sock.sendall(header + body)
        return tag

    def _recv_exact(self, n: int) -> bytes:
        """Read exactly n bytes from the socket, or raise UsbmuxProtocolError if cut short."""
        chunks = []
        got = 0
        while got < n:
            chunk = self.sock.recv(n - got)
            if not chunk:
                raise UsbmuxProtocolError(
                    "usbmuxd cerró la conexión antes de tiempo."
                )
            chunks.append(chunk)
            got += len(chunk)
        return b"".join(chunks)

    # Maximum allowed frame payload: 16 MiB. Protects against malformed
    # frames with a huge length field that would cause runaway allocation.
    _MAX_FRAME_SIZE: int = 16 * 1024 * 1024

    def _recv_plist(self) -> dict:
        """Read a usbmux message and return its payload as a Python dict."""
        header = self._recv_exact(16)
        length, _version, _message, _tag = struct.unpack("<IIII", header)
        # Validate length: must cover the 16-byte header and be within limits.
        if length < 16:
            raise UsbmuxProtocolError(
                "framing usbmux malformado: length={} menor que el encabezado (16).".format(length)
            )
        if length > self._MAX_FRAME_SIZE:
            raise UsbmuxProtocolError(
                "framing usbmux malformado: length={} excede el máximo permitido ({} B).".format(
                    length, self._MAX_FRAME_SIZE
                )
            )
        body = self._recv_exact(length - 16)
        try:
            return plistlib.loads(body)
        except Exception as exc:
            raise UsbmuxProtocolError(
                "payload usbmux no es un plist válido: {}".format(exc)
            ) from exc

    def _base_message(self, message_type: str) -> dict:
        """Build the base dict common to all usbmux messages."""
        return {
            "MessageType": message_type,
            "ProgName": _PROG_NAME,
            "ClientVersionString": _CLIENT_VERSION,
            "kLibUSBMuxVersion": 3,
        }

    # -- high-level operations -------------------------------------------

    def list_devices(self) -> list:
        """List USB devices currently known to usbmuxd (Normal mode).

        Returns a list of dicts with: device_id, udid, product_id,
        location_id, connection_type.
        """
        msg = self._base_message("ListDevices")
        self._send_plist(msg)
        resp = self._recv_plist()
        devices = []
        for entry in resp.get("DeviceList", []) or []:
            props = entry.get("Properties", {}) or {}
            devices.append({
                "device_id": entry.get("DeviceID"),
                "udid": props.get("SerialNumber"),
                "product_id": props.get("ProductID"),
                "location_id": props.get("LocationID"),
                "connection_type": props.get("ConnectionType"),
            })
        return devices

    def read_pair_record(self, udid: str) -> dict | None:
        """Read the pair record stored by usbmuxd for the given UDID.

        Returns the pair record dict (HostID, SystemBUID, certificates, keys)
        or None if no pairing record exists.
        """
        msg = self._base_message("ReadPairRecord")
        msg["PairRecordID"] = udid
        self._send_plist(msg)
        resp = self._recv_plist()
        data = resp.get("PairRecordData")
        if not data:
            return None
        try:
            return plistlib.loads(bytes(data))
        except Exception:
            return None

    def connect_device(self, device_id: int, port: int) -> None:
        """Switch this usbmux connection to a TCP tunnel toward the device.

        The port is sent in network byte order (big-endian) inside the plist,
        as usbmuxd expects. After a successful Result, the same socket becomes
        a direct tunnel to the device port (e.g. lockdownd).
        Raises UsbmuxConnError if usbmuxd rejects the connection.
        """
        msg = self._base_message("Connect")
        msg["DeviceID"] = device_id
        # PortNumber in network byte order: htons(port).
        msg["PortNumber"] = struct.unpack(">H", struct.pack("<H", port))[0]
        self._send_plist(msg)
        resp = self._recv_plist()
        number = resp.get("Number")
        if number != 0:
            raise UsbmuxConnError(
                "usbmuxd no pudo abrir el túnel al puerto {} "
                "(código {}).".format(port, number)
            )

    def detach_socket(self) -> socket.socket:
        """Hand off the raw socket and forget the internal reference.

        Used after connect_device() so that LockdownClient can speak directly
        with the device over the already-established tunnel.
        """
        sock = self.sock
        self.sock = None
        return sock
