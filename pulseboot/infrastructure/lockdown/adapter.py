# -*- coding: utf-8 -*-
"""Adapter for lockdownd implementing RecoveryGateway and DeviceInfoGateway.

LockdownAdapter orchestrates UsbmuxClient and LockdownClient to expose two
Application ports:
  - RecoveryGateway.enter_recovery: speaks lockdown over an open tunnel and
    sends EnterRecovery with the SessionInactive->retry flow.
  - DeviceInfoGateway.get_product_type: reads ProductType from lockdownd
    without session/TLS/pairing (best-effort; returns None on any failure).
  - DeviceInfoGateway.get_diagnostics: reads public keys without a session
    and then, best-effort, battery/storage domains over a lockdown session
    (StartSession + TLS with the usbmuxd pair record); never raises.

Error translations:
  InvalidHostIdError  -> DeviceNotTrustedError
  LockdownTlsError    -> TlsHandshakeError
  LockdownError       -> EnterRecoveryError

Implements both ports via structural subtyping (no explicit inheritance).
"""
from __future__ import annotations

import logging

from pulseboot.application.errors import (
    DeviceNotTrustedError,
    EnterRecoveryError,
    TlsHandshakeError,
)
from pulseboot.domain.constants import LOCKDOWN_PORT
from pulseboot.domain.entities import DeviceDiagnostics, PairRecord
from pulseboot.infrastructure.errors import (
    InvalidHostIdError,
    LockdownError,
    LockdownTlsError,
)
from pulseboot.infrastructure.lockdown.client import LockdownClient
from pulseboot.infrastructure.usbmux.client import UsbmuxClient

_log = logging.getLogger(__name__)


class LockdownAdapter:
    """Lockdownd adapter; implements RecoveryGateway and DeviceInfoGateway.

    A single instance satisfies both ports via structural subtyping. The
    composition root injects the same instance into EnterRecoveryUseCase and
    DescribeDeviceUseCase.
    """

    # -- RecoveryGateway.enter_recovery ------------------------------------

    def enter_recovery(self, tunnel_socket: object, pair_record: PairRecord) -> None:
        """Speak lockdown over tunnel_socket and send EnterRecovery.

        The socket is already tunneled to lockdownd via usbmux; this method
        only handles the lockdown protocol (4-byte BE framing + XML plist).
        The SessionInactive -> StartSession+TLS -> retry flow is handled
        internally by LockdownClient.enter_recovery().

        Translates InfrastructureErrors to ApplicationErrors:
          InvalidHostIdError -> DeviceNotTrustedError
          LockdownTlsError   -> TlsHandshakeError
          LockdownError      -> EnterRecoveryError
        """
        pr_dict = {
            "HostID": pair_record.host_id,
            "SystemBUID": pair_record.system_buid,
            "HostCertificate": pair_record.host_certificate,
            "HostPrivateKey": pair_record.host_private_key,
        }
        lockdown = LockdownClient(tunnel_socket, pr_dict)
        try:
            lockdown.query_type()
            lockdown.enter_recovery()
        except InvalidHostIdError as exc:
            raise DeviceNotTrustedError(
                "lockdownd rechazó el HostID del host: desbloquea el dispositivo "
                "y acepta Confiar en esta Mac, luego reintenta.",
                message_key="error.device_not_trusted",
            ) from exc
        except LockdownTlsError as exc:
            raise TlsHandshakeError(
                "falló el handshake TLS con lockdownd. El Python del sistema "
                "(LibreSSL) puede no ser compatible con este dispositivo; "
                "prueba con un Python compilado contra OpenSSL.",
                message_key="error.tls_handshake",
            ) from exc
        except LockdownError as exc:
            raise EnterRecoveryError(
                "lockdownd rechazó EnterRecovery: {}".format(exc),
                message_key="error.enter_recovery_rejected",
                params={"detail": str(exc)},
            ) from exc
        except Exception as exc:
            # Catch raw OS-level errors (e.g. OSError, socket timeout from
            # wrap_socket) that slipped past the specific lockdown handlers.
            # Translate to EnterRecoveryError so Presentation never sees a
            # raw exception.
            raise EnterRecoveryError(
                "error inesperado al intentar entrar a recovery: {}".format(exc),
                message_key="error.enter_recovery_unexpected",
                params={"detail": str(exc)},
            ) from exc
        finally:
            lockdown.close()

    # -- DeviceInfoGateway.get_product_type --------------------------------

    def get_product_type(self, udid: str) -> str | None:
        """Return the ProductType of a Normal-mode device via lockdown GetValue.

        Reads the value WITHOUT session/TLS/pairing. Best-effort (confidence:
        MEDIUM): if the query fails for any reason, returns None without
        re-raising.

        Internal flow:
          1) ListDevices in usbmux to resolve device_id for the given UDID.
          2) Connect to the lockdownd port.
          3) QueryType + GetValue("ProductType").
        """
        try:
            # Step 1: resolve device_id from UDID in usbmux.
            with UsbmuxClient() as mux:
                raw_devices = mux.list_devices()
            device_id = None
            for d in raw_devices:
                if d.get("udid") == udid:
                    device_id = d.get("device_id")
                    break
            if device_id is None:
                _log.debug(
                    "get_product_type: device_id no encontrado para udid=%s.",
                    udid,
                )
                return None

            # Step 2: open tunnel to the lockdownd port.
            mux2 = UsbmuxClient()
            try:
                mux2.connect()
                mux2.connect_device(device_id, LOCKDOWN_PORT)
                sock = mux2.detach_socket()
            except Exception:
                mux2.close()
                raise

            # Step 3: read ProductType without session or TLS.
            # An empty pair_record is correct: GetValue does not need it for
            # public keys.
            lockdown = LockdownClient(sock, {})
            try:
                lockdown.query_type()
                value = lockdown.get_value("ProductType")
                if isinstance(value, str) and value:
                    return value
                return None
            finally:
                lockdown.close()

        except Exception as exc:
            # Any infrastructure failure degrades to None without propagating
            # (absence of a commercial name is data, not an error).
            _log.debug(
                "get_product_type para udid=%s falló (best-effort): %s",
                udid,
                exc,
            )
            return None

    # -- DeviceInfoGateway.get_diagnostics ----------------------------------

    # Lockdown domains queried over an active session for the diagnostics
    # battery and storage fields. Confidence: UNCERTAIN — the GetValue
    # "Domain" parameter and these domain names follow the libimobiledevice
    # (ideviceinfo) convention but are NOT verified against primary protocol
    # sources or real hardware yet. Best-effort only; never advertised as
    # functional until validated and documented in the technical reference.
    _BATTERY_DOMAIN: str = "com.apple.mobile.battery"
    _DISK_USAGE_DOMAIN: str = "com.apple.disk_usage"

    def get_diagnostics(self, udid: str) -> DeviceDiagnostics | None:
        """Read several lockdownd keys and return a DeviceDiagnostics instance.

        Opens ONE connection to lockdownd and calls GetValue for each key.
        High-confidence keys (ProductVersion, DeviceClass, UniqueDeviceID) are
        documented as public/no-session in the lockdown protocol.
        Medium-confidence keys (ProductType, BuildVersion, HardwareModel,
        SerialNumber) are best-effort: if lockdownd rejects them, each
        degrades to None without aborting the others.

        ECID (UniqueChipID) and ActivationState are attempted without a session
        (confidence: UNCERTAIN; typical of ideviceinfo, NOT verified against
        primary protocol sources). They may be None if lockdownd does not expose
        them without a session or if behavior varies across iOS versions.

        Battery and storage are attempted over a lockdown session
        (StartSession + TLS with the usbmuxd pair record) reading the
        _BATTERY_DOMAIN and _DISK_USAGE_DOMAIN domains. That whole block is
        best-effort and isolated (confidence: UNCERTAIN, pending hardware
        validation): if there is no pair record, the TLS handshake fails, or
        the device rejects the domain, both fields degrade to None without
        affecting the keys already read without a session. The session reads
        run AFTER the no-session reads because start_session() upgrades the
        same socket to TLS.

        Never raises: returns None on any infrastructure failure.
        """
        try:
            # Step 1: resolve device_id from UDID in usbmux.
            with UsbmuxClient() as mux:
                raw_devices = mux.list_devices()
            device_id = None
            for d in raw_devices:
                if d.get("udid") == udid:
                    device_id = d.get("device_id")
                    break
            if device_id is None:
                _log.debug(
                    "get_diagnostics: device_id no encontrado para udid=%s.",
                    udid,
                )
                return None

            # Step 2: open tunnel to the lockdownd port.
            mux2 = UsbmuxClient()
            try:
                mux2.connect()
                mux2.connect_device(device_id, LOCKDOWN_PORT)
                sock = mux2.detach_socket()
            except Exception:
                mux2.close()
                raise

            # Step 3: read keys without session or TLS.
            # An empty pair_record is correct for GetValue of public keys.
            lockdown = LockdownClient(sock, {})
            try:
                lockdown.query_type()

                def _read(key: str) -> "str | None":
                    """Read a string key from lockdownd; discard non-strings and None."""
                    try:
                        val = lockdown.get_value(key)
                        if isinstance(val, str) and val:
                            _log.debug("leyendo %s... ok", key)
                            return val
                        _log.debug(
                            "leyendo %s... None (tipo no esperado: %s)",
                            key,
                            type(val).__name__,
                        )
                        return None
                    except Exception as exc:
                        _log.debug("leyendo %s... None (excepcion: %s)", key, exc)
                        return None

                def _read_ecid() -> "str | None":
                    """Read UniqueChipID (integer) and convert it to "0x%X".

                    lockdownd returns UniqueChipID as int, not str; _read would
                    discard it. The coercion is done here without modifying
                    _read's str filter for the other keys.
                    Best-effort/UNCERTAIN; see get_diagnostics docstring.
                    """
                    try:
                        val = lockdown.get_value("UniqueChipID")
                        if isinstance(val, int):
                            _log.debug("leyendo UniqueChipID... ok")
                            return "0x%X" % val
                        _log.debug(
                            "leyendo UniqueChipID... None (tipo no esperado: %s)",
                            type(val).__name__,
                        )
                        return None
                    except Exception as exc:
                        _log.debug(
                            "leyendo UniqueChipID... None (excepcion: %s)", exc
                        )
                        return None

                # Confidence: HIGH (documented as public keys in the lockdown protocol).
                product_version = _read("ProductVersion")
                device_class = _read("DeviceClass")
                unique_device_id = _read("UniqueDeviceID")

                # Confidence: MEDIUM (commonly public but not explicitly
                # documented in primary sources; best-effort).
                product_type = _read("ProductType")
                build_version = _read("BuildVersion")
                hardware_model = _read("HardwareModel")
                serial_number = _read("SerialNumber")

                # Confidence: UNCERTAIN (best-effort, no session — not verified
                # in primary sources):
                # UniqueChipID as int -> hex; ActivationState as string.
                # May be None if lockdownd does not expose them without a session.
                ecid = _read_ecid()
                activation_state = _read("ActivationState")

                # Session block (best-effort, isolated). Must stay AFTER the
                # no-session reads: once the session starts, the socket is TLS.
                battery_level, is_charging, storage_used_bytes, storage_total_bytes = (
                    self._read_session_diagnostics(udid, lockdown)
                )

                return DeviceDiagnostics(
                    product_version=product_version,
                    device_class=device_class,
                    unique_device_id=unique_device_id,
                    product_type=product_type,
                    build_version=build_version,
                    hardware_model=hardware_model,
                    serial_number=serial_number,
                    battery_level=battery_level,
                    is_charging=is_charging,
                    storage_used_bytes=storage_used_bytes,
                    storage_total_bytes=storage_total_bytes,
                    ecid=ecid,
                    activation_state=activation_state,
                )
            finally:
                lockdown.close()

        except Exception as exc:
            _log.debug(
                "get_diagnostics para udid=%s falló (best-effort): %s",
                udid,
                exc,
            )
            return None

    def _read_session_diagnostics(
        self, udid: str, lockdown: LockdownClient
    ) -> "tuple[int | None, bool | None, int | None, int | None]":
        """Best-effort read of battery and storage values over a lockdown session.

        Fetches the pair record from usbmuxd, hands it to the already-open
        LockdownClient, starts the session (StartSession + TLS upgrade on the
        same socket) and queries the battery and disk-usage domains. The
        whole block is isolated: any failure — no pair record, untrusted
        host (InvalidHostID), TLS handshake error, rejected domain/key —
        degrades to (None, None, None, None) WITHOUT raising, so the fields
        already read without a session survive. Confidence: UNCERTAIN (domains
        not verified against primary sources or hardware).

        Returns (battery_level, is_charging, storage_used_bytes, storage_total_bytes).

        Security: the pair record lives only in memory for the duration of
        this call and the reference is cleared in finally; the TLS handshake
        reuses LockdownClient's ephemeral cert/key dump (mode 600, deleted
        in finally). Log lines carry only ok/None and exception types, never
        credentials or values.
        """
        try:
            with UsbmuxClient() as mux:
                pair_record = mux.read_pair_record(udid)
            if not pair_record:
                _log.debug(
                    "diagnóstico con sesión: sin pair record; se omite."
                )
                return (None, None, None, None)

            lockdown.pair_record = pair_record
            lockdown.start_session()

            battery_level, is_charging = self._parse_battery(
                lockdown.get_value(
                    "BatteryCurrentCapacity", domain=self._BATTERY_DOMAIN
                ),
                lockdown.get_value(
                    "BatteryIsCharging", domain=self._BATTERY_DOMAIN
                ),
            )
            storage_used_bytes, storage_total_bytes = self._parse_storage(
                lockdown.get_value(
                    "TotalDiskCapacity", domain=self._DISK_USAGE_DOMAIN
                ),
                lockdown.get_value(
                    "TotalDataAvailable", domain=self._DISK_USAGE_DOMAIN
                ),
            )
            _log.debug(
                "diagnóstico con sesión: battery=%s, storage=%s",
                "ok" if battery_level is not None else "None",
                "ok" if storage_total_bytes is not None else "None",
            )
            return (battery_level, is_charging, storage_used_bytes, storage_total_bytes)
        except Exception as exc:
            # Only the exception type is logged: messages could reference
            # session internals and this block must never leak secrets.
            _log.debug(
                "diagnóstico con sesión falló (best-effort): %s",
                type(exc).__name__,
            )
            return (None, None, None, None)
        finally:
            # Drop the credentials reference; the caller closes the client.
            lockdown.pair_record = {}

    @staticmethod
    def _parse_battery(capacity: object, charging: object) -> "tuple[int | None, bool | None]":
        """Parse battery capacity and charging flag from lockdown domain values.

        Returns (level, is_charging) where level is the integer percentage (0-100)
        from BatteryCurrentCapacity. Returns (None, None) when capacity is
        missing, wrong type, or out of range (honest degradation).
        """
        if isinstance(capacity, bool) or not isinstance(capacity, int):
            return (None, None)
        if not 0 <= capacity <= 100:
            return (None, None)
        is_charging: "bool | None" = charging if isinstance(charging, bool) else None
        return (capacity, is_charging)

    @staticmethod
    def _parse_storage(total: object, available: object) -> "tuple[int | None, int | None]":
        """Parse disk capacity values from lockdown domain values.

        total is TotalDiskCapacity and available is TotalDataAvailable, both
        in bytes as returned by the disk-usage domain. Returns
        (used_bytes, total_bytes) where used_bytes = total - available.
        Returns (None, total_bytes) when available is missing or inconsistent.
        Returns (None, None) when total is unusable.
        """
        def _as_bytes(value: object) -> "int | None":
            if isinstance(value, bool) or not isinstance(value, int):
                return None
            return value if value >= 0 else None

        total_bytes = _as_bytes(total)
        if total_bytes is None or total_bytes <= 0:
            return (None, None)

        available_bytes = _as_bytes(available)
        if available_bytes is None or available_bytes > total_bytes:
            return (None, total_bytes)

        used_bytes = total_bytes - available_bytes
        return (used_bytes, total_bytes)
