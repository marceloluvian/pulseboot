# -*- coding: utf-8 -*-
"""CLI runner for Pulseboot.

CliRunner receives use cases already built by the composition root
and executes the action chosen by the user via parser flags.
Returns an integer exit code for the entry point to pass to sys.exit().

Injection form:
    runner = CliRunner(
        detect_uc   = DetectDevicesUseCase(...),
        describe_uc = DescribeDeviceUseCase(...),
        enter_uc    = EnterRecoveryUseCase(...),
        exit_uc     = ExitRecoveryUseCase(...),
        guide_uc    = GuideDfuUseCase(),
        forget_uc   = ForgetDeviceUseCase(...),
        parser      = build_parser(),
    )
    code = runner.run(args)

Exit codes:
    0   Success.
    1   Error (detection, entering recovery, or any unexpected error).
    2   Exiting recovery or DFU failed (best-effort).

Exit code 130 (Ctrl-C) is handled by the entry point (recovery.py)
by catching KeyboardInterrupt before calling run().
"""
from __future__ import annotations

import argparse
import dataclasses
import datetime
import json
import sys
import time
from dataclasses import dataclass
from typing import Any, List, Optional

from pulseboot.domain.entities import DetectionResult, PhysicalDevice
from pulseboot.domain.enums import DeviceMode
from pulseboot.domain.errors import AmbiguousDeviceError, DeviceNotFoundError
from pulseboot.domain.rules import pick_device
from pulseboot.application.errors import (
    ApplicationError,
    DeviceNotPairedError,
    DeviceNotTrustedError,
    TlsHandshakeError,
)
from pulseboot.presentation.cli.formatters import (
    format_device_json,
    format_device_text,
    format_diagnostics_json,
    format_diagnostics_text,
    display_product,
)
from pulseboot.presentation.guides import manual_exit_guide
from pulseboot.presentation.i18n.catalog import t, render_error


# Polling interval for --watch mode (seconds).
_WATCH_INTERVAL: float = 2.0


@dataclass(frozen=True)
class WatchEvent:
    """A single change detected between two consecutive detections in watch mode.

    Attributes:
        event_type:  "connected", "disconnected", or "mode_changed".
        device:      The PhysicalDevice involved in the change.
        mode_before: Previous mode; None for "connected" events.
        mode_after:  New mode; None for "disconnected" events.
    """

    event_type: str
    device: Any  # PhysicalDevice
    mode_before: Optional[DeviceMode]
    mode_after: Optional[DeviceMode]


def _device_key(dev: PhysicalDevice) -> tuple:
    """Returns a stable identity key for a PhysicalDevice.

    Uses (udid, location_id) so that DFU devices (no UDID) are still
    tracked via their USB location. Two detections with the same key
    are considered to be the same physical device.
    """
    return (dev.udid, dev.location_id)


def diff_detection_results(
    prev: DetectionResult,
    curr: DetectionResult,
    udid_filter: Optional[str] = None,
) -> List[WatchEvent]:
    """Pure function: compares two DetectionResult snapshots and returns change events.

    Detects three kinds of changes per device (identified by UDID + location_id):
        - "connected":    present in curr but not in prev.
        - "disconnected": present in prev but not in curr.
        - "mode_changed": present in both but with a different DeviceMode.

    Args:
        prev:        DetectionResult from the previous polling cycle.
        curr:        DetectionResult from the current polling cycle.
        udid_filter: when not None, only events for the device with this UDID
                     are returned. Matches against PhysicalDevice.udid.

    Returns:
        Ordered list of WatchEvent (connected before mode_changed before
        disconnected, within each group preserving device order).
    """
    prev_map: dict = {_device_key(d): d for d in prev.devices}
    curr_map: dict = {_device_key(d): d for d in curr.devices}

    prev_keys = set(prev_map)
    curr_keys = set(curr_map)

    events: List[WatchEvent] = []

    # Newly connected.
    for key in curr_keys - prev_keys:
        dev = curr_map[key]
        if udid_filter is not None and dev.udid != udid_filter:
            continue
        events.append(WatchEvent(
            event_type="connected",
            device=dev,
            mode_before=None,
            mode_after=dev.mode,
        ))

    # Mode changed.
    for key in prev_keys & curr_keys:
        old_dev = prev_map[key]
        new_dev = curr_map[key]
        if old_dev.mode != new_dev.mode:
            if udid_filter is not None and new_dev.udid != udid_filter:
                continue
            events.append(WatchEvent(
                event_type="mode_changed",
                device=new_dev,
                mode_before=old_dev.mode,
                mode_after=new_dev.mode,
            ))

    # Disconnected.
    for key in prev_keys - curr_keys:
        dev = prev_map[key]
        if udid_filter is not None and dev.udid != udid_filter:
            continue
        events.append(WatchEvent(
            event_type="disconnected",
            device=dev,
            mode_before=dev.mode,
            mode_after=None,
        ))

    return events


def _watch_device_label(dev: PhysicalDevice) -> str:
    """Returns a human-readable label for a device in watch output.

    Prefers UDID; falls back to location_id hex; then to '(desconocido)'.
    """
    if dev.udid:
        return dev.udid
    if dev.location_id is not None:
        return f"loc:0x{dev.location_id:08X}"
    return "(desconocido)"


def _watch_timestamp() -> str:
    """Returns the current local time as HH:MM:SS for watch event output."""
    return datetime.datetime.now().strftime("%H:%M:%S")


class CliRunner:
    """Executor for CLI actions.

    Receives injected use cases (the composition root is responsible for
    constructing them). Each CLI action delegates to the corresponding use
    case and formats output without containing business logic.
    """

    def __init__(
        self,
        detect_uc: Any,
        describe_uc: Any,
        enter_uc: Any,
        exit_uc: Any,
        guide_uc: Any,
        forget_uc: Any,
        parser: argparse.ArgumentParser,
        check_pairing_uc: Optional[Any] = None,
        diagnose_uc: Optional[Any] = None,
    ) -> None:
        """Initializes the runner with the injected use cases and parser.

        Args:
            detect_uc:        DetectDevicesUseCase already built.
            describe_uc:      DescribeDeviceUseCase already built.
            enter_uc:         EnterRecoveryUseCase already built.
            exit_uc:          ExitRecoveryUseCase already built.
            guide_uc:         GuideDfuUseCase already built.
            forget_uc:        ForgetDeviceUseCase already built.
            parser:           ArgumentParser returned by build_parser().
            check_pairing_uc: CheckPairingUseCase already built.
                              None = disabled (backward compatibility).
            diagnose_uc:      DiagnoseDeviceUseCase already built.
                              None = disabled (backward compatibility).
        """
        self._detect_uc = detect_uc
        self._describe_uc = describe_uc
        self._enter_uc = enter_uc
        self._exit_uc = exit_uc
        self._guide_uc = guide_uc
        self._forget_uc = forget_uc
        self._parser = parser
        self._check_pairing_uc = check_pairing_uc
        self._diagnose_uc = diagnose_uc

    # ------------------------------------------------------------------
    # Entry point
    # ------------------------------------------------------------------

    def run(self, args: argparse.Namespace) -> int:
        """Executes the action indicated by the flags and returns the exit code.

        Args:
            args: result of parser.parse_args().

        Returns:
            Integer exit code (0=success, 1=error, 2=best-effort failed).
        """
        if args.status:
            return self._do_status(args)

        if args.enter:
            return self._do_enter(args)

        if args.do_exit:
            return self._do_exit(args)

        if args.diagnose:
            return self._do_diagnose(args)

        if args.watch:
            return self._do_watch(args)

        # --no-tui with no other action: show help.
        if args.no_tui:
            self._parser.print_help()
            return 0

        # No action flags: show help.
        self._parser.print_help()
        return 0

    # ------------------------------------------------------------------
    # Action --status
    # ------------------------------------------------------------------

    def _do_status(self, args: argparse.Namespace) -> int:
        """Detects devices, enriches them, and formats the output.

        For devices in Normal mode, invokes DescribeDeviceUseCase to obtain
        product_type and product_name before formatting. Downed sources are
        emitted as warnings to stderr.

        Returns:
            0 always (a downed source is a warning, not a fatal error).
        """
        try:
            result = self._detect_uc.execute()
        except Exception as exc:
            print(
                t("runner.error.detect", exc=exc),
                file=sys.stderr,
            )
            return 1

        # Downed-source warnings to stderr.
        for src in result.sources:
            if not src.available and src.detail:
                _print_wrapped(
                    t("runner.warn.source", detail=src.detail),
                    prefix="",
                    file=sys.stderr,
                )

        # Enrich Normal devices with product_type/product_name and pairing status.
        enriched: list = []
        for dev in result.devices:
            if dev.mode == DeviceMode.NORMAL:
                dev = self._describe_uc.execute(dev)
                # Check pair record only if the use case is available.
                if self._check_pairing_uc is not None:
                    dev = self._check_pairing_uc.execute(dev)
            enriched.append(dev)

        enriched_result = dataclasses.replace(result, devices=enriched)

        if args.json:
            print(format_device_json(enriched_result))
        else:
            print(format_device_text(enriched_result))

        return 0

    # ------------------------------------------------------------------
    # Action --enter
    # ------------------------------------------------------------------

    def _do_enter(self, args: argparse.Namespace) -> int:
        """Puts the selected device into recovery mode.

        Detects the device first; the progress message is printed only when
        a valid candidate is confirmed. If detection fails (no device or
        ambiguous), prints the error to stderr and exits with code 1 without
        printing the progress message.

        Returns:
            0 on success, 1 on any error.
        """
        # Detect and select the device BEFORE printing progress.
        # If no valid device, exit immediately.
        try:
            detect_result = self._detect_uc.execute()
            device = pick_device(
                detect_result.devices,
                udid=args.udid,
                want_modes={DeviceMode.NORMAL},
            )
            udid_str = device.udid or "(desconocido)"
        except AmbiguousDeviceError:
            _print_stderr_actionable(
                t("runner.enter.error.ambiguous"),
                f"  recovery.py --enter --udid {args.udid or '<udid>'}",
            )
            return 1
        except DeviceNotFoundError:
            _print_stderr_actionable(
                t("runner.enter.error.not_found"),
                t("runner.enter.error.not_found_detail"),
            )
            return 1
        except Exception as exc:
            print(t("runner.error.detect", exc=exc), file=sys.stderr)
            return 1

        # Only reached when a valid device is available.
        print(t("runner.enter.progress", udid=udid_str), file=sys.stdout)

        try:
            self._enter_uc.execute(udid=args.udid)
        except DeviceNotPairedError:
            _print_stderr_actionable(
                t("runner.enter.error.not_paired"),
                t("runner.enter.error.not_paired_detail"),
            )
            return 1
        except DeviceNotTrustedError:
            _print_stderr_actionable(
                t("runner.enter.error.not_trusted"),
                t("runner.enter.error.not_trusted_detail"),
            )
            return 1
        except TlsHandshakeError:
            _print_stderr_actionable(
                t("runner.enter.error.tls"),
                t("runner.enter.error.tls_detail"),
            )
            return 1
        except AmbiguousDeviceError:
            # Defensive: device may have changed between detection and operation.
            _print_stderr_actionable(
                t("runner.enter.error.ambiguous"),
                f"  recovery.py --enter --udid {udid_str}",
            )
            return 1
        except DeviceNotFoundError:
            # Defensive: device may have disconnected between detection and operation.
            _print_stderr_actionable(
                t("runner.enter.error.not_found"),
                t("runner.enter.error.not_found_detail"),
            )
            return 1
        except (ApplicationError, Exception) as exc:
            # Translate via message_key if the error carries one; otherwise str(exc).
            print(f"Error: {render_error(exc)}", file=sys.stderr)
            return 1

        print(t("runner.enter.success"), file=sys.stdout)
        print(t("runner.enter.refresh"), file=sys.stdout)
        return 0

    # ------------------------------------------------------------------
    # Action --exit
    # ------------------------------------------------------------------

    def _do_exit(self, args: argparse.Namespace) -> int:
        """Attempts to exit the device from recovery or DFU mode (best-effort).

        Detects to select the device and passes the PhysicalDevice to the
        use case. On failure, prints the manual guide to stderr.

        Returns:
            0 on success, 1 if no candidate device, 2 if best-effort failed.
        """
        try:
            detect_result = self._detect_uc.execute()
            device = pick_device(
                detect_result.devices,
                udid=args.udid,
                want_modes={DeviceMode.RECOVERY, DeviceMode.DFU},
            )
        except (DeviceNotFoundError, AmbiguousDeviceError) as exc:
            # Translate via message_key if the error carries one; otherwise str(exc).
            print(f"Error: {render_error(exc)}", file=sys.stderr)
            return 1
        except Exception as exc:
            print(t("runner.error.detect", exc=exc), file=sys.stderr)
            return 1

        mode_label = "recovery" if device.mode == DeviceMode.RECOVERY else "DFU"
        print(
            t("runner.exit.progress", mode=mode_label),
            file=sys.stdout,
        )

        exit_result = self._exit_uc.execute(device)

        if exit_result.success:
            print(t("runner.exit.success", mode=mode_label), file=sys.stdout)
            return 0

        # Best-effort failed: render the message in the active language and
        # show warning + manual guide to stderr.
        msg = t(exit_result.message_key, **exit_result.params)
        _print_stderr_actionable(
            t("runner.exit.warn"),
            msg,
        )
        guide_text = manual_exit_guide(group=None)
        print(guide_text, file=sys.stderr)
        return 2

    # ------------------------------------------------------------------
    # Action --diagnose
    # ------------------------------------------------------------------

    def _do_diagnose(self, args: argparse.Namespace) -> int:
        """Reads and displays device diagnostics (read-only).

        Detects devices and selects the first one in Normal mode (or the one
        specified with --udid). Calls DiagnoseDeviceUseCase and formats output
        as text or JSON depending on --json. Does not modify device state;
        safe to run against connected hardware.

        Exit codes:
            0  Diagnostics obtained (even if some fields are null/best-effort).
            1  No Normal mode device detected, or --diagnose is not available.

        Returns:
            Integer exit code.
        """
        if self._diagnose_uc is None:
            print(t("runner.diagnose.no_device"), file=sys.stderr)
            return 1

        # Detect devices.
        try:
            detect_result = self._detect_uc.execute()
        except Exception as exc:
            print(t("runner.error.detect", exc=exc), file=sys.stderr)
            return 1

        # Select the Normal device (or the one specified with --udid).
        device = None
        if args.udid:
            for dev in detect_result.devices:
                if dev.udid == args.udid and dev.mode == DeviceMode.NORMAL:
                    device = dev
                    break
            if device is None:
                _print_stderr_actionable(
                    t("runner.diagnose.no_device_by_udid", udid=args.udid),
                    t("runner.diagnose.no_device_detail"),
                )
                return 1
        else:
            # Take the first device in Normal mode.
            for dev in detect_result.devices:
                if dev.mode == DeviceMode.NORMAL:
                    device = dev
                    break
            if device is None:
                print(t("runner.diagnose.no_device"), file=sys.stderr)
                return 1

        # Run diagnostics (read-only; never raises to the caller).
        diagnostics = self._diagnose_uc.execute(device)

        if args.json:
            print(format_diagnostics_json(device, diagnostics))
        else:
            print(format_diagnostics_text(device, diagnostics))

        return 0


    # ------------------------------------------------------------------
    # Action --watch
    # ------------------------------------------------------------------

    def _do_watch(self, args: argparse.Namespace) -> int:
        """Re-detects devices in a loop and prints only changes until Ctrl-C.

        Prints the initial state once, then polls every _WATCH_INTERVAL seconds.
        Only changes (connected, disconnected, mode_changed) are printed.
        Source warnings are emitted once per downed source to avoid log spam.
        With --json, each event is a single JSON line on stdout.
        With --udid, only events for the matching device are printed.

        Returns:
            0 always (Ctrl-C exits via KeyboardInterrupt -> code 130 in main).
        """
        # Initial detection.
        try:
            prev = self._detect_uc.execute()
        except Exception as exc:
            print(t("runner.error.detect", exc=exc), file=sys.stderr)
            return 1

        print(t("runner.watch.header"))
        self._print_watch_initial(prev, args)

        # Track sources that already emitted a warning so we don't spam.
        warned_sources: set = set()

        while True:
            time.sleep(_WATCH_INTERVAL)

            try:
                curr = self._detect_uc.execute()
            except Exception as exc:
                # Detection error: warn once and keep looping with stale state.
                print(t("runner.error.detect", exc=exc), file=sys.stderr)
                continue

            # Emit source-down warnings only the first time each source is seen down.
            for src in curr.sources:
                if not src.available and src.name not in warned_sources:
                    warned_sources.add(src.name)
                    if src.detail:
                        print(t("runner.warn.source", detail=src.detail), file=sys.stderr)

            events = diff_detection_results(prev, curr, udid_filter=args.udid)
            for event in events:
                self._print_watch_event(event, args)

            prev = curr

    def _print_watch_initial(self, result: Any, args: argparse.Namespace) -> None:
        """Prints the initial device state at the start of watch mode."""
        devices = result.devices
        if args.udid:
            devices = [d for d in devices if d.udid == args.udid]

        count = len(devices)
        if count == 0:
            print(t("runner.watch.no_devices"))
        elif count == 1:
            dev = devices[0]
            print(t(
                "runner.watch.one_device",
                label=_watch_device_label(dev),
                mode=dev.mode.value,
            ))
        else:
            print(t("runner.watch.n_devices", count=count))

    def _print_watch_event(self, event: WatchEvent, args: argparse.Namespace) -> None:
        """Prints a single WatchEvent to stdout.

        With --json, emits a compact JSON line. Otherwise, a human-readable line.
        """
        ts = _watch_timestamp()
        label = _watch_device_label(event.device)

        if args.json:
            payload: dict = {
                "ts": ts,
                "event": event.event_type,
                "udid": event.device.udid,
                "location_id": event.device.location_id,
            }
            if event.mode_after is not None:
                payload["mode"] = event.mode_after.value
            if event.mode_before is not None and event.event_type == "mode_changed":
                payload["mode_before"] = event.mode_before.value
            print(json.dumps(payload, ensure_ascii=False))
            return

        if event.event_type == "connected":
            print(t("runner.watch.connected", ts=ts, label=label, mode=event.mode_after.value))
        elif event.event_type == "disconnected":
            print(t("runner.watch.disconnected", ts=ts, label=label))
        else:  # mode_changed
            print(t(
                "runner.watch.mode_changed",
                ts=ts,
                label=label,
                mode_before=event.mode_before.value,
                mode_after=event.mode_after.value,
            ))


# ------------------------------------------------------------------
# Stderr formatting helpers
# ------------------------------------------------------------------

def _print_stderr_actionable(headline: str, detail: str) -> None:
    """Prints headline to stderr followed by indented detail.

    Format:
        [stderr] headline
                 detail line 1
                 detail line 2
    """
    print(headline, file=sys.stderr)
    if detail:
        for line in detail.splitlines():
            print(f"         {line}", file=sys.stderr)


def _print_wrapped(text: str, prefix: str = "", file: Any = None) -> None:
    """Prints text (possibly multi-line) with a prefix on the first line."""
    if file is None:
        file = sys.stdout
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if i == 0:
            print(f"{prefix}{line}", file=file)
        else:
            print(f"         {line}", file=file)
