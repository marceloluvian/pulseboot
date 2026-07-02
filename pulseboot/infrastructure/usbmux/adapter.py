# -*- coding: utf-8 -*-
"""usbmuxd adapter implementing the UsbmuxPort.

UsbmuxAdapter wraps UsbmuxClient and translates raw usbmux protocol dicts
to domain entities (UsbConnection, PairRecord, SourceStatus). No
infrastructure-specific type (socket, plist bytes) crosses the layer boundary.

Implements UsbmuxPort via structural subtyping (no explicit inheritance).
"""
from __future__ import annotations

import logging

from pulseboot.domain.constants import LOCKDOWN_PORT
from pulseboot.domain.entities import (
    PairRecord,
    SourceStatus,
    UsbConnection,
    UsbmuxConnections,
)
from pulseboot.infrastructure.errors import InfrastructureError
from pulseboot.infrastructure.usbmux.client import UsbmuxClient

_log = logging.getLogger(__name__)


class UsbmuxAdapter:
    """usbmuxd adapter; implements UsbmuxPort via structural subtyping.

    Opens one connection to the usbmuxd AF_UNIX socket per operation (no
    persistent socket). Translates InfrastructureError to
    SourceStatus(available=False) in list_connections, or re-raises without
    translating in open_lockdown_tunnel (port contract).
    """

    # -- UsbmuxPort.list_connections ----------------------------------------

    def list_connections(self) -> UsbmuxConnections:
        """List all active usbmuxd connections and the source status.

        Never raises. If usbmuxd does not respond, returns UsbmuxConnections
        with status.available=False and an empty list.
        Records with a missing device_id or udid are silently discarded.
        """
        try:
            with UsbmuxClient() as mux:
                raw_list = mux.list_devices()
            connections = []
            for d in raw_list:
                device_id = d.get("device_id")
                udid = d.get("udid")
                if device_id is None or udid is None:
                    # Malformed usbmuxd entry; discard defensively.
                    continue
                connections.append(UsbConnection(
                    device_id=device_id,
                    udid=udid,
                    product_id=d.get("product_id"),
                    location_id=d.get("location_id"),
                    connection_type=d.get("connection_type") or "USB",
                ))
            return UsbmuxConnections(
                status=SourceStatus(name="usbmux", available=True),
                connections=connections,
            )
        except InfrastructureError as exc:
            _log.warning("usbmuxd no disponible: %s", exc)
            return UsbmuxConnections(
                status=SourceStatus(name="usbmux", available=False),
                connections=[],
            )

    # -- UsbmuxPort.read_pair_record ----------------------------------------

    def read_pair_record(self, udid: str) -> PairRecord | None:
        """Read the pair record for the device with the given UDID.

        Returns None if no pairing exists or if any step fails.
        Never raises (per UsbmuxPort contract).
        Missing required fields (HostID/cert/key) result in a defensive None.
        """
        try:
            with UsbmuxClient() as mux:
                raw = mux.read_pair_record(udid)
            if not raw:
                return None
            host_id = raw.get("HostID")
            host_cert = raw.get("HostCertificate")
            host_key = raw.get("HostPrivateKey")
            if not host_id or not host_cert or not host_key:
                _log.debug(
                    "pair record de %s incompleto (faltan HostID/cert/key).",
                    udid,
                )
                return None
            return PairRecord(
                host_id=host_id,
                system_buid=raw.get("SystemBUID"),
                host_certificate=bytes(host_cert),
                host_private_key=bytes(host_key),
            )
        except Exception as exc:
            _log.debug("error al leer pair record para %s: %s", udid, exc)
            return None

    # -- UsbmuxPort.open_lockdown_tunnel ------------------------------------

    def open_lockdown_tunnel(self, device_id: int) -> object:
        """Open a usbmux tunnel to the lockdownd port and return the raw socket.

        The returned socket is ready to speak the lockdown protocol.
        The caller is responsible for closing it.
        Raises InfrastructureError (UsbmuxConnError) if usbmuxd rejects the
        connection (not caught: port contract).
        """
        mux = UsbmuxClient()
        try:
            mux.connect()
            mux.connect_device(device_id, LOCKDOWN_PORT)
            return mux.detach_socket()
        except Exception:
            mux.close()
            raise
