#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Thin entry point for Pulseboot.

All logic lives in the pulseboot/ package. This file is the entry point
when run directly (python3 recovery.py or ./recovery.py) and delegates to
the composition root (pulseboot/main.py).

The desktop shortcut ("Pulseboot.command") points to this file; do not
rename or move it.

Public CLI contract maintained in pulseboot/main.py:
    --status  [--json]  [--udid UDID]  [--no-tui]
    --enter   [--udid UDID]
    --exit    [--udid UDID]
    --help
Exit codes: 0=success, 1=error, 2=best-effort failed, 130=Ctrl-C.
"""
import sys

from pulseboot.main import main

if __name__ == "__main__":
    sys.exit(main())
