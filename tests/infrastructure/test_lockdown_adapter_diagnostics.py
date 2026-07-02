# -*- coding: utf-8 -*-
"""Pruebas del bloque de sesión de LockdownAdapter.get_diagnostics.

Verifica, con fakes y sin hardware ni sockets reales:
    - Con pair record y sesión OK, battery/storage se llenan formateados.
    - Sin pair record, battery/storage quedan None y los campos sin sesión
      sobreviven (degradación aislada, no aborta el diagnóstico).
    - Si el handshake TLS falla, degrada igual sin lanzar.
    - Si el dominio es rechazado, battery/storage quedan None.
    - get_diagnostics nunca lanza y nunca filtra secretos del pair record
      a los logs.
    - Los helpers de formato (_format_battery/_format_storage) validan tipos.

Se ejecuta con:
    /usr/bin/python3 -m unittest discover
"""
from __future__ import annotations

import logging
import unittest
from unittest import mock

from pulseboot.infrastructure.errors import LockdownError, LockdownTlsError
from pulseboot.infrastructure.lockdown.adapter import LockdownAdapter

_UDID = "FAKE-UDID-001"
_ADAPTER_MODULE = "pulseboot.infrastructure.lockdown.adapter"
_ADAPTER_LOGGER = _ADAPTER_MODULE

# Marcador que simula material sensible del pair record; ninguna línea de log
# debe contenerlo.
_SECRET_MARKER = "SECRETO-PAIR-RECORD-NO-FILTRAR"

_BATTERY = "com.apple.mobile.battery"
_DISK = "com.apple.disk_usage"

_NO_SESSION_VALUES = {
    "ProductVersion": "18.5",
    "DeviceClass": "iPhone",
    "UniqueDeviceID": _UDID,
    "ProductType": "iPhone15,2",
    "BuildVersion": "22F82",
    "HardwareModel": "D74AP",
    "SerialNumber": "ABCD1234",
    "UniqueChipID": 0x1A2B,
    "ActivationState": "Activated",
}

_SESSION_VALUES_OK = {
    (_BATTERY, "BatteryCurrentCapacity"): 72,
    (_BATTERY, "BatteryIsCharging"): True,
    (_DISK, "TotalDiskCapacity"): 128_000_000_000,
    (_DISK, "TotalDataAvailable"): 100_000_000_000,
}


def _pair_record() -> dict:
    """Pair record falso con material marcado como secreto."""
    return {
        "HostID": "AAAAAAAA-1111-2222-3333-444444444444",
        "SystemBUID": "BBBBBBBB-5555-6666-7777-888888888888",
        "HostCertificate": (_SECRET_MARKER + "-cert").encode("utf-8"),
        "HostPrivateKey": (_SECRET_MARKER + "-key").encode("utf-8"),
    }


def _make_fakes(
    pair_record: "dict | None" = None,
    session_exc: "Exception | None" = None,
    session_values: "dict | None" = None,
    read_pair_record_exc: "Exception | None" = None,
):
    """Construye clases fake de UsbmuxClient y LockdownClient para un caso.

    Las clases devueltas se inyectan con mock.patch en el módulo del
    adaptador; registran instancias para inspección posterior.
    """

    class FakeMux:
        """UsbmuxClient falso: lista un dispositivo y entrega el pair record."""

        def __init__(self, *args, **kwargs) -> None:
            pass

        def connect(self) -> None:
            pass

        def close(self) -> None:
            pass

        def __enter__(self) -> "FakeMux":
            return self

        def __exit__(self, exc_type, exc, tb) -> None:
            pass

        def list_devices(self) -> list:
            return [{
                "device_id": 7,
                "udid": _UDID,
                "product_id": 0x12A8,
                "location_id": 0x14100000,
                "connection_type": "USB",
            }]

        def read_pair_record(self, udid: str) -> "dict | None":
            if read_pair_record_exc is not None:
                raise read_pair_record_exc
            return pair_record

        def connect_device(self, device_id: int, port: int) -> None:
            pass

        def detach_socket(self) -> object:
            return object()

    class FakeLockdown:
        """LockdownClient falso: claves sin sesión + dominios tras start_session."""

        instances: list = []

        def __init__(self, sock: object, pr: "dict | None") -> None:
            self.pair_record: dict = pr or {}
            self.session_started: bool = False
            type(self).instances.append(self)

        def close(self) -> None:
            pass

        def query_type(self) -> None:
            pass

        def start_session(self) -> None:
            if session_exc is not None:
                raise session_exc
            if not self.pair_record.get("HostID"):
                raise LockdownError("no hay pair record (HostID).")
            self.session_started = True

        def get_value(self, key: "str | None", domain: "str | None" = None) -> object:
            if domain is not None:
                # Los dominios solo responden con sesión activa.
                if not self.session_started:
                    return None
                return (session_values or {}).get((domain, key))
            return _NO_SESSION_VALUES.get(key)

    return FakeMux, FakeLockdown


def _run_diagnostics(FakeMux, FakeLockdown):
    """Ejecuta get_diagnostics con los fakes parchados en el módulo del adapter."""
    with mock.patch(_ADAPTER_MODULE + ".UsbmuxClient", FakeMux), \
            mock.patch(_ADAPTER_MODULE + ".LockdownClient", FakeLockdown):
        return LockdownAdapter().get_diagnostics(_UDID)


class TestSessionDiagnostics(unittest.TestCase):
    """Bloque de sesión de get_diagnostics: éxito y degradación aislada."""

    def test_session_ok_fills_battery_and_storage(self) -> None:
        """Con pair record y sesión OK, los campos crudos de batería y almacenamiento se llenan."""
        fakes = _make_fakes(
            pair_record=_pair_record(), session_values=_SESSION_VALUES_OK
        )
        result = _run_diagnostics(*fakes)

        self.assertIsNotNone(result)
        self.assertEqual(result.battery_level, 72)
        self.assertIs(result.is_charging, True)
        # used = 128 GB - 100 GB = 28 GB
        self.assertEqual(result.storage_used_bytes, 28_000_000_000)
        self.assertEqual(result.storage_total_bytes, 128_000_000_000)
        # Los campos sin sesión también están.
        self.assertEqual(result.product_version, "18.5")
        self.assertEqual(result.ecid, "0x1A2B")
        self.assertEqual(result.activation_state, "Activated")

    def test_not_charging_battery(self) -> None:
        """BatteryIsCharging=False produce is_charging=False."""
        values = dict(_SESSION_VALUES_OK)
        values[(_BATTERY, "BatteryIsCharging")] = False
        fakes = _make_fakes(pair_record=_pair_record(), session_values=values)

        result = _run_diagnostics(*fakes)

        self.assertIsNotNone(result)
        self.assertEqual(result.battery_level, 72)
        self.assertIs(result.is_charging, False)

    def test_no_pair_record_degrades_session_fields_only(self) -> None:
        """Sin pair record: campos de sesión quedan None; campos sin sesión sobreviven."""
        fakes = _make_fakes(pair_record=None)

        result = _run_diagnostics(*fakes)

        self.assertIsNotNone(result)
        self.assertIsNone(result.battery_level)
        self.assertIsNone(result.is_charging)
        self.assertIsNone(result.storage_used_bytes)
        self.assertIsNone(result.storage_total_bytes)
        self.assertEqual(result.product_version, "18.5")
        self.assertEqual(result.serial_number, "ABCD1234")

    def test_tls_failure_degrades_without_raising(self) -> None:
        """Fallo de handshake TLS en start_session: degrada sin lanzar."""
        fakes = _make_fakes(
            pair_record=_pair_record(),
            session_exc=LockdownTlsError("falló el handshake TLS."),
            session_values=_SESSION_VALUES_OK,
        )

        result = _run_diagnostics(*fakes)

        self.assertIsNotNone(result)
        self.assertIsNone(result.battery_level)
        self.assertIsNone(result.storage_total_bytes)
        self.assertEqual(result.product_version, "18.5")

    def test_rejected_domain_yields_none_fields(self) -> None:
        """Sesión OK pero dominio rechazado (sin valores): campos de batería/almacenamiento None."""
        fakes = _make_fakes(pair_record=_pair_record(), session_values={})

        result = _run_diagnostics(*fakes)

        self.assertIsNotNone(result)
        self.assertIsNone(result.battery_level)
        self.assertIsNone(result.storage_total_bytes)

    def test_read_pair_record_exception_is_isolated(self) -> None:
        """Si read_pair_record lanza, el diagnóstico sin sesión sobrevive."""
        fakes = _make_fakes(read_pair_record_exc=RuntimeError("usbmuxd caído"))

        result = _run_diagnostics(*fakes)

        # No devuelve None: el bloque de sesión está aislado del resto.
        self.assertIsNotNone(result)
        self.assertIsNone(result.battery_level)
        self.assertIsNone(result.storage_total_bytes)
        self.assertEqual(result.product_version, "18.5")

    def test_never_raises_on_session_failure(self) -> None:
        """get_diagnostics nunca propaga excepciones del bloque de sesión."""
        for exc in (LockdownTlsError("tls"), LockdownError("x"), OSError("socket")):
            fakes = _make_fakes(pair_record=_pair_record(), session_exc=exc)
            try:
                result = _run_diagnostics(*fakes)
            except Exception as raised:  # pragma: no cover - falla del test
                self.fail("get_diagnostics propagó {!r}".format(raised))
            self.assertIsNotNone(result)
            self.assertIsNone(result.battery_level)
            self.assertIsNone(result.storage_total_bytes)

    def test_pair_record_reference_cleared_after_call(self) -> None:
        """El adapter limpia la referencia al pair record del cliente al terminar."""
        FakeMux, FakeLockdown = _make_fakes(
            pair_record=_pair_record(), session_values=_SESSION_VALUES_OK
        )
        _run_diagnostics(FakeMux, FakeLockdown)

        self.assertTrue(FakeLockdown.instances)
        for inst in FakeLockdown.instances:
            self.assertEqual(inst.pair_record, {})


class TestNoSecretsInLogs(unittest.TestCase):
    """Los logs de debug nunca contienen material del pair record."""

    def _assert_no_secret_logged(self, fakes) -> None:
        with self.assertLogs(_ADAPTER_LOGGER, level=logging.DEBUG) as cm:
            _run_diagnostics(*fakes)
        joined = "\n".join(cm.output)
        self.assertNotIn(_SECRET_MARKER, joined)
        self.assertNotIn("HostPrivateKey", joined)

    def test_success_path_does_not_log_secrets(self) -> None:
        """Camino exitoso: solo se loguea ok/None, no valores ni secretos."""
        self._assert_no_secret_logged(
            _make_fakes(pair_record=_pair_record(), session_values=_SESSION_VALUES_OK)
        )

    def test_failure_path_does_not_log_secrets(self) -> None:
        """Camino con fallo TLS: el mensaje de la excepción no llega al log."""
        self._assert_no_secret_logged(
            _make_fakes(
                pair_record=_pair_record(),
                session_exc=LockdownTlsError(
                    "handshake con material {}".format(_SECRET_MARKER)
                ),
            )
        )


class TestParseHelpers(unittest.TestCase):
    """Validación de tipos y rangos en los helpers de parseo del adapter."""

    def test_parse_battery_valid_charging(self) -> None:
        """Porcentaje válido con carga: devuelve (level, True)."""
        self.assertEqual(LockdownAdapter._parse_battery(72, True), (72, True))

    def test_parse_battery_valid_not_charging(self) -> None:
        """Porcentaje válido sin carga: devuelve (level, False)."""
        self.assertEqual(LockdownAdapter._parse_battery(72, False), (72, False))

    def test_parse_battery_non_bool_charging_becomes_none(self) -> None:
        """is_charging queda None cuando el valor no es bool."""
        self.assertEqual(LockdownAdapter._parse_battery(0, None), (0, None))
        self.assertEqual(LockdownAdapter._parse_battery(100, "x"), (100, None))

    def test_parse_battery_invalid_capacity(self) -> None:
        """Tipos y rangos inválidos de capacidad degradan a (None, None)."""
        self.assertEqual(LockdownAdapter._parse_battery(None, True), (None, None))
        self.assertEqual(LockdownAdapter._parse_battery("72", True), (None, None))
        self.assertEqual(LockdownAdapter._parse_battery(True, True), (None, None))
        self.assertEqual(LockdownAdapter._parse_battery(-1, False), (None, None))
        self.assertEqual(LockdownAdapter._parse_battery(101, False), (None, None))

    def test_parse_storage_valid_values(self) -> None:
        """Total y disponible válidos: devuelve (used_bytes, total_bytes)."""
        used, total = LockdownAdapter._parse_storage(128_000_000_000, 100_000_000_000)
        self.assertEqual(total, 128_000_000_000)
        self.assertEqual(used, 28_000_000_000)

    def test_parse_storage_no_available(self) -> None:
        """Sin disponible: devuelve (None, total_bytes)."""
        used, total = LockdownAdapter._parse_storage(128_000_000_000, None)
        self.assertIsNone(used)
        self.assertEqual(total, 128_000_000_000)

    def test_parse_storage_available_exceeds_total(self) -> None:
        """Disponible mayor que total (inconsistente): devuelve (None, total_bytes)."""
        used, total = LockdownAdapter._parse_storage(128_000_000_000, 200_000_000_000)
        self.assertIsNone(used)
        self.assertEqual(total, 128_000_000_000)

    def test_parse_storage_invalid_total(self) -> None:
        """Total inválido degrada a (None, None)."""
        self.assertEqual(LockdownAdapter._parse_storage(None, 1), (None, None))
        self.assertEqual(LockdownAdapter._parse_storage(0, 1), (None, None))
        self.assertEqual(LockdownAdapter._parse_storage("128", 1), (None, None))
        self.assertEqual(LockdownAdapter._parse_storage(True, 1), (None, None))


if __name__ == "__main__":
    unittest.main()
