# -*- coding: utf-8 -*-
"""Infrastructure layer error hierarchy.

All Infrastructure errors extend InfrastructureError. They must never
reach Presentation; Application use-cases catch them and translate them
to ApplicationError with user-facing messages in es-MX.
"""
from __future__ import annotations

from pulseboot.domain.errors import PulsebootBaseError


class InfrastructureError(PulsebootBaseError):
    """Base error for the infrastructure layer."""


class UsbmuxConnError(InfrastructureError):
    """Could not connect to the usbmuxd socket, or the connection was dropped."""


class UsbmuxProtocolError(InfrastructureError):
    """Unexpected or malformed usbmux protocol response."""


class LockdownError(InfrastructureError):
    """Lockdown protocol error (base class)."""


class SessionInactiveError(LockdownError):
    """Transient SessionInactive error; handled internally by the adapter."""


class InvalidHostIdError(LockdownError):
    """lockdownd rejected the HostID; translated to DeviceNotTrustedError in Application."""


class LockdownTlsError(LockdownError):
    """TLS handshake with lockdownd failed; translated to TlsHandshakeError in Application.

    Risk: the system Python ssl module (LibreSSL on macOS) may be incompatible
    with older iOS TLS stacks.
    """


class UsbTransferError(InfrastructureError):
    """IOKit control transfer error.

    Note: shares the name root with ApplicationError.UsbTransferError; they are
    distinct classes in separate hierarchies. Application translates this class
    to ApplicationError.UsbTransferError with a user-facing message.
    """


class FrameworkUnavailableError(InfrastructureError):
    """IOKit or CoreFoundation could not be loaded."""
