# -*- coding: utf-8 -*-
"""i18n package for the Presentation layer.

Re-exports the public catalog API:
    t(key, **params)  -- text in the active language with interpolation.
    set_lang(lang)    -- set the active language ("es" | "en").
    get_lang()        -- return the active language code.

Usage from any Presentation module:
    from pulseboot.presentation.i18n.catalog import t
"""
from pulseboot.presentation.i18n.catalog import t, set_lang, get_lang

__all__ = ["t", "set_lang", "get_lang"]
