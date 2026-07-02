# -*- coding: utf-8 -*-
"""Domain error hierarchy for Pulseboot.

Contains only exception definitions. Does not import any other project
layer or external library.

i18n mechanism:
    Each exception may carry an optional message_key (a key from the
    Presentation i18n catalog) and a params dict for interpolation.
    Presentation translates the key with t(message_key, **params); if
    message_key is None, it falls back to str(exc).
    Domain and Application do not import the i18n catalog; they only
    transport the key as an opaque string. This is additive: the base
    constructor still accepts only a text message (full backward compatibility).
"""
from __future__ import annotations

from typing import Optional


class PulsebootBaseError(Exception):
    """Base error class for Pulseboot.

    All project-specific exceptions inherit from this class so they can
    be caught in a single block when needed.

    Args:
        message:     Error text in es-MX (returned by str(exc)).
        message_key: i18n catalog key (error.* prefix) so that Presentation
                     can translate the message to the active language.
                     None = no key (Presentation falls back to str(exc)).
        params:      Parameters for interpolation in the key's template
                     (e.g. {"udid": "abc"} for "error.device_not_found_by_udid").
    """

    def __init__(
        self,
        message: str = "",
        *,
        message_key: Optional[str] = None,
        params: Optional[dict] = None,
    ) -> None:
        """Initializes the error with an es-MX message and an optional i18n key.

        The message is passed to Exception.__init__ so that str(exc) always
        returns the es-MX text. The message_key and params attributes are
        additive and do not change that behavior.
        """
        super().__init__(message)
        self.message_key: Optional[str] = message_key
        # Avoid shared mutability: always create a new dict.
        self.params: dict = dict(params) if params else {}


class DomainError(PulsebootBaseError):
    """Error originating in the domain layer (pure business rules).

    Indicates the operation cannot proceed due to a domain invariant,
    not an infrastructure failure.
    """


class DeviceNotFoundError(DomainError):
    """No device was found matching the specified criterion."""


class AmbiguousDeviceError(DomainError):
    """More than one device matches and disambiguation is required
    (e.g. specify --udid on the CLI)."""


class UnknownModeError(DomainError):
    """The device mode could not be determined from the idProduct."""
