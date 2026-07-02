# -*- coding: utf-8 -*-
"""Output formatters for the CLI.

Functions:
    display_product(device)    -- product name fallback text for humans and TUI.
    format_device_text(result) -- tabular text output for --status.
    format_device_json(result) -- JSON output for --status --json.

JSON contract:
    - Seven original fields preserved: mode, udid, serial, product_id,
      location_id, device_id, source.
    - serial == udid always (invariant; the formatter projects serial from udid).
    - dfu_variant: "DFU" | "WTF" | "PortDFU" | null.
    - product_type and product_name: additional fields, may be null.
    - sources: top-level availability map (name -> bool).
    - SourceStatus.detail is NOT serialized to JSON (text/stderr/TUI only).
"""
from __future__ import annotations

import json
from datetime import date
from typing import Optional

from pulseboot.domain.entities import DetectionResult, DeviceDiagnostics, PhysicalDevice
from pulseboot.domain.enums import DeviceMode, DfuVariant
from pulseboot.presentation.i18n.catalog import t

# Application version string.
APP_VERSION: str = "0.1.0"

# Application name for CLI and TUI.
APP_NAME: str = "Pulseboot"

# Column widths for --status tabular output.
_COL_UDID = 40
_COL_MODE = 9
_COL_VARIANT = 9
_COL_CONN = 9
_COL_SOURCE = 6

# Section divider character (U+2500 BOX DRAWINGS LIGHT HORIZONTAL).
_H_LINE = "─"


def display_product(device: PhysicalDevice) -> str:
    """Returns the display product text for a device (human-readable and TUI).

    Fallback chain:
        product_name -> product_type -> "0x{product_id:04X}" -> "-"

    This is display-only logic: it decides what text to show, not anything
    about the device itself. The JSON output exposes the raw fields without
    this fallback.
    """
    if device.product_name is not None:
        return device.product_name
    if device.product_type is not None:
        return device.product_type
    if device.product_id is not None:
        return f"0x{device.product_id:04X}"
    return "-"


def _dfu_variant_str(device: PhysicalDevice) -> str:
    """Returns the DFU variant string for text tables."""
    if device.mode != DeviceMode.DFU or device.dfu_variant is None:
        return "-"
    return device.dfu_variant.value  # "DFU" | "WTF" | "PortDFU"


def _conn_str(device: PhysicalDevice) -> str:
    """Returns the human-readable connection type, or '-' if unavailable."""
    if device.connection_type is not None:
        return device.connection_type
    return "-"


def _app_header() -> str:
    """Returns the app header line with name and version."""
    today = date.today().isoformat()
    return f"{APP_NAME}  v{APP_VERSION}  {today}"


def format_device_text(result: DetectionResult) -> str:
    """Formats the device list as tabular text for --status output.

    Emits the app header, device count, and a table with columns:
    UDID, Mode, Variant, Connection, Source. If no devices are found,
    emits the corresponding message. Source warnings go to stderr in
    the runner, not here.

    Args:
        result: DetectionResult from DetectDevicesUseCase, possibly enriched
                with product_type/product_name by the runner.

    Returns:
        String ready to print to stdout (no trailing newline).
    """
    lines: list[str] = [_app_header(), ""]

    devices = result.devices
    if not devices:
        lines.append(t("fmt.no_devices"))
        return "\n".join(lines)

    lines.append(t("fmt.devices_count", count=len(devices)))
    lines.append("")

    # Table header.
    hdr_udid = t("fmt.col.udid").ljust(_COL_UDID)
    hdr_mode = t("fmt.col.mode").ljust(_COL_MODE)
    hdr_var = t("fmt.col.variant").ljust(_COL_VARIANT)
    hdr_conn = t("fmt.col.connection").ljust(_COL_CONN)
    hdr_src = t("fmt.col.source")
    header = f"  {hdr_udid}  {hdr_mode}  {hdr_var}  {hdr_conn}  {hdr_src}"
    lines.append(header)

    # Separator line (U+2500).
    sep_udid = (_H_LINE * _COL_UDID)
    sep_mode = (_H_LINE * _COL_MODE)
    sep_var = (_H_LINE * _COL_VARIANT)
    sep_conn = (_H_LINE * _COL_CONN)
    sep_src = (_H_LINE * _COL_SOURCE)
    lines.append(f"  {sep_udid}  {sep_mode}  {sep_var}  {sep_conn}  {sep_src}")

    for dev in devices:
        udid_str = (dev.udid or "-").ljust(_COL_UDID)
        mode_str = dev.mode.value.ljust(_COL_MODE)
        var_str = _dfu_variant_str(dev).ljust(_COL_VARIANT)
        conn_str = _conn_str(dev).ljust(_COL_CONN)
        src_str = dev.source
        lines.append(f"  {udid_str}  {mode_str}  {var_str}  {conn_str}  {src_str}")

    return "\n".join(lines)


def format_device_json(result: DetectionResult) -> str:
    """Formats the device list as JSON for --status --json output.

    Emits {"devices": [...], "sources": {...}} with the seven original fields
    plus additional fields (dfu_variant, product_type, product_name).
    Null values appear as JSON null.

    Contract:
        - serial == udid always (invariant).
        - dfu_variant: string "DFU"|"WTF"|"PortDFU" or null.
        - product_type and product_name: string or null.
        - sources: {"usbmux": bool, "iokit": bool}.
        - SourceStatus.detail does not appear in JSON.

    Args:
        result: DetectionResult from DetectDevicesUseCase (possibly enriched).

    Returns:
        Valid JSON string with 2-space indentation, ready for stdout.
    """
    devices_list = []
    for dev in result.devices:
        # dfu_variant: enum string or null.
        dfu_var: Optional[str] = None
        if dev.dfu_variant is not None:
            dfu_var = dev.dfu_variant.value  # "DFU" | "WTF" | "PortDFU"

        devices_list.append({
            "mode": dev.mode.value,           # "Normal"|"Recovery"|"DFU"|"Unknown"
            "udid": dev.udid,                  # str or null
            "serial": dev.udid,               # serial == udid (invariant)
            "product_id": dev.product_id,      # int or null
            "location_id": dev.location_id,    # int or null
            "device_id": dev.device_id,        # int or null
            "source": dev.source,              # "usbmux"|"iokit"
            "dfu_variant": dfu_var,            # str or null
            "product_type": dev.product_type,  # str or null
            "product_name": dev.product_name,  # str or null
            "paired": dev.paired,              # bool or null
            # True=pair record exists; False=no pair record; null=not applicable.
            # "Pair record exists" != "active trust" (best-effort).
        })

    # Source availability map.
    sources_map: dict[str, bool] = {}
    for src in result.sources:
        sources_map[src.name] = src.available

    payload = {
        "devices": devices_list,
        "sources": sources_map,
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Diagnostics — i18n formatting helpers (shared by CLI and TUI)
# ---------------------------------------------------------------------------

def format_battery(level: Optional[int], is_charging: Optional[bool]) -> Optional[str]:
    """Returns an i18n battery string in the active language.

    Produces "{level}% (charging)" when charging, "{level}%" otherwise.
    Returns None when level is None (honest degradation for missing data).

    Args:
        level:       Battery percentage (0-100) from DeviceDiagnostics.battery_level.
        is_charging: Charging state from DeviceDiagnostics.is_charging.

    Returns:
        Localized string or None.
    """
    if level is None:
        return None
    if is_charging is True:
        return t("diag.battery.charging", level=level)
    return t("diag.battery.not_charging", level=level)


def format_storage(total_bytes: Optional[int], used_bytes: Optional[int]) -> Optional[str]:
    """Returns an i18n storage string in decimal GB in the active language.

    Produces "{used} GB used of {total} GB" when used_bytes is available,
    or "{total} GB" when only total is known.
    Returns None when total_bytes is None or non-positive.

    Args:
        total_bytes: Total disk capacity from DeviceDiagnostics.storage_total_bytes.
        used_bytes:  Used bytes from DeviceDiagnostics.storage_used_bytes.

    Returns:
        Localized string or None.
    """
    if total_bytes is None or total_bytes <= 0:
        return None
    total_gb = total_bytes / 1e9
    if used_bytes is None or used_bytes < 0 or used_bytes > total_bytes:
        return t("diag.storage.total_only", total=total_gb)
    used_gb = used_bytes / 1e9
    return t("diag.storage.used_of_total", used=used_gb, total=total_gb)


# ---------------------------------------------------------------------------
# Diagnostics (--diagnose)
# ---------------------------------------------------------------------------

def format_diagnostics_text(
    device: PhysicalDevice,
    diagnostics: Optional["DeviceDiagnostics"],
) -> str:
    """Formats --diagnose output as human-readable text.

    Emits the app header, device UDID, and diagnostics fields.
    Fields that could not be retrieved appear as "not available".

    Args:
        device:      PhysicalDevice being diagnosed.
        diagnostics: DeviceDiagnostics result, or None if unavailable.

    Returns:
        String ready to print to stdout (no trailing newline).
    """
    lines: list[str] = [_app_header(), ""]

    udid_str = device.udid or "-"
    lines.append(t("runner.diagnose.header"))
    lines.append(t("runner.diagnose.udid_line", udid=udid_str))
    lines.append(_H_LINE * 44)
    lines.append("")

    if diagnostics is None:
        lines.append(t("runner.diagnose.no_data"))
        return "\n".join(lines)

    n_a = t("runner.diagnose.not_available")

    def _field(label_key: str, value: Optional[str]) -> str:
        """Formats a diagnostics field: label + value or 'not available'."""
        label = t(label_key)
        val = value if value is not None else n_a
        return f"  {label}{val}"

    lines.append(_field("runner.diagnose.field.ios_version", diagnostics.product_version))
    lines.append(_field("runner.diagnose.field.build", diagnostics.build_version))
    lines.append(_field("runner.diagnose.field.device_class", diagnostics.device_class))
    lines.append(_field("runner.diagnose.field.product_type", diagnostics.product_type))
    lines.append(_field("runner.diagnose.field.hardware_model", diagnostics.hardware_model))
    lines.append(_field("runner.diagnose.field.serial_number", diagnostics.serial_number))
    lines.append(_field("runner.diagnose.field.udid", diagnostics.unique_device_id))
    lines.append("")
    # Hardware-pending fields (best-effort; may be None when not yet validated).
    lines.append(_field("runner.diagnose.field.battery",
        format_battery(diagnostics.battery_level, diagnostics.is_charging)))
    lines.append(_field("runner.diagnose.field.storage",
        format_storage(diagnostics.storage_total_bytes, diagnostics.storage_used_bytes)))
    lines.append(_field("runner.diagnose.field.ecid", diagnostics.ecid))
    lines.append(_field("runner.diagnose.field.activation_state", diagnostics.activation_state))

    return "\n".join(lines)


def format_diagnostics_json(
    device: PhysicalDevice,
    diagnostics: Optional["DeviceDiagnostics"],
) -> str:
    """Formats --diagnose output as JSON.

    The JSON object is independent of the {"devices": [...]} envelope from
    --status --json; they are not mixed.

    Structure:
        {
          "device":      {"udid": ..., "mode": ..., "source": ...},
          "diagnostics": { <DeviceDiagnostics fields> }
        }

    Fields that could not be retrieved appear as null. Hardware-pending fields
    (battery, storage, ecid, activation_state) are always null.

    Args:
        device:      PhysicalDevice being diagnosed.
        diagnostics: DeviceDiagnostics result, or None if unavailable.

    Returns:
        Valid JSON string with 2-space indentation.
    """
    device_obj = {
        "udid": device.udid,
        "mode": device.mode.value,
        "source": device.source,
    }

    if diagnostics is None:
        diag_obj: Optional[dict] = None
    else:
        diag_obj = {
            "product_version": diagnostics.product_version,
            "build_version": diagnostics.build_version,
            "device_class": diagnostics.device_class,
            "hardware_model": diagnostics.hardware_model,
            "product_type": diagnostics.product_type,
            "serial_number": diagnostics.serial_number,
            "unique_device_id": diagnostics.unique_device_id,
            # Hardware-pending fields: raw numeric values (null when unavailable).
            "battery_level": diagnostics.battery_level,
            "is_charging": diagnostics.is_charging,
            "storage_used_bytes": diagnostics.storage_used_bytes,
            "storage_total_bytes": diagnostics.storage_total_bytes,
            "ecid": diagnostics.ecid,
            "activation_state": diagnostics.activation_state,
        }

    payload = {
        "device": device_obj,
        "diagnostics": diag_obj,
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)
