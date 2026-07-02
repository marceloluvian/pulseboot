# -*- coding: utf-8 -*-
"""Message catalog in English (en).

MESSAGES dict with exactly the same keys as es_mx.py.
Error messages from Domain/Application still come out in es-MX under
--lang en (known limitation; resolved by render_error() in catalog.py).

Rules:
- Key parity: identical key set to es_mx.MESSAGES.
- Parameterized texts use the same {param} syntax as es-MX.
- No emojis.
"""

MESSAGES: dict = {
    # ------------------------------------------------------------------
    # CLI — parser.py
    # ------------------------------------------------------------------
    "cli.description": (
        "{app_name} v{app_version}\n"
        "Manages the recovery mode of iOS devices connected by USB.\n"
        "Alternative without external dependencies to tools like ReiBoot."
    ),
    "cli.epilog": (
        "exit codes:\n"
        "  0    Success.\n"
        "  1    Error (detecting devices, entering recovery, or\n"
        "       unexpected TUI error).\n"
        "  2    Exiting recovery or DFU failed (best-effort).\n"
        "  130  Interrupted by user (Ctrl-C).\n"
        "\n"
        "SECURITY: do not run --enter or --exit against a device that is not\n"
        "a dedicated test device with consent.\n"
        "\n"
        "Pulseboot is not affiliated with or endorsed by Apple Inc.\n"
        "Apple, iPhone and iPad are trademarks of Apple Inc."
    ),
    "cli.flag.status": "Print the status of connected devices.",
    "cli.flag.json": "Format --status output as JSON. Requires --status.",
    "cli.flag.enter": (
        "Enter recovery mode (requires valid pair record). "
        "CAUTION: restarts the device."
    ),
    "cli.flag.exit": (
        "Attempt to exit recovery or DFU mode (best-effort). "
        "CAUTION: may restart the device. "
        "Result is not guaranteed."
    ),
    "cli.flag.udid": "Select device by UDID when multiple are connected.",
    "cli.flag.no_tui": "Force CLI mode; without another action shows this help.",
    "cli.flag.lang": "Interface language: es (Spanish, default) or en (English).",
    "cli.flag.diagnose": (
        "Show read-only device diagnostics. "
        "Combinable with --json and --udid. Normal mode only."
    ),
    "cli.flag.verbose": (
        "Show debug messages on stderr (no secrets). "
        "Useful for diagnosing lockdownd connectivity issues."
    ),

    # ------------------------------------------------------------------
    # CLI — runner.py + formatters.py (--diagnose)
    # ------------------------------------------------------------------
    "runner.diagnose.no_device": (
        "Error: no Normal mode device found to diagnose."
    ),
    "runner.diagnose.no_device_detail": (
        "Connect the device and make sure it is in Normal mode."
    ),
    "runner.diagnose.no_device_by_udid": (
        "Error: no Normal mode device found with UDID {udid}."
    ),
    "runner.diagnose.header": "Device diagnostics",
    "runner.diagnose.udid_line": "UDID: {udid}",
    "runner.diagnose.no_data": (
        "No diagnostics available (lockdown not accessible in this mode)."
    ),
    "runner.diagnose.not_available": "not available",
    "runner.diagnose.field.ios_version": "iOS version:         ",
    "runner.diagnose.field.build": "Build:               ",
    "runner.diagnose.field.device_class": "Device class:        ",
    "runner.diagnose.field.product_type": "Product type:        ",
    "runner.diagnose.field.hardware_model": "Hardware model:      ",
    "runner.diagnose.field.serial_number": "Serial number:       ",
    "runner.diagnose.field.udid": "UDID (lockdown):     ",
    "runner.diagnose.field.battery": "Battery:             ",
    "runner.diagnose.field.storage": "Storage:             ",
    "runner.diagnose.field.ecid": "ECID:                ",
    "runner.diagnose.field.activation_state": "Activation state:    ",

    # ------------------------------------------------------------------
    # CLI — formatters.py
    # ------------------------------------------------------------------
    "fmt.no_devices": "No devices detected.",
    "fmt.devices_count": "Devices detected: {count}",
    "fmt.col.udid": "UDID",
    "fmt.col.mode": "Mode",
    "fmt.col.variant": "Variant",
    "fmt.col.connection": "Connection",
    "fmt.col.source": "Source",

    # ------------------------------------------------------------------
    # CLI — runner.py
    # ------------------------------------------------------------------
    "runner.error.detect": "Error detecting devices: {exc}",
    "runner.warn.source": "Warning: {detail}",
    "runner.enter.progress": "Sending recovery command to {udid}...",
    "runner.enter.error.ambiguous": (
        "Error: multiple devices connected. Specify the UDID:"
    ),
    "runner.enter.error.not_found": (
        "Error: no device found in Normal mode."
    ),
    "runner.enter.error.not_found_detail": (
        "Verify the device is connected and unlocked."
    ),
    "runner.enter.error.not_paired": (
        "Error: device is not paired with this Mac."
    ),
    "runner.enter.error.not_paired_detail": (
        "Connect the device, unlock the screen and tap\n"
        "'Trust This Computer', then retry."
    ),
    "runner.enter.error.not_trusted": "Error: lockdownd rejected the pairing.",
    "runner.enter.error.not_trusted_detail": (
        "Unlock the device and tap 'Trust This Computer',\n"
        "then retry."
    ),
    "runner.enter.error.tls": (
        "Error: could not establish secure communication with the device."
    ),
    "runner.enter.error.tls_detail": (
        "This can happen if the pair record is damaged or the device\n"
        "was paired on another Mac. Try:\n"
        "  1. Disconnect and reconnect the device.\n"
        "  2. On the device: Settings > General > Transfer or\n"
        "     Reset > Reset > Reset Location\n"
        "     and Privacy.\n"
        "  3. Tap 'Trust This Computer' and retry."
    ),
    "runner.enter.success": (
        "Command sent. Device will restart and enter recovery mode."
    ),
    "runner.enter.refresh": "Refreshing in 3 s to confirm mode change.",
    "runner.exit.progress": "Attempting to exit {mode} mode (best-effort)...",
    "runner.exit.success": "Device exited {mode} mode.",
    "runner.exit.warn": (
        "Warning: the attempt to exit recovery did not achieve the result."
    ),

    # ------------------------------------------------------------------
    # TUI — app.py — status messages (line [F])
    # ------------------------------------------------------------------
    "tui.status.initializing": "Initializing...",
    "tui.status.quit_confirm": (
        "Operation in progress. Press [q] again to quit."
    ),
    "tui.status.refreshing": "Refreshing device list...",
    "tui.status.error_detect": "Error detecting devices.",
    "tui.status.warn_usbmux": (
        "Warning: usbmuxd not available — devices in Normal mode not detected"
    ),
    "tui.status.warn_iokit": (
        "Warning: IOKit not available — devices in Recovery/DFU not detected"
    ),
    "tui.status.no_devices": "No devices detected",
    "tui.status.one_device": "Ready — 1 device detected",
    "tui.status.nth_device": "Device {idx} of {n} selected",
    "tui.status.lang_changed": "Language: English",
    "tui.status.udid_copied": "UDID copied to clipboard",
    "tui.status.copy_failed": "Could not copy to clipboard",

    # ------------------------------------------------------------------
    # TUI — app.py — confirmation dialog
    # ------------------------------------------------------------------
    "tui.dialog.title": "Confirm operation",
    "tui.dialog.cancel": "[ Cancel ]",
    "tui.dialog.confirm": "[ Confirm ]",
    "tui.dialog.device_line": "Device: {name}  ({mode})",
    "tui.dialog.enter.body": (
        "Put device in recovery mode\n"
        "\n"
        "CAUTION: the device will restart. Foreground apps\n"
        "will be interrupted and the device will boot into\n"
        "recovery mode. This does NOT erase user data."
    ),
    "tui.dialog.exit_recovery.desc": (
        "Attempt to exit device from recovery mode"
    ),
    "tui.dialog.exit_recovery.warning": (
        "CAUTION: the device will restart. Success is not\n"
        "guaranteed (best-effort); if it does not work,\n"
        "manual instructions will be shown."
    ),
    "tui.dialog.exit_dfu.desc": "Attempt to exit device from DFU mode",
    "tui.dialog.exit_dfu.warning": (
        "CAUTION: a USB re-enumeration will be attempted (no\n"
        "iBoot text commands). Result is not guaranteed.\n"
        "Manual exit guide will always be available,\n"
        "whether the attempt succeeds or not."
    ),

    # ------------------------------------------------------------------
    # TUI — app.py — enter recovery operation
    # ------------------------------------------------------------------
    "tui.op.enter.progress": "Sending recovery command... please wait.",
    "tui.op.enter.success": (
        "Command sent. Waiting for device to enter recovery..."
    ),
    "tui.op.enter.log_ok": "[{time}] Enter recovery: OK",
    "tui.op.enter.error.not_paired_status": (
        "Error: device is not paired."
    ),
    "tui.op.enter.error.not_paired_log": (
        "[{time}] Enter recovery: failed\n"
        " Device is not paired with this Mac.\n"
        " Connect the device, unlock the screen and tap\n"
        " 'Trust This Computer', then retry."
    ),
    "tui.op.enter.error.not_trusted_status": (
        "Error: device rejected the pairing."
    ),
    "tui.op.enter.error.not_trusted_log": (
        "[{time}] Enter recovery: failed\n"
        " lockdownd rejected HostID. Unlock the device and tap\n"
        " 'Trust This Computer', then retry."
    ),
    "tui.op.enter.error.tls_status": (
        "Could not establish secure connection with the device."
    ),
    "tui.op.enter.error.tls_log": (
        "[{time}] Enter recovery: failed\n"
        " TLS handshake failed. System Python\n"
        " (LibreSSL) may not support the cipher required by this\n"
        " device. Try a Python built with OpenSSL, or\n"
        " verify the pair record is up to date."
    ),
    "tui.op.enter.error.generic_log": "[{time}] Enter recovery: failed\n {exc}",

    # ------------------------------------------------------------------
    # TUI — app.py — exit recovery/DFU operation
    # ------------------------------------------------------------------
    "tui.op.exit.progress_dfu": "Attempting to exit DFU... please wait.",
    "tui.op.exit.progress_recovery": "Attempting to exit recovery... please wait.",
    "tui.op.exit.success_dfu_status": "Attempt sent. Verifying...",
    "tui.op.exit.log_ok_dfu": "[{time}] Exit DFU: OK after USB attempt",
    "tui.op.exit.success_recovery_status": "Device exited recovery.",
    "tui.op.exit.log_ok_recovery": "[{time}] Exit recovery: OK",
    "tui.op.exit.error_status": "Could not exit recovery. See Guide.",
    "tui.op.exit.log_fail": (
        "[{time}] Exit {mode}: failed (best-effort)\n"
        " {msg}\n"
        " See Guide tab for manual instructions."
    ),
    "tui.op.exit.log_error": "[{time}] Exit recovery: error\n {exc}",

    # ------------------------------------------------------------------
    # TUI — app.py — forget device operation
    # ------------------------------------------------------------------
    "tui.op.forget.progress": "Forgetting device...",
    "tui.op.forget.success_status": "Device forgotten. USB re-enumeration started.",
    "tui.op.forget.success_log": (
        "[{time}] Forget {name}: OK\n"
        " Device removed from view. USB re-enumeration\n"
        " started successfully."
    ),
    "tui.op.forget.warn_status": "Device forgotten. USB re-enumeration not available.",
    "tui.op.forget.warn_log": (
        "[{time}] Forget {name}: OK (view cleared)\n"
        " {msg}\n"
        " If device is still connected, press [r] to detect it again."
    ),

    # ------------------------------------------------------------------
    # TUI — app.py — terminal too small screen
    # ------------------------------------------------------------------
    "tui.too_small.line1": "  Terminal too",
    "tui.too_small.line2": "  small.",
    "tui.too_small.minimum": "  Minimum required:",
    "tui.too_small.size": "  {cols} columns x {rows} rows",
    "tui.too_small.actual": "  Current: {cols} x {rows}",
    "tui.too_small.resize": "  Resize window; TUI",
    "tui.too_small.resize2": "  will redraw automatically.",
    "tui.too_small.quit": "  [q] quit",

    # ------------------------------------------------------------------
    # TUI — app.py + device_list.py — device name
    # ------------------------------------------------------------------
    "tui.device.name_fallback": "Device",

    # ------------------------------------------------------------------
    # TUI — device_list.py — panels [B] and [C]
    # ------------------------------------------------------------------
    "tui.panel.status_header": " STATUS",
    "tui.panel.devices_header": " DEVICES",
    "tui.panel.no_devices": "  No devices",
    "tui.source.available": "available",
    "tui.source.unavailable": "UNAVAIL",

    # ------------------------------------------------------------------
    # TUI — device_detail.py — tabs and fields
    # ------------------------------------------------------------------
    # Actions tab (first tab; short forms used when width is tight).
    "tui.tab.actions": "Actions",
    "tui.tab.actions_short": "Act.",
    "tui.tab.detail": "Detail",
    "tui.tab.detail_short": "Det.",
    "tui.tab.guide": "Guide",
    "tui.tab.guide_short": "Guide",
    "tui.tab.log": "Log",
    "tui.tab.log_short": "Log",
    # Diagnostics tab.
    "tui.tab.diagnose": "Diagnostics",
    "tui.tab.diagnose_short": "Diag.",
    "tui.diagnose.no_device": " No device selected.",
    "tui.diagnose.not_normal": " Diagnostics not available in {mode} mode.",
    "tui.diagnose.loading": " Loading diagnostics...",
    "tui.diagnose.not_available": "not available",
    "tui.diagnose.field.ios_version": "iOS:",
    "tui.diagnose.field.build": "Build:",
    "tui.diagnose.field.device_class": "Class:",
    "tui.diagnose.field.product_type": "Type:",
    "tui.diagnose.field.hardware_model": "Hardware:",
    "tui.diagnose.field.serial_number": "Serial:",
    "tui.diagnose.field.udid": "UDID:",
    "tui.diagnose.field.battery": "Battery:",
    "tui.diagnose.field.storage": "Storage:",
    "tui.diagnose.field.ecid": "ECID:",
    "tui.diagnose.field.activation_state": "Activation:",
    "tui.detail.no_device": " No device selected.",
    "tui.detail.hint1": " Connect an iOS device via USB and press [r]",
    "tui.detail.hint2": " to detect it, or wait for auto-refresh (~2 s).",
    "tui.detail.field.mode": "Mode:",
    "tui.detail.field.variant": "DFU Variant:",
    "tui.detail.field.udid": "UDID:",
    "tui.detail.field.product": "Product:",
    "tui.detail.field.connection": "Connection:",
    "tui.detail.field.source": "Source:",
    # Pairing status field.
    # Value text makes clear that "pair record" != "active trust".
    "tui.detail.field.paired": "Paired:",
    "tui.detail.value.paired_yes": "yes (pair record)",
    "tui.detail.value.paired_no": "no",
    "tui.detail.value.paired_na": "-",
    "tui.guide.empty": " (no guide available)",
    "tui.log.empty": " (no activity in this session)",

    # ------------------------------------------------------------------
    # TUI — device_actions.py — actions tab content
    # ------------------------------------------------------------------
    "tui.actions.header": "ACTIONS — {name} ({mode})",
    "tui.actions.enter_recovery": "Enter recovery mode",
    "tui.actions.exit_recovery": "Exit recovery mode",
    "tui.actions.exit_dfu": "Exit DFU mode",
    "tui.actions.guide": "Open guide",
    "tui.actions.diagnose": "Device diagnostics",
    "tui.actions.forget": "Forget device",
    "tui.actions.refresh": "Refresh device list",
    "tui.actions.copy_udid": "Copy UDID to clipboard",
    "tui.actions.best_effort_suffix": "(attempt)",
    "tui.actions.best_effort_footnote": "* Attempt: may require manual steps.",
    "tui.actions.disabled_diagnose": "(Normal mode only)",
    "tui.actions.disabled_generic": "(not available)",
    "tui.actions.hint_focus_list": " No device selected.",
    "tui.actions.hint_nav": " [Up/Down] move  [Enter] execute  [Esc] back",

    # ------------------------------------------------------------------
    # TUI — help_overlay.py — help overlay
    # ------------------------------------------------------------------
    "tui.help.title": " Help ",
    "tui.help.nav_header": "  Navigation",
    "tui.help.nav_arrows": "  Up / Down arrows          Move selection in list",
    "tui.help.nav_jk": "  j / k                     Move selection (vim style)",
    "tui.help.nav_tab": "  Tab                       Switch focus between panels",
    "tui.help.nav_lr": "  Left / Right arrows       Change tab (focus on panel D)",
    "tui.help.nav_click": "  Mouse click               Select / activate button",
    "tui.help.nav_click_note": "                           (if the terminal supports it)",
    "tui.help.actions_header": "  Actions on the selected device",
    "tui.help.action_e": "  e   Enter recovery           (Normal mode only)",
    "tui.help.action_x": "  x   Exit recovery / DFU      (best-effort)",
    "tui.help.action_d": "  d   Open Guide tab",
    "tui.help.action_c": "  c   Copy UDID to clipboard",
    "tui.help.action_k": "  o   Forget device from view (reversible with [r]",
    "tui.help.action_k_note": "        if device is still connected)",
    "tui.help.action_r": "  r   Refresh / re-detect devices",
    "tui.help.action_l": "  l   Toggle language (es/en)",
    "tui.help.general_header": "  General",
    "tui.help.general_q": "  ?       Show / close this help",
    "tui.help.general_quit": "  q       Quit the TUI",
    "tui.help.general_ctrlc": "  Ctrl-C  Quit (interrupt; code 130)",
    "tui.help.general_esc": "  Esc     Cancel dialog / close overlay",
    "tui.help.note": "  Note: [e] and [x] restart the device and prompt",
    "tui.help.note2": "  for confirmation. [x] is best-effort.",
    "tui.help.action_enter": "  Enter  Open actions menu (focus on list with device)",
    "tui.help.close": "  Press [?] or Esc to close.",
    "tui.help.disclaimer1": "  Pulseboot is not affiliated with or endorsed by Apple Inc.",
    "tui.help.disclaimer2": "  Apple, iPhone and iPad are trademarks of Apple Inc.",

    # ------------------------------------------------------------------
    # TUI — status_bar.py — shortcut bar segments [E]
    # ------------------------------------------------------------------
    "tui.bar.guide": "[d] guide",
    "tui.bar.forget": "[o] forget",
    "tui.bar.tab": "[Tab] panel",
    "tui.bar.refresh_short": "[r]",
    "tui.bar.help_short": "[?]",
    "tui.bar.quit_short": "[q]",
    "tui.bar.refresh_long": "[r] refresh",
    "tui.bar.help_long": "[?] help",
    "tui.bar.quit_long": "[q] quit",
    "tui.bar.actions": "[Enter] actions",
    "tui.bar.execute": "[Enter] execute",
    "tui.bar.tabs_lr": "[Left/Right] tabs",
    "tui.bar.enter": "[e] enter recovery",
    "tui.bar.exit_long": "[x] exit (attempt)",
    "tui.bar.exit_mid": "[x] exit*",
    "tui.bar.exit_short": "[x]",
    "tui.bar.exit_dfu_long": "[x] exit DFU (attempt)",
    "tui.bar.exit_dfu_mid": "[x] exit DFU*",
    "tui.bar.exit_dfu_short": "[x]",
    "tui.bar.in_progress": "Operation in progress...",
    "tui.bar.lang": "[l] lang",

    # ------------------------------------------------------------------
    # Text guides — guides.py
    # ------------------------------------------------------------------
    "guide.dfu_enter.header": (
        "  How to enter DFU mode by device model\n\n"
        "  IMPORTANT: entering DFU requires the physical button sequence.\n"
        "  Forcing DFU mode via software is not possible.\n"
    ),
    "guide.dfu_enter.footer": (
        "\n\n  If you don't know the model, follow the group that fits and\n"
        "  press [r] to confirm the device entered DFU."
    ),
    "guide.dfu_enter.group_a": (
        "  Group A — Face ID (iPhone 8 / SE 2nd/3rd gen / iPhone X and later):\n"
        "    1. Quickly press the Volume Up button.\n"
        "    2. Quickly press the Volume Down button.\n"
        "    3. Hold the Side button until the screen\n"
        "       turns off (approx. 10 s). DO NOT release\n"
        "       even if recovery mode appears.\n"
        "    4. Without releasing the Side button, hold\n"
        "       Volume Down for 5 s.\n"
        "    5. Release the Side button without releasing Volume Down.\n"
        "    6. Keep holding Volume Down for 10 more seconds.\n"
        "    7. The screen must remain BLACK. If you see the Apple logo,\n"
        "       repeat from step 1.\n"
        "    Press [r] to confirm the device entered DFU."
    ),
    "guide.dfu_enter.group_b": (
        "  Group B — iPhone 7 / 7 Plus (no Home button, no Face ID):\n"
        "    1. Hold the Side button and Volume Down\n"
        "       at the same time for 10 s.\n"
        "    2. Release the Side button without releasing Volume Down.\n"
        "    3. Keep holding Volume Down for 5 more seconds.\n"
        "    4. The screen must remain BLACK.\n"
        "    Press [r] to confirm the device entered DFU."
    ),
    "guide.dfu_enter.group_c": (
        "  Group C — iPhone 6s and earlier (with physical Home button):\n"
        "    1. Hold the Home button and the\n"
        "       top/Side button at the same time for 10 s.\n"
        "    2. Release the top/Side button without releasing Home.\n"
        "    3. Keep holding Home for 5 more seconds.\n"
        "    4. The screen must remain BLACK.\n"
        "    Press [r] to confirm the device entered DFU."
    ),
    "guide.exit.header": (
        "  How to exit recovery or DFU manually\n\n"
        "  The software attempt did not achieve the expected result.\n"
    ),
    "guide.exit.footer": (
        "\n\n  Press [r] after releasing to confirm the mode change."
    ),
    "guide.exit.group_a": (
        "  Group A — Face ID (iPhone 8 / SE 2nd/3rd gen / iPhone X and later):\n"
        "    1. Quickly press Volume Up.\n"
        "    2. Quickly press Volume Down.\n"
        "    3. Hold the Side button until the Apple logo appears\n"
        "       (approx. 10-15 s).\n"
        "    4. Release when the logo appears."
    ),
    "guide.exit.group_b": (
        "  Group B — iPhone 7 / 7 Plus (no Home button, no Face ID):\n"
        "    1. Hold the Side button and Volume Down.\n"
        "    2. Release when the Apple logo appears."
    ),
    "guide.exit.group_c": (
        "  Group C — iPhone 6s and earlier (with physical Home button):\n"
        "    1. Hold the Home button and the\n"
        "       top/Side button.\n"
        "    2. Release when the Apple logo appears."
    ),

    # iPad groups. Confidence: medium; not validated against iPad hardware.
    "guide.dfu_enter.group_d": (
        "  Group D — iPad without Home button\n"
        "  (iPad Pro 11\", iPad Pro 12.9\" 3rd gen+, iPad Air 4th gen+,\n"
        "  iPad mini 6th gen+, iPad 10th gen+):\n"
        "    1. Quickly press the Volume Up button.\n"
        "    2. Quickly press the Volume Down button.\n"
        "    3. Hold the Top button until the screen\n"
        "       turns off (approx. 10 s). DO NOT release\n"
        "       even if recovery mode appears.\n"
        "    4. Without releasing the Top button, hold\n"
        "       Volume Down for 5 s.\n"
        "    5. Release the Top button without releasing Volume Down.\n"
        "    6. Keep holding Volume Down for 10 more seconds.\n"
        "    7. The screen must remain BLACK. If you see the Apple logo,\n"
        "       repeat from step 1.\n"
        "    Press [r] to confirm the device entered DFU."
    ),
    "guide.dfu_enter.group_e": (
        "  Group E — iPad with Home button\n"
        "  (iPad, iPad Air 1st-3rd gen, iPad mini 1st-5th gen,\n"
        "  iPad Pro 9.7\"/10.5\"/12.9\" 1st-2nd gen):\n"
        "    1. Hold the Home button and the Top button\n"
        "       at the same time for 10 s.\n"
        "    2. Release the Top button without releasing Home.\n"
        "    3. Keep holding Home for 5 more seconds.\n"
        "    4. The screen must remain BLACK.\n"
        "    Press [r] to confirm the device entered DFU."
    ),
    "guide.exit.group_d": (
        "  Group D — iPad without Home button:\n"
        "    1. Quickly press Volume Up.\n"
        "    2. Quickly press Volume Down.\n"
        "    3. Hold the Top button until the Apple logo appears\n"
        "       (approx. 10-15 s).\n"
        "    4. Release when the logo appears."
    ),
    "guide.exit.group_e": (
        "  Group E — iPad with Home button:\n"
        "    1. Hold the Home button and the Top button.\n"
        "    2. Release when the Apple logo appears."
    ),

    # ------------------------------------------------------------------
    # CLI — runner.py (--watch)
    # ------------------------------------------------------------------
    "cli.flag.watch": (
        "Monitor device changes in real time (re-detects in a loop). "
        "Combinable with --json and --udid. Stop with Ctrl-C."
    ),
    "runner.watch.header": "Real-time monitoring. Press Ctrl-C to quit.",
    "runner.watch.no_devices": "No devices at start.",
    "runner.watch.one_device": "Device at start: {label} [{mode}]",
    "runner.watch.n_devices": "{count} devices at start.",
    "runner.watch.connected": "[{ts}] Connected:     {label}  [{mode}]",
    "runner.watch.disconnected": "[{ts}] Disconnected:  {label}",
    "runner.watch.mode_changed": "[{ts}] Mode changed:  {label}  {mode_before} -> {mode_after}",

    # ------------------------------------------------------------------
    # Presentation — diagnostics field formatting (battery + storage).
    # Used by format_battery() and format_storage() in presentation/cli/formatters.py.
    # ------------------------------------------------------------------
    "diag.battery.charging": "{level}% (charging)",
    "diag.battery.not_charging": "{level}%",
    "diag.storage.used_of_total": "{used:.1f} GB used of {total:.1f} GB",
    "diag.storage.total_only": "{total:.1f} GB",

    # ------------------------------------------------------------------
    # main.py
    # ------------------------------------------------------------------
    "main.interrupted": "\nInterrupted by user.",

    # ------------------------------------------------------------------
    # Domain and Application error translations by message_key.
    # Parity with es_mx.py: same keys, English text.
    # ------------------------------------------------------------------

    # domain/rules.py — pick_device()
    "error.device_not_found_by_udid": (
        "no device found with UDID {udid}."
    ),
    "error.device_not_found": (
        "no devices match the criteria."
    ),
    "error.ambiguous_device": (
        "multiple devices connected; specify the UDID to select one."
    ),

    # application/use_cases/enter_recovery.py
    "error.device_no_udid": (
        "Device does not expose a recognizable UDID; cannot read "
        "the pair record. Connect the device and tap 'Trust'."
    ),
    "error.device_not_paired": (
        "Device is not paired with this Mac. "
        "Connect the device, unlock and tap 'Trust This Computer' when "
        "the dialog appears on the device screen, then retry."
    ),
    "error.no_device_id": (
        "Device does not have a usbmux ID assigned; "
        "cannot open the channel to lockdownd."
    ),
    "error.tunnel_failed": (
        "Could not establish channel with lockdownd: {detail}."
    ),

    # application/use_cases/exit_recovery.py
    "error.device_wrong_mode": (
        "Device is not in Recovery or DFU mode "
        "(current mode: {mode}); cannot exit recovery."
    ),

    # infrastructure/lockdown/adapter.py
    "error.device_not_trusted": (
        "lockdownd rejected the host's HostID: unlock the device "
        "and tap 'Trust This Computer', then retry."
    ),
    "error.tls_handshake": (
        "TLS handshake with lockdownd failed. System Python "
        "(LibreSSL) may not be compatible with this device; "
        "try a Python built against OpenSSL."
    ),
    "error.enter_recovery_rejected": (
        "lockdownd rejected EnterRecovery: {detail}."
    ),
    "error.enter_recovery_unexpected": (
        "unexpected error while attempting to enter recovery: {detail}."
    ),

    # infrastructure/iokit/iboot.py
    "error.ioctl_unavailable": (
        "IOKit is not available; use the manual button guide."
    ),
    "error.usb_transfer": (
        "USB control transfer to iBoot failed: {detail}."
    ),
    "error.recovery_command": (
        "error sending commands to iBoot: {detail}."
    ),

    # ------------------------------------------------------------------
    # Best-effort operation results — OperationResult.
    # Presentation renders with t(key, **params) in the active language.
    # ------------------------------------------------------------------

    # application/use_cases/exit_recovery.py
    "exit.recovery_ok": (
        "The device is exiting recovery mode; "
        "wait for it to restart."
    ),
    "exit.iokit_down": (
        "IOKit is not available in this environment. "
        "Use the manual button guide to exit recovery."
    ),
    "exit.command_fail": (
        "Failed to send command to the device ({exc}). "
        "Use the manual button guide to exit recovery."
    ),
    "exit.dfu_reenumerate_ok": (
        "USB re-enumeration attempt was sent (best-effort operation). "
        "Verify whether the device exited DFU; in many cases this is not "
        "sufficient. If the device is still in DFU, use the manual button guide."
    ),
    "exit.dfu_reenumerate_fail": (
        "Could not send the USB re-enumeration. "
        "Use the manual button guide to exit DFU "
        "(usually disconnecting or holding the Side button is enough)."
    ),
    "exit.dfu_no_location": (
        "The device does not expose a locationID; cannot attempt "
        "USB re-enumeration. "
        "Use the manual button guide to exit DFU."
    ),

    # application/use_cases/forget_device.py
    "forget.no_location": (
        "The device does not have a registered locationID; "
        "cannot attempt USB re-enumeration."
    ),
    "forget.ok": (
        "USB re-enumeration attempt was sent "
        "(best-effort operation; actual success depends on hardware)."
    ),
    "forget.fail": (
        "Could not re-enumerate the device on the USB bus. "
        "This is expected if IOKit is not available or if the locationID "
        "no longer corresponds to an active device."
    ),
}
