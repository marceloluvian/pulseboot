# -*- coding: utf-8 -*-
"""CLI argument parser for Pulseboot.

build_parser() constructs the ArgumentParser with the exact flags defined
in the public CLI contract.

Supported flags:
    --status   Print the status of connected devices.
    --json     Format --status output as JSON (requires --status).
    --enter    Enter recovery mode (requires valid pair record).
    --exit     Attempt to exit recovery or DFU mode (best-effort).
    --udid     Select device by UDID when multiple are connected.
    --no-tui   Force CLI mode; without another action shows help.
    --lang     Select interface language ("es" or "en").
    --watch    Re-detect in a loop and print only changes until Ctrl-C.
    --verbose  Enable debug messages on stderr (no secrets).
    -h/--help  Show help and exit (added automatically by argparse).

Exit codes (public contract):
    0    Success.
    1    Error (detection, entering recovery, or unexpected TUI error).
    2    Exiting recovery or DFU failed (best-effort).
    130  Interrupted by user (Ctrl-C).
"""
from __future__ import annotations

import argparse

from pulseboot.presentation.cli.formatters import APP_NAME, APP_VERSION
from pulseboot.presentation.i18n.catalog import t


def build_parser() -> argparse.ArgumentParser:
    """Constructs and returns the CLI ArgumentParser.

    Uses RawDescriptionHelpFormatter to preserve newlines in the epilog
    (exit code table). Flag text is fetched from the i18n catalog in the
    active language at call time.
    """
    description = t("cli.description", app_name=APP_NAME, app_version=APP_VERSION)
    epilog = t("cli.epilog")

    parser = argparse.ArgumentParser(
        prog="recovery.py",
        description=description,
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        add_help=True,
    )

    parser.add_argument(
        "--status",
        action="store_true",
        default=False,
        help=t("cli.flag.status"),
    )
    parser.add_argument(
        "--json",
        action="store_true",
        default=False,
        help=t("cli.flag.json"),
    )
    parser.add_argument(
        "--enter",
        action="store_true",
        default=False,
        help=t("cli.flag.enter"),
    )
    parser.add_argument(
        "--exit",
        action="store_true",
        default=False,
        dest="do_exit",
        help=t("cli.flag.exit"),
    )
    parser.add_argument(
        "--udid",
        metavar="UDID",
        default=None,
        help=t("cli.flag.udid"),
    )
    parser.add_argument(
        "--no-tui",
        action="store_true",
        default=False,
        dest="no_tui",
        help=t("cli.flag.no_tui"),
    )
    parser.add_argument(
        "--lang",
        choices=["es", "en"],
        default="es",
        metavar="{es,en}",
        help=t("cli.flag.lang"),
    )
    parser.add_argument(
        "--diagnose",
        action="store_true",
        default=False,
        help=t("cli.flag.diagnose"),
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        default=False,
        help=t("cli.flag.verbose"),
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        default=False,
        help=t("cli.flag.watch"),
    )

    return parser
