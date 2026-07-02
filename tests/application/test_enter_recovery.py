# -*- coding: utf-8 -*-
"""Pruebas de EnterRecoveryUseCase (application/use_cases/enter_recovery.py).

Verifica el camino feliz y todas las ramas de error: dispositivo no encontrado,
sin pair record, HostID rechazado, fallo TLS, EnterRecovery rechazado y
dispositivo ambiguo.

Sin hardware, sin sockets, sin dependencias externas.
"""
import unittest

from pulseboot.domain.entities import PairRecord, UsbConnection
from pulseboot.domain.errors import AmbiguousDeviceError, DeviceNotFoundError
from pulseboot.application.errors import (
    DeviceNotPairedError,
    DeviceNotTrustedError,
    EnterRecoveryError,
    TlsHandshakeError,
)
from tests.application.fakes.fake_recovery_gateway import FakeRecoveryGateway
from tests.application.fakes.fake_usbmux_port import FakeUsbmuxPort

from pulseboot.application.use_cases.enter_recovery import EnterRecoveryUseCase


# ---------------------------------------------------------------------------
# Helpers para construir objetos de prueba
# ---------------------------------------------------------------------------

_TUNNEL_SENTINEL = object()  # objeto opaco que simula el socket del tunel


def _usb_conn(udid: str, device_id: int = 1, location_id: int = 1000) -> UsbConnection:
    """Crea un UsbConnection USB en modo Normal."""
    return UsbConnection(
        device_id=device_id,
        udid=udid,
        product_id=0x12A8,
        location_id=location_id,
        connection_type="USB",
    )


def _pair_record(host_id: str = "host-001") -> PairRecord:
    """Crea un PairRecord minimo para pruebas."""
    return PairRecord(
        host_id=host_id,
        system_buid=None,
        host_certificate=b"fake-cert-bytes",
        host_private_key=b"fake-key-bytes",
    )


def _make_port_with_one_device(
    udid: str = "DEVICE_001",
    device_id: int = 1,
    has_pair_record: bool = True,
    raise_on_tunnel: Exception = None,
) -> FakeUsbmuxPort:
    """Configura FakeUsbmuxPort con un dispositivo Normal."""
    conn = _usb_conn(udid=udid, device_id=device_id)
    records = {udid: _pair_record()} if has_pair_record else {}
    return FakeUsbmuxPort(
        connections=[conn],
        pair_records=records,
        tunnel_socket=_TUNNEL_SENTINEL,
        raise_on_tunnel=raise_on_tunnel,
    )


# ---------------------------------------------------------------------------
# Camino feliz
# ---------------------------------------------------------------------------

class TestEnterRecoveryHappyPath(unittest.TestCase):
    """Camino exitoso: un dispositivo Normal, par record presente, gateway OK."""

    def test_enter_recovery_exitoso(self):
        """Un dispositivo Normal confiado -> execute() no lanza y llama al gateway."""
        port = _make_port_with_one_device(udid="DEVICE_001")
        gateway = FakeRecoveryGateway()
        uc = EnterRecoveryUseCase(usbmux_port=port, recovery_gateway=gateway)

        uc.execute()  # no debe lanzar

        # El gateway recibio exactamente una llamada.
        self.assertEqual(len(gateway.enter_calls), 1)

    def test_tunnel_abierto_con_device_id_correcto(self):
        """El tunel se abre usando el device_id del dispositivo seleccionado."""
        port = _make_port_with_one_device(udid="DEVICE_001", device_id=42)
        gateway = FakeRecoveryGateway()
        uc = EnterRecoveryUseCase(usbmux_port=port, recovery_gateway=gateway)

        uc.execute()

        self.assertIn(42, port.tunnel_calls)

    def test_seleccion_por_udid_con_dos_dispositivos(self):
        """Con dos dispositivos, --udid correcto selecciona el segundo; el gateway se llama."""
        conn1 = _usb_conn(udid="DEVICE_001", device_id=1, location_id=1000)
        conn2 = _usb_conn(udid="DEVICE_002", device_id=2, location_id=2000)
        pair2 = _pair_record(host_id="host-002")
        port = FakeUsbmuxPort(
            connections=[conn1, conn2],
            pair_records={"DEVICE_002": pair2},
            tunnel_socket=_TUNNEL_SENTINEL,
        )
        gateway = FakeRecoveryGateway()
        uc = EnterRecoveryUseCase(usbmux_port=port, recovery_gateway=gateway)

        uc.execute(udid="DEVICE_002")

        self.assertEqual(len(gateway.enter_calls), 1)
        # El tunel se abrio con el device_id del segundo dispositivo.
        self.assertIn(2, port.tunnel_calls)


# ---------------------------------------------------------------------------
# Ramas de error: pair record
# ---------------------------------------------------------------------------

class TestEnterRecoveryPairRecord(unittest.TestCase):
    """Errores relacionados con el par record del dispositivo."""

    def test_sin_pair_record_lanza_device_not_paired(self):
        """Dispositivo sin pair record -> DeviceNotPairedError."""
        port = _make_port_with_one_device(has_pair_record=False)
        uc = EnterRecoveryUseCase(usbmux_port=port, recovery_gateway=FakeRecoveryGateway())

        with self.assertRaises(DeviceNotPairedError):
            uc.execute()


# ---------------------------------------------------------------------------
# Ramas de error: gateway (lockdown)
# ---------------------------------------------------------------------------

class TestEnterRecoveryGatewayErrors(unittest.TestCase):
    """El caso de uso propaga correctamente los ApplicationError del gateway."""

    def test_device_not_trusted_error_se_propaga(self):
        """Gateway lanza DeviceNotTrustedError (InvalidHostID) -> se propaga sin envolver."""
        error = DeviceNotTrustedError("lockdownd rechazo el HostID")
        port = _make_port_with_one_device()
        uc = EnterRecoveryUseCase(
            usbmux_port=port,
            recovery_gateway=FakeRecoveryGateway(raise_on_enter=error),
        )

        with self.assertRaises(DeviceNotTrustedError):
            uc.execute()

    def test_tls_handshake_error_se_propaga(self):
        """Gateway lanza TlsHandshakeError (D-M2) -> se propaga al llamador."""
        error = TlsHandshakeError("fallo el handshake TLS con lockdownd")
        port = _make_port_with_one_device()
        uc = EnterRecoveryUseCase(
            usbmux_port=port,
            recovery_gateway=FakeRecoveryGateway(raise_on_enter=error),
        )

        with self.assertRaises(TlsHandshakeError):
            uc.execute()

    def test_enter_recovery_error_se_propaga(self):
        """Gateway lanza EnterRecoveryError -> se propaga al llamador."""
        error = EnterRecoveryError("lockdownd rechazo EnterRecovery")
        port = _make_port_with_one_device()
        uc = EnterRecoveryUseCase(
            usbmux_port=port,
            recovery_gateway=FakeRecoveryGateway(raise_on_enter=error),
        )

        with self.assertRaises(EnterRecoveryError):
            uc.execute()


# ---------------------------------------------------------------------------
# Ramas de error: seleccion de dispositivo
# ---------------------------------------------------------------------------

class TestEnterRecoveryDeviceSelection(unittest.TestCase):
    """Errores de seleccion: sin dispositivos o varios sin udid."""

    def test_sin_dispositivos_lanza_device_not_found(self):
        """Sin dispositivos conectados -> DeviceNotFoundError."""
        port = FakeUsbmuxPort(connections=[])
        uc = EnterRecoveryUseCase(usbmux_port=port, recovery_gateway=FakeRecoveryGateway())

        with self.assertRaises(DeviceNotFoundError):
            uc.execute()

    def test_dos_dispositivos_sin_udid_lanza_ambiguous(self):
        """Dos dispositivos Normal sin --udid -> AmbiguousDeviceError."""
        conn1 = _usb_conn(udid="DEVICE_001", device_id=1)
        conn2 = _usb_conn(udid="DEVICE_002", device_id=2)
        pair1 = _pair_record(host_id="h1")
        pair2 = _pair_record(host_id="h2")
        port = FakeUsbmuxPort(
            connections=[conn1, conn2],
            pair_records={"DEVICE_001": pair1, "DEVICE_002": pair2},
            tunnel_socket=_TUNNEL_SENTINEL,
        )
        uc = EnterRecoveryUseCase(usbmux_port=port, recovery_gateway=FakeRecoveryGateway())

        with self.assertRaises(AmbiguousDeviceError):
            uc.execute()

    def test_udid_inexistente_lanza_device_not_found(self):
        """--udid que no corresponde a ningun dispositivo -> DeviceNotFoundError."""
        conn = _usb_conn(udid="DEVICE_001", device_id=1)
        port = FakeUsbmuxPort(
            connections=[conn],
            pair_records={"DEVICE_001": _pair_record()},
            tunnel_socket=_TUNNEL_SENTINEL,
        )
        uc = EnterRecoveryUseCase(usbmux_port=port, recovery_gateway=FakeRecoveryGateway())

        with self.assertRaises(DeviceNotFoundError):
            uc.execute(udid="UDID_INEXISTENTE")

    def test_fallo_al_abrir_tunel_lanza_enter_recovery_error(self):
        """InfrastructureError en open_lockdown_tunnel -> se envuelve en EnterRecoveryError."""
        from pulseboot.domain.errors import PulsebootBaseError
        # Simula que usbmux rechaza la conexion al intentar abrir el tunel.
        error_infra = PulsebootBaseError("usbmux rechazo la conexion al tunel")
        conn = _usb_conn(udid="DEVICE_001", device_id=1)
        port = FakeUsbmuxPort(
            connections=[conn],
            pair_records={"DEVICE_001": _pair_record()},
            tunnel_socket=_TUNNEL_SENTINEL,
            raise_on_tunnel=error_infra,
        )
        uc = EnterRecoveryUseCase(usbmux_port=port, recovery_gateway=FakeRecoveryGateway())

        with self.assertRaises(EnterRecoveryError):
            uc.execute()


if __name__ == "__main__":
    unittest.main()
