# -*- coding: utf-8 -*-
"""i18n message catalog for the Presentation layer of Pulseboot.

Public API:
    t(key, **params)         -- returns text in the active language.
    set_lang(lang)           -- sets the active language ("es" or "en").
    get_lang()               -- returns the current active language code.
    render_error(exc)        -- translates an error via its message_key,
                               or falls back to str(exc).

Language state:
    Stored as a module variable (_lang). Only the Presentation layer
    writes it. Domain and Application do NOT import this module.

Supported languages:
    "es"  -- Latin American Spanish / Mexico (default).
    "en"  -- English.

Interpolation:
    Catalog values use str.format() syntax: {param}.
    Example: t("fmt.devices_count", count=3) -> "Dispositivos detectados: 3"

Fallback:
    If a key does not exist in the active language, "es" is tried next.
    If it is also missing from "es", "[{key}]" is returned. Never raises
    KeyError.

Error translation:
    Domain/Application exceptions may carry message_key and params.
    render_error() detects these and translates; if no key is present,
    str(exc) is used as fallback, preserving the es-MX text unchanged.
"""
from __future__ import annotations

from pulseboot.presentation.i18n.es_mx import MESSAGES as _ES
from pulseboot.presentation.i18n.en import MESSAGES as _EN

# Deferred annotation evaluation means we do not need to import 'typing' here.

# Active language for the session. Only Presentation writes this.
_lang: str = "es"

# Language to message dict map.
_CATALOGS: dict = {
    "es": _ES,
    "en": _EN,
}


def set_lang(lang: str) -> None:
    """Sets the active language for this session.

    The change is global within the process and takes effect immediately
    for all subsequent calls to t() in both TUI and CLI.

    Args:
        lang: "es" for Spanish (default) or "en" for English.
             Any other value is treated as "es".
    """
    global _lang
    _lang = lang if lang in _CATALOGS else "es"


def get_lang() -> str:
    """Returns the active language code ("es" or "en")."""
    return _lang


def t(key: str, **params: object) -> str:
    """Returns the localized text for the given key in the active language.

    Looks up the active language catalog first. If the key is not found,
    falls back to "es". If still not found, returns "[{key}]" so the
    missing key is visible on screen without crashing the TUI.

    Parameters are interpolated with str.format(**params). If interpolation
    fails (missing param key), the raw template is returned uninterpolated.

    Args:
        key:    Catalog key (e.g. "fmt.no_devices").
        params: Key-value pairs to interpolate into the template.

    Returns:
        Localized string ready to show to the user.
    """
    catalog = _CATALOGS.get(_lang, _ES)
    template = catalog.get(key)

    if template is None:
        # Fall back to Spanish if the key is missing in the active language.
        template = _ES.get(key)

    if template is None:
        # Unknown key: return a visible marker without crashing.
        return f"[{key}]"

    if not params:
        return template

    try:
        return template.format(**params)
    except (KeyError, IndexError):
        # Missing param: return the template uninterpolated.
        return template


def render_error(exc: Exception) -> str:
    """Returns the localized error text for display to the user.

    If the exception carries a message_key attribute, translates it with
    the active catalog using t(message_key, **params). Otherwise uses
    str(exc) as fallback, preserving the es-MX text unchanged.

    Never raises: if the key is missing from the catalog, t() returns
    "[key]" (guaranteed by the fallback in t()).

    Args:
        exc: any exception; project exceptions may have message_key and
             params (PulsebootBaseError and subclasses).

    Returns:
        Localized string ready to show to the user.
    """
    key = getattr(exc, "message_key", None)
    if key:
        params = getattr(exc, "params", None) or {}
        return t(key, **params)
    return str(exc)
