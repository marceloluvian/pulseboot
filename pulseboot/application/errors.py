# -*- coding: utf-8 -*-
"""Application-layer error hierarchy.

These errors translate Infrastructure exceptions into actionable, user-facing
messages. Use cases raise them; Presentation catches and displays them as-is.

Translation rule:
  InfrastructureError -> caught in Application (or in the adapter) ->
                         ApplicationError with an actionable message.
  DomainError         -> passes through to Presentation unchanged.
  ApplicationError    -> passes through to Presentation unchanged.
"""
from __future__ import annotations

from pulseboot.domain.errors import PulsebootBaseError


class ApplicationError(PulsebootBaseError):
    """Base error for the Application layer.

    All use-case operation errors inherit from this class.
    User messages must be in es-MX with correct accents.
    """


class DeviceNotPairedError(ApplicationError):
    """The device has no pair record registered on this Mac.

    Action: connect the device, unlock it, and accept Trust when the dialog
    appears on the phone screen, then retry.
    """


class DeviceNotTrustedError(ApplicationError):
    """lockdownd rejected the host HostID (InvalidHostID error).

    Action: unlock the device and accept Trust on this Mac, then retry.
    Originates from InvalidHostIdError in the Infrastructure layer.
    """


class TlsHandshakeError(ApplicationError):
    """TLS handshake between the host and lockdownd failed.

    macOS system Python uses LibreSSL; on older iOS devices it may reject the
    cipher suite even with SECLEVEL=0. Action: try a Python build linked against
    OpenSSL (e.g. Homebrew Python) or use the manual guide.
    Originates from LockdownTlsError in the Infrastructure layer.
    """


class EnterRecoveryError(ApplicationError):
    """lockdownd rejected the EnterRecovery request with a protocol error.

    Originates from LockdownError (not InvalidHostID or TLS) in Infrastructure.
    """


class IoctlUnavailableError(ApplicationError):
    """IOKit is not available in this environment.

    Raised when the IOKit or CoreFoundation frameworks could not be loaded.
    Action: use the manual button guide to exit recovery or DFU.
    Originates from FrameworkUnavailableError in the Infrastructure layer.
    """


class RecoveryCommandError(ApplicationError):
    """Error sending a text command to iBoot via IOKit.

    The control transfer was sent but the device responded with an error, or
    the device could not be located in the IOKit registry.
    Originates from InfrastructureError (non-USB-transfer) in Infrastructure.
    """


class UsbTransferError(ApplicationError):
    """USB control transfer to iBoot failed.

    Note: shares the root name with InfrastructureError.UsbTransferError but
    they belong to separate hierarchies. This class is Application-layer;
    the Infrastructure counterpart is pulseboot.infrastructure.errors.UsbTransferError.
    Originates from InfrastructureError.UsbTransferError in Infrastructure.
    """
