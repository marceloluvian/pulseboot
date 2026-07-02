# -*- coding: utf-8 -*-
"""Return value objects for Application use cases.

Defines data structures that carry the result of best-effort operations
(ExitRecovery, ForgetDevice) using i18n keys instead of already-translated text,
so Presentation can render in the active language with t(key, **params).

Layer rule: this module does NOT import the i18n catalog (Presentation).
Keys are opaque strings; text resolution is the responsibility of Presentation.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class OperationResult:
    """Result of a best-effort use-case operation.

    Carries success state and an i18n catalog key (with interpolation parameters)
    instead of already-translated text. This lets Presentation render the message
    in the active language with:
        t(result.message_key, **result.params)

    Attributes:
        success:     True if the operation achieved its goal or emitted the
                     attempt (reenumerate); False if it failed or did not apply.
        message_key: i18n catalog key (e.g. "exit.recovery_ok").
                     Never None; always present in all catalogs.
        params:      Interpolation parameters for the template. Empty when the
                     message has no {placeholders}.
    """

    success: bool
    message_key: str
    params: dict = field(default_factory=dict)
