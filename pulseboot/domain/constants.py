# -*- coding: utf-8 -*-
"""Hardware-sensitive constants for the Pulseboot domain.

This module is the single source of truth for Apple USB product IDs and
protocol constants that depend on hardware or fixed values from
libirecovery/lockdownd. All other layers must import these values from here.

Confidence levels are documented alongside each block. Values marked
UNCERTAIN must be verified against real hardware before they can be
considered functional.

No other project layer or external library is imported.
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# Apple Vendor ID
# ---------------------------------------------------------------------------
# Confidence HIGH: defined in libirecovery.c as APPLE_VENDOR_ID (0x05AC)
# and in IOKit as kAppleVendorID.
# See: https://developer.apple.com/documentation/iokit/1424851-apple_usb_vendor_id
APPLE_VENDOR_ID: int = 0x05AC

# ---------------------------------------------------------------------------
# Recovery mode product IDs (iBoot / Recovery)
# ---------------------------------------------------------------------------
# Confidence HIGH: read verbatim from libirecovery/include/libirecovery.h:
#   IRECV_K_RECOVERY_MODE_1 = 0x1280
#   IRECV_K_RECOVERY_MODE_2 = 0x1281  (most common)
#   IRECV_K_RECOVERY_MODE_3 = 0x1282
#   IRECV_K_RECOVERY_MODE_4 = 0x1283
RECOVERY_PRODUCTS: frozenset = frozenset({0x1280, 0x1281, 0x1282, 0x1283})

# ---------------------------------------------------------------------------
# DFU mode product IDs and variants
# ---------------------------------------------------------------------------
# Confidence HIGH for the three named constants: read verbatim from libirecovery.h.
PRODUCT_DFU: int = 0x1227       # IRECV_K_DFU_MODE — standard DFU
PRODUCT_WTF: int = 0x1222       # IRECV_K_WTF_MODE — WTF mode (pre-DFU / restore)
PRODUCT_PORT_DFU: int = 0xF014  # IRECV_K_PORT_DFU_MODE — Port DFU (USB-C / Apple hubs)

# 0x1228: not found in libirecovery.h or any primary source (UNCERTAIN).
# Tolerated as DFU with dfu_variant=None until verified against real hardware.
DFU_PRODUCTS: frozenset = frozenset({PRODUCT_DFU, PRODUCT_WTF, PRODUCT_PORT_DFU, 0x1228})

# ---------------------------------------------------------------------------
# Normal mode product IDs (iOS booted)
# ---------------------------------------------------------------------------
# Confidence MEDIUM-HIGH for 0x12A8: DeviceHunt + iPhone Wiki (iPhone 5 and later).
# Confidence MEDIUM for 0x1290: original iPhone / legacy.
# Normal mode is reliably detected by usbmux; these IDs are only used to
# classify what IOKit may see.
NORMAL_PRODUCTS: frozenset = frozenset({0x12A8, 0x1290})

# ---------------------------------------------------------------------------
# Lockdown / usbmux protocol constants
# ---------------------------------------------------------------------------
# Confidence HIGH: values verified in libimobiledevice / libusbmuxd.
LOCKDOWN_PORT: int = 62078
# TCP port of lockdownd inside the device.

USBMUXD_SOCKET: str = "/var/run/usbmuxd"
# AF_UNIX socket path for usbmuxd on macOS.

LOCKDOWN_LABEL: str = "pulseboot"
# Client label that lockdownd expects in the 'Label' field of each request.

# ---------------------------------------------------------------------------
# iBoot commands to exit Recovery mode (not applicable to DFU)
# ---------------------------------------------------------------------------
# Confidence HIGH: sequence verified in libirecovery/src/libirecovery.c
# (irecv_send_command_raw) and in the official 'irecovery -n' tool.
# Each command is sent as a single control transfer (bmRequestType=0x40).
#
# IMPORTANT: these commands only apply to RECOVERY mode (iBoot).
# A device in DFU does NOT accept iBoot text commands; exiting DFU
# uses a different mechanism (USB re-enumeration).
EXIT_RECOVERY_COMMANDS: list = ["setenv auto-boot true", "saveenv", "reboot"]
