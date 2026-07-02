# -*- coding: utf-8 -*-
"""lockdownd client over a usbmux tunnel (4-byte BE framing, plist, TLS).

Speaks the lockdown protocol over a socket already tunneled by usbmux.
Framing: a 4-byte big-endian length prefix followed by an XML plist payload.
Supports upgrading the session to TLS when the device requests it
(EnableSessionSSL).
"""
from __future__ import annotations

import os
import plistlib
import socket
import ssl
import struct
import tempfile

from pulseboot.domain.constants import LOCKDOWN_LABEL
from pulseboot.infrastructure.errors import (
    InvalidHostIdError,
    LockdownError,
    LockdownTlsError,
)


class LockdownClient:
    """Client for the lockdownd service on a Normal-mode iOS device.

    Speaks the lockdown protocol over a socket already tunneled by usbmux:
    4-byte big-endian length prefix + XML plist. Supports upgrading the
    session to TLS when the device requests it (EnableSessionSSL).
    """

    def __init__(self, sock: socket.socket, pair_record: dict | None) -> None:
        """Receive the tunnel socket and the device pair record."""
        self.sock: socket.socket = sock
        self.pair_record: dict = pair_record or {}
        self._ssl_sock: ssl.SSLSocket | None = None

    @property
    def _io(self) -> socket.socket | ssl.SSLSocket:
        """Return the active socket (TLS if the session is already encrypted)."""
        return self._ssl_sock if self._ssl_sock is not None else self.sock

    def close(self) -> None:
        """Close both sockets (TLS and raw) silently."""
        for s in (self._ssl_sock, self.sock):
            if s is not None:
                try:
                    s.close()
                except Exception:
                    pass  # best-effort: do not re-raise on close
        self._ssl_sock = None
        self.sock = None

    # -- lockdown framing -------------------------------------------------

    def _send(self, payload: dict) -> None:
        """Send a dict as an XML plist with a big-endian length prefix."""
        body = plistlib.dumps(payload, fmt=plistlib.FMT_XML)
        self._io.sendall(struct.pack(">I", len(body)) + body)

    def _recv_exact(self, n: int) -> bytes:
        """Read exactly n bytes from the active socket, or raise LockdownError if cut short."""
        chunks = []
        got = 0
        while got < n:
            chunk = self._io.recv(n - got)
            if not chunk:
                raise LockdownError(
                    "lockdownd cerró la conexión antes de tiempo."
                )
            chunks.append(chunk)
            got += len(chunk)
        return b"".join(chunks)

    # Maximum allowed lockdown frame payload: 16 MiB. Guards against a
    # malformed length field that would cause runaway memory allocation.
    _MAX_FRAME_SIZE: int = 16 * 1024 * 1024

    def _recv(self) -> dict:
        """Read a lockdown message and return it as a Python dict."""
        header = self._recv_exact(4)
        (length,) = struct.unpack(">I", header)
        # Validate length: zero is illegal; extremely large values indicate
        # a corrupted frame or a protocol mismatch.
        if length == 0:
            raise LockdownError(
                "framing lockdown malformado: length=0 (mensaje vacío inesperado)."
            )
        if length > self._MAX_FRAME_SIZE:
            raise LockdownError(
                "framing lockdown malformado: length={} excede el máximo permitido ({} B).".format(
                    length, self._MAX_FRAME_SIZE
                )
            )
        body = self._recv_exact(length)
        try:
            return plistlib.loads(body)
        except Exception as exc:
            raise LockdownError(
                "payload lockdown no es un plist válido: {}".format(exc)
            ) from exc

    def _request(self, payload: dict) -> dict:
        """Send a request and return the response; validate the Error field."""
        self._send(payload)
        resp = self._recv()
        if isinstance(resp, dict) and resp.get("Error"):
            raise LockdownError(
                "lockdownd respondió con error: {}".format(resp["Error"])
            )
        return resp

    # -- handshake --------------------------------------------------------

    def query_type(self) -> None:
        """Verify that lockdownd is on the other side (Request: QueryType)."""
        resp = self._request(
            {"Label": LOCKDOWN_LABEL, "Request": "QueryType"}
        )
        tipo = resp.get("Type")
        if tipo != "com.apple.mobile.lockdown":
            raise LockdownError(
                "el servicio no es lockdownd (Type={}).".format(tipo)
            )

    def start_session(self) -> None:
        """Start a lockdown session and, if requested, upgrade the connection to TLS.

        Uses HostID and SystemBUID from the pair record. If the device is not
        paired or trusted, lockdownd returns InvalidHostID, which is translated
        here to InvalidHostIdError for Application to translate to
        DeviceNotTrustedError with a user-facing message.
        """
        host_id = self.pair_record.get("HostID")
        system_buid = self.pair_record.get("SystemBUID")
        if not host_id:
            raise LockdownError(
                "no hay pair record (HostID) para este dispositivo: conéctalo y "
                "acepta el diálogo de Confiar (Trust) en la pantalla del "
                "teléfono, luego reintenta."
            )

        req: dict = {
            "Label": LOCKDOWN_LABEL,
            "Request": "StartSession",
            "HostID": host_id,
        }
        if system_buid:
            req["SystemBUID"] = system_buid

        self._send(req)
        resp = self._recv()
        if resp.get("Error"):
            err = resp["Error"]
            if err == "InvalidHostID":
                raise InvalidHostIdError(
                    "lockdownd rechazó el HostID (InvalidHostID): el dispositivo "
                    "no confía en esta Mac. Desbloquea y acepta Confiar, "
                    "luego reintenta."
                )
            raise LockdownError("StartSession falló: {}".format(err))

        if resp.get("EnableSessionSSL"):
            self._enable_ssl()

    def get_value(self, key: str | None, domain: str | None = None) -> object:
        """Read a lockdownd property via GetValue and return its Value field.

        Without domain the request carries only the key, exactly as before
        (backward compatible): public top-level keys work pre-session, without
        pairing or StartSession. Confidence: MEDIUM for that path.

        With domain, the request includes the "Domain" field. Domain reads
        (e.g. "com.apple.mobile.battery", "com.apple.disk_usage") typically
        require an active session (StartSession + TLS); the caller must open
        it first with start_session(). Confidence: UNCERTAIN — the Domain
        parameter and those domain names follow the libimobiledevice
        convention but are not verified against primary protocol sources or
        real hardware; treat the result as best-effort.

        key may be None to request every key of the domain (the device then
        returns a dict in Value). Returns None if the key/domain does not
        exist or lockdownd rejects the request (graceful degradation).
        """
        req: dict = {"Label": LOCKDOWN_LABEL, "Request": "GetValue"}
        if domain is not None:
            req["Domain"] = domain
        if key is not None:
            req["Key"] = key
        self._send(req)
        resp = self._recv()
        if isinstance(resp, dict) and resp.get("Error"):
            # Key or domain not supported in the current state; degrade to
            # None silently.
            return None
        if isinstance(resp, dict):
            return resp.get("Value")
        return None

    def _enable_ssl(self) -> None:
        """Wrap the socket in TLS using the pair record cert/key.

        The host certificate and key are written to temporary files with
        permissions 600 solely to load them into the TLS context, then deleted
        immediately in the finally block (security: no credentials on disk).

        lockdown does not use SNI or standard certificate verification, so the
        context is configured with CERT_NONE, permissive ciphers, and a low
        TLS minimum.

        Raises LockdownTlsError if the SSL handshake fails. LockdownAdapter
        must translate this to TlsHandshakeError in Application.
        """
        host_cert = self.pair_record.get("HostCertificate")
        host_key = self.pair_record.get("HostPrivateKey")
        if not host_cert or not host_key:
            raise LockdownError(
                "el pair record no trae HostCertificate/HostPrivateKey para "
                "la sesión TLS."
            )

        cert_path: str | None = None
        key_path: str | None = None
        try:
            cert_path = self._write_temp_secret(bytes(host_cert))
            key_path = self._write_temp_secret(bytes(host_key))

            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            try:
                ctx.minimum_version = ssl.TLSVersion.TLSv1
            except (AttributeError, ValueError):
                pass
            try:
                # SECLEVEL=0 habilita suites y certificados antiguos de iOS.
                ctx.set_ciphers("ALL:@SECLEVEL=0")
            except ssl.SSLError:
                try:
                    ctx.set_ciphers("DEFAULT")
                except ssl.SSLError:
                    pass
            ctx.load_cert_chain(certfile=cert_path, keyfile=key_path)

            self._ssl_sock = ctx.wrap_socket(self.sock, server_hostname=None)
        except ssl.SSLError as exc:
            raise LockdownTlsError(
                "falló el handshake TLS con lockdownd: {}".format(exc)
            ) from exc
        finally:
            # Temp files are always deleted, even if TLS fails.
            for path in (cert_path, key_path):
                if path:
                    try:
                        os.remove(path)
                    except OSError:
                        pass

    @staticmethod
    def _write_temp_secret(data: bytes) -> str:
        """Write data to a temporary file with permissions 600 and return its path."""
        fd, path = tempfile.mkstemp(prefix="pulseboot-", suffix=".pem")
        try:
            os.fchmod(fd, 0o600)
            os.write(fd, data)
        finally:
            os.close(fd)
        return path

    def _enter_recovery_attempt(self) -> dict:
        """Send EnterRecovery once and return the raw response dict.

        Does not raise on the Error field: the caller decides whether to retry
        or fail.
        """
        self._send({"Label": LOCKDOWN_LABEL, "Request": "EnterRecovery"})
        return self._recv()

    def enter_recovery(self) -> str:
        """Ask the device to enter recovery mode (Request: EnterRecovery).

        Follows the flow of the official ideviceenterrecovery tool: first
        attempts EnterRecovery WITHOUT a session; if lockdownd responds with
        SessionInactive, performs the full handshake (StartSession + TLS
        upgrade) and retries. On modern iOS the first attempt almost always
        fails with SessionInactive, so the retry-with-session path is normal.

        Returns a descriptive text of the outcome. Raises LockdownError (or
        subclasses) if lockdownd reports a different error or the retry also
        fails.
        """
        resp = self._enter_recovery_attempt()
        if isinstance(resp, dict) and resp.get("Error") == "SessionInactive":
            self.start_session()
            resp = self._enter_recovery_attempt()

        if isinstance(resp, dict) and resp.get("Error"):
            err = resp["Error"]
            if err == "InvalidHostID":
                raise InvalidHostIdError(
                    "lockdownd rechazó el HostID (InvalidHostID): el dispositivo "
                    "no confía en esta Mac. Desbloquea y acepta Confiar, "
                    "luego reintenta."
                )
            raise LockdownError(
                "lockdownd rechazó EnterRecovery: {}".format(err)
            )

        return "el dispositivo aceptó entrar a modo recuperación ({}).".format(
            resp.get("Request", "EnterRecovery")
        )
