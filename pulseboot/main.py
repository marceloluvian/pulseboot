# -*- coding: utf-8 -*-
"""Composition root for Pulseboot.

The only module that knows all layers and wires them together via dependency
injection. Instantiates Infrastructure adapters, injects them into Application
use cases, and routes to CLI or TUI based on command-line arguments.
No other package module imports from this one.

Wiring flow:
    IOKitLoader()              -> loads frameworks once
    IOKitDetector(loader)      -> implements IBootSource
    IOKitIBootGateway(loader)  -> implements IBootGateway
    IOKitUsbEnumerator(loader) -> implements UsbEnumerator
    UsbmuxAdapter()            -> implements UsbmuxPort
    LockdownAdapter()          -> implements RecoveryGateway and DeviceInfoGateway
    MacClipboard()             -> implements ClipboardPort
    DetectDevicesUseCase(...)
    DescribeDeviceUseCase(...)
    EnterRecoveryUseCase(...)
    ExitRecoveryUseCase(...)
    GuideDfuUseCase()
    ForgetDeviceUseCase(...)
    -> CliRunner or TuiApp

Public CLI contract:
    --status  [--json]  [--udid UDID]  [--no-tui]
    --enter   [--udid UDID]
    --exit    [--udid UDID]
    --lang    {es,en}
    --help
Exit codes: 0=success, 1=error, 2=best-effort failed, 130=Ctrl-C.
"""
from __future__ import annotations

import logging
import sys

# ---------------------------------------------------------------------------
# Infrastructure (solo main.py los instancia directamente)
# ---------------------------------------------------------------------------
from pulseboot.infrastructure.iokit.loader import IOKitLoader
from pulseboot.infrastructure.iokit.detector import IOKitDetector
from pulseboot.infrastructure.iokit.iboot import (
    IOKitIBootGateway,
    IOKitUsbEnumerator,
)
from pulseboot.infrastructure.usbmux.adapter import UsbmuxAdapter
from pulseboot.infrastructure.lockdown.adapter import LockdownAdapter
from pulseboot.infrastructure.clipboard.adapter import MacClipboard

# ---------------------------------------------------------------------------
# Application — casos de uso
# ---------------------------------------------------------------------------
from pulseboot.application.use_cases.detect_devices import DetectDevicesUseCase
from pulseboot.application.use_cases.describe_device import DescribeDeviceUseCase
from pulseboot.application.use_cases.enter_recovery import EnterRecoveryUseCase
from pulseboot.application.use_cases.exit_recovery import ExitRecoveryUseCase
from pulseboot.application.use_cases.guide_dfu import GuideDfuUseCase
from pulseboot.application.use_cases.forget_device import ForgetDeviceUseCase
from pulseboot.application.use_cases.check_pairing import CheckPairingUseCase
from pulseboot.application.use_cases.diagnose_device import DiagnoseDeviceUseCase
from pulseboot.application.use_cases.copy_device_id import CopyUdidUseCase

# ---------------------------------------------------------------------------
# Presentation — i18n, CLI y TUI
# ---------------------------------------------------------------------------
from pulseboot.presentation.i18n.catalog import set_lang, t
from pulseboot.presentation.cli.parser import build_parser
from pulseboot.presentation.cli.runner import CliRunner
from pulseboot.presentation.tui.app import TuiApp


def _predetect_lang(argv: list | None) -> str:
    """Detects the --lang value in raw arguments before parsing.

    Must be done before calling build_parser() so that --help text and
    the epilog already reflect the chosen language.

    Scans argv for "--lang es" or "--lang en" and their variants.
    Returns the language code found, or "es" if not specified.

    Args:
        argv: raw argument list, or None to use sys.argv[1:].

    Returns:
        "es" or "en".
    """
    raw = argv if argv is not None else sys.argv[1:]
    for i, arg in enumerate(raw):
        if arg == "--lang" and i + 1 < len(raw):
            candidate = raw[i + 1]
            if candidate in ("es", "en"):
                return candidate
        if arg.startswith("--lang="):
            candidate = arg.split("=", 1)[1]
            if candidate in ("es", "en"):
                return candidate
    return "es"


def main(argv: list | None = None) -> int:
    """Main entry point: wires the layers and routes to CLI or TUI.

    Catches KeyboardInterrupt and converts it to exit code 130 so that
    the thin entry point (recovery.py) can call sys.exit() directly.

    Args:
        argv: command-line argument list. If None, uses sys.argv.

    Returns:
        Integer exit code (0=success, 1=error, 2=best-effort, 130=Ctrl-C).
    """
    try:
        return _run(argv)
    except KeyboardInterrupt:
        print(t("main.interrupted"), file=sys.stderr)
        return 130


def _run(argv: list | None) -> int:
    """Builds infrastructure, wires use cases, and executes the requested action.

    Separated from main() so that KeyboardInterrupt handling stays clean and
    centralized without contaminating the wiring logic.

    Args:
        argv: argument list or None to use sys.argv.

    Returns:
        Integer exit code.
    """
    # Detect --lang before build_parser() so --help already shows text in
    # the selected language (help strings are generated in build_parser()
    # from the i18n catalog).
    lang = _predetect_lang(argv)
    set_lang(lang)

    parser = build_parser()
    args = parser.parse_args(argv)

    # Configure logging based on the --verbose/-v flag.
    # A handler is always added to the "pulseboot" logger to prevent
    # logging.lastResort from printing WARNING messages to stderr on every
    # polling cycle. With --verbose a DEBUG StreamHandler is used; otherwise
    # a NullHandler silences all output.
    # Debug log calls in this package never dump secrets
    # (cert/key/pair record); they only log the queried key and ok/None.
    _pkg_logger = logging.getLogger("pulseboot")
    if args.verbose:
        _handler = logging.StreamHandler(sys.stderr)
        _handler.setLevel(logging.DEBUG)
        _pkg_logger.setLevel(logging.DEBUG)
        _pkg_logger.addHandler(_handler)
    else:
        # Silence the package logger so logging.lastResort does not print
        # WARNING-level messages to stderr during every 1.5 s poll cycle.
        _pkg_logger.addHandler(logging.NullHandler())

    # -----------------------------------------------------------------------
    # Infrastructure (concrete adapters)
    # -----------------------------------------------------------------------

    # Loads IOKit and CoreFoundation once; shared across adapters.
    loader = IOKitLoader()

    # IBootSource: enumerates Apple devices in Recovery/DFU via IOKit.
    detector = IOKitDetector(loader)

    # IBootGateway: sends text commands to iBoot via IOKit control transfers.
    # Only applies to Recovery mode; DFU does not accept iBoot commands.
    iboot_gateway = IOKitIBootGateway(loader)

    # UsbEnumerator: attempts low-level USB re-enumeration (best-effort).
    # Shared between ExitRecoveryUseCase (DFU) and ForgetDeviceUseCase.
    usb_enumerator = IOKitUsbEnumerator(loader)

    # UsbmuxPort: lists connections and pair records for Normal-mode devices.
    usbmux_adapter = UsbmuxAdapter()

    # RecoveryGateway + DeviceInfoGateway: one instance serves both ports
    # via structural subtyping.
    lockdown_adapter = LockdownAdapter()

    # ClipboardPort: NSPasteboard via the Objective-C runtime (best-effort;
    # degrades to False in headless sessions without a window server).
    clipboard_adapter = MacClipboard()

    # -----------------------------------------------------------------------
    # Use cases (Application)
    # -----------------------------------------------------------------------

    detect_uc = DetectDevicesUseCase(
        usbmux_port=usbmux_adapter,
        iboot_source=detector,
    )

    # DescribeDeviceUseCase uses lockdown_adapter as DeviceInfoGateway.
    describe_uc = DescribeDeviceUseCase(
        device_info_gateway=lockdown_adapter,
    )

    # EnterRecoveryUseCase uses lockdown_adapter as RecoveryGateway.
    enter_uc = EnterRecoveryUseCase(
        usbmux_port=usbmux_adapter,
        recovery_gateway=lockdown_adapter,
    )

    # ExitRecoveryUseCase receives IBootGateway (Recovery) and UsbEnumerator (DFU).
    exit_uc = ExitRecoveryUseCase(
        iboot_gateway=iboot_gateway,
        usb_enumerator=usb_enumerator,
    )

    # GuideDfuUseCase: pure domain logic; no ports.
    guide_uc = GuideDfuUseCase()

    # ForgetDeviceUseCase: best-effort USB re-enumeration.
    forget_uc = ForgetDeviceUseCase(
        usb_enumerator=usb_enumerator,
    )

    # CheckPairingUseCase: checks whether a pair record exists for Normal-mode devices.
    # Populated on demand (not in DetectDevices); best-effort.
    check_pairing_uc = CheckPairingUseCase(usbmux_port=usbmux_adapter)

    # DiagnoseDeviceUseCase: reads lockdown GetValue fields (read-only).
    # Uses lockdown_adapter as DeviceInfoGateway (same port as DescribeDevice).
    diagnose_uc = DiagnoseDeviceUseCase(device_info_gateway=lockdown_adapter)

    # CopyUdidUseCase: copies the selected UDID to the clipboard (TUI only).
    copy_udid_uc = CopyUdidUseCase(clipboard_port=clipboard_adapter)

    # -----------------------------------------------------------------------
    # Routing: CLI vs TUI
    #   no CLI action and no --no-tui -> TUI
    #   any other case                -> CLI
    # -----------------------------------------------------------------------
    cli_action = args.status or args.enter or args.do_exit or args.diagnose or args.watch

    if not cli_action and not args.no_tui:
        # No action flags and no --no-tui: launch the interactive TUI.
        app = TuiApp(
            detect_uc=detect_uc,
            describe_uc=describe_uc,
            enter_uc=enter_uc,
            exit_uc=exit_uc,
            guide_uc=guide_uc,
            forget_uc=forget_uc,
            check_pairing_uc=check_pairing_uc,
            diagnose_uc=diagnose_uc,
            copy_udid_uc=copy_udid_uc,
        )
        return app.run()

    # CLI mode: the runner executes the action and returns the exit code.
    runner = CliRunner(
        detect_uc=detect_uc,
        describe_uc=describe_uc,
        enter_uc=enter_uc,
        exit_uc=exit_uc,
        guide_uc=guide_uc,
        forget_uc=forget_uc,
        parser=parser,
        check_pairing_uc=check_pairing_uc,
        diagnose_uc=diagnose_uc,
    )
    return runner.run(args)
