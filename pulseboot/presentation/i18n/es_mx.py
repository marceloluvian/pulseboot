# -*- coding: utf-8 -*-
"""Message catalog in Latin American Spanish / Mexico (es-MX).

MESSAGES dict with ALL user-visible text keys for the Presentation layer.
Values are byte-for-byte identical to the original strings embedded in the
code before the catalog was extracted; this ensures the default (es-MX)
output does not change.

Rules:
- Parameterized texts use str.format() syntax: {param}.
- No emojis.
- Key identifiers in English (dots as namespace separators).
- This module imports nothing external; it is a pure dictionary.
"""

MESSAGES: dict = {
    # ------------------------------------------------------------------
    # CLI — parser.py
    # ------------------------------------------------------------------
    "cli.description": (
        "{app_name} v{app_version}\n"
        "Gestiona el modo de recuperación de dispositivos iOS conectados por USB.\n"
        "Alternativa sin dependencias externas a herramientas como ReiBoot."
    ),
    "cli.epilog": (
        "códigos de salida:\n"
        "  0    Éxito.\n"
        "  1    Error (al detectar dispositivos, al entrar a recovery, o error\n"
        "       inesperado de la TUI).\n"
        "  2    Salida de recovery o DFU no lograda (best-effort fallido).\n"
        "  130  Interrupción por el usuario (Ctrl-C).\n"
        "\n"
        "SEGURIDAD: no ejecutar --enter ni --exit contra un dispositivo que no sea un\n"
        "equipo de prueba dedicado y con consentimiento.\n"
        "\n"
        "Pulseboot no esta afiliado ni respaldado por Apple Inc.\n"
        "Apple, iPhone e iPad son marcas de Apple Inc."
    ),
    "cli.flag.status": "Imprime el estado de los dispositivos conectados.",
    "cli.flag.json": "Formatea la salida de --status en JSON. Requiere --status.",
    "cli.flag.enter": (
        "Entra al modo recuperación (requiere par record válido). "
        "ATENCIÓN: reinicia el dispositivo."
    ),
    "cli.flag.exit": (
        "Intenta salir del modo recuperación o DFU (best-effort). "
        "ATENCIÓN: puede reiniciar el dispositivo. "
        "El resultado no está garantizado."
    ),
    "cli.flag.udid": "Selecciona el dispositivo por UDID cuando hay varios conectados.",
    "cli.flag.no_tui": "Fuerza el modo CLI; sin otra acción muestra esta ayuda.",
    "cli.flag.lang": "Idioma de la interfaz: es (español, por defecto) o en (inglés).",
    "cli.flag.diagnose": (
        "Muestra el diagnóstico de solo lectura del dispositivo. "
        "Combinable con --json y --udid. Solo en modo Normal."
    ),
    "cli.flag.verbose": (
        "Muestra mensajes de depuración en stderr (sin secretos). "
        "Útil para diagnóstico de conectividad con lockdownd."
    ),

    # ------------------------------------------------------------------
    # CLI — runner.py + formatters.py (--diagnose)
    # ------------------------------------------------------------------
    "runner.diagnose.no_device": (
        "Error: no se encontró un dispositivo en modo Normal para diagnosticar."
    ),
    "runner.diagnose.no_device_detail": (
        "Conecta el dispositivo y asegúrate de que esté en modo Normal."
    ),
    "runner.diagnose.no_device_by_udid": (
        "Error: no se encontró dispositivo Normal con UDID {udid}."
    ),
    "runner.diagnose.header": "Diagnóstico del dispositivo",
    "runner.diagnose.udid_line": "UDID: {udid}",
    "runner.diagnose.no_data": (
        "Sin diagnóstico disponible (lockdown no accesible en este modo)."
    ),
    "runner.diagnose.not_available": "no disponible",
    "runner.diagnose.field.ios_version": "Versión de iOS:      ",
    "runner.diagnose.field.build": "Build:               ",
    "runner.diagnose.field.device_class": "Clase de disp.:      ",
    "runner.diagnose.field.product_type": "Tipo de producto:    ",
    "runner.diagnose.field.hardware_model": "Modelo de hardware:  ",
    "runner.diagnose.field.serial_number": "Número de serie:     ",
    "runner.diagnose.field.udid": "UDID (lockdown):     ",
    "runner.diagnose.field.battery": "Batería:             ",
    "runner.diagnose.field.storage": "Almacenamiento:      ",
    "runner.diagnose.field.ecid": "ECID:                ",
    "runner.diagnose.field.activation_state": "Estado activación:   ",

    # ------------------------------------------------------------------
    # CLI — formatters.py
    # ------------------------------------------------------------------
    "fmt.no_devices": "Sin dispositivos detectados.",
    "fmt.devices_count": "Dispositivos detectados: {count}",
    "fmt.col.udid": "UDID",
    "fmt.col.mode": "Modo",
    "fmt.col.variant": "Variante",
    "fmt.col.connection": "Conexión",
    "fmt.col.source": "Origen",

    # ------------------------------------------------------------------
    # CLI — runner.py
    # ------------------------------------------------------------------
    "runner.error.detect": "Error al detectar dispositivos: {exc}",
    "runner.warn.source": "Aviso: {detail}",
    "runner.enter.progress": "Enviando orden de recuperación a {udid}...",
    "runner.enter.error.ambiguous": (
        "Error: hay varios dispositivos conectados. Especifica el UDID:"
    ),
    "runner.enter.error.not_found": (
        "Error: no se encontró un dispositivo en modo Normal."
    ),
    "runner.enter.error.not_found_detail": (
        "Verifica que el dispositivo esté conectado y desbloqueado."
    ),
    "runner.enter.error.not_paired": (
        "Error: el dispositivo no está emparejado con esta Mac."
    ),
    "runner.enter.error.not_paired_detail": (
        "Conecta el dispositivo, desbloquea la pantalla y acepta\n"
        "'Confiar en esta computadora', luego reintenta."
    ),
    "runner.enter.error.not_trusted": "Error: lockdownd rechazó el emparejamiento.",
    "runner.enter.error.not_trusted_detail": (
        "Desbloquea el dispositivo y acepta 'Confiar en esta computadora',\n"
        "luego reintenta."
    ),
    "runner.enter.error.tls": (
        "Error: no se pudo establecer comunicación segura con el dispositivo."
    ),
    "runner.enter.error.tls_detail": (
        "Esto puede ocurrir si el par record está dañado o si el dispositivo\n"
        "fue emparejado en otro Mac. Prueba:\n"
        "  1. Desconecta y vuelve a conectar el dispositivo.\n"
        "  2. En el dispositivo: Configuración > General > Transferir o\n"
        "     Restablecer > Restablecer > Restablecer ubicación\n"
        "     y privacidad.\n"
        "  3. Acepta 'Confiar en esta computadora' y reintenta."
    ),
    "runner.enter.success": (
        "Orden enviada. El dispositivo reiniciará y entrará a recovery."
    ),
    "runner.enter.refresh": "Refresco en 3 s para confirmar el cambio de modo.",
    "runner.exit.progress": "Intentando sacar el dispositivo de {mode} (best-effort)...",
    "runner.exit.success": "El dispositivo salió de {mode}.",
    "runner.exit.warn": (
        "Aviso: el intento de salir de recovery no logró el resultado."
    ),

    # ------------------------------------------------------------------
    # TUI — app.py — status messages (line [F])
    # ------------------------------------------------------------------
    "tui.status.initializing": "Iniciando...",
    "tui.status.quit_confirm": (
        "Operación en curso. Presiona [q] de nuevo para salir."
    ),
    "tui.status.refreshing": "Actualizando lista de dispositivos...",
    "tui.status.error_detect": "Error al detectar dispositivos.",
    "tui.status.warn_usbmux": (
        "Aviso: usbmuxd no disponible — los dispositivos en Normal no se detectan"
    ),
    "tui.status.warn_iokit": (
        "Aviso: IOKit no disponible — los dispositivos en Recovery/DFU no se detectan"
    ),
    "tui.status.no_devices": "Sin dispositivos detectados",
    "tui.status.one_device": "Listo — 1 dispositivo detectado",
    "tui.status.nth_device": "Dispositivo {idx} de {n} seleccionado",
    "tui.status.lang_changed": "Idioma: español",
    "tui.status.udid_copied": "UDID copiado al portapapeles",
    "tui.status.copy_failed": "No se pudo copiar al portapapeles",

    # ------------------------------------------------------------------
    # TUI — app.py — confirmation dialog
    # ------------------------------------------------------------------
    "tui.dialog.title": "Confirmar operación",
    "tui.dialog.cancel": "[ Cancelar ]",
    "tui.dialog.confirm": "[ Confirmar ]",
    "tui.dialog.device_line": "Dispositivo: {name}  ({mode})",
    "tui.dialog.enter.body": (
        "Poner el dispositivo en modo recuperación\n"
        "\n"
        "ATENCIÓN: el dispositivo se reiniciará. Las apps en primer\n"
        "plano se interrumpirán y el arranque pasará a modo\n"
        "recuperación. Esto NO borra datos del usuario."
    ),
    "tui.dialog.exit_recovery.desc": (
        "Intentar sacar el dispositivo del modo recuperación"
    ),
    "tui.dialog.exit_recovery.warning": (
        "ATENCIÓN: el dispositivo se reiniciará. El éxito no\n"
        "está garantizado (operación best-effort); si no funciona,\n"
        "se mostrarán instrucciones manuales."
    ),
    "tui.dialog.exit_dfu.desc": "Intentar sacar el dispositivo del modo DFU",
    "tui.dialog.exit_dfu.warning": (
        "ATENCIÓN: se intentará una re-enumeración USB (sin comandos\n"
        "de texto de iBoot). El resultado no está garantizado.\n"
        "La guía de salida manual estará disponible siempre,\n"
        "tanto si el intento tiene éxito como si no."
    ),

    # ------------------------------------------------------------------
    # TUI — app.py — enter recovery operation
    # ------------------------------------------------------------------
    "tui.op.enter.progress": "Enviando orden de recuperación... espera.",
    "tui.op.enter.success": (
        "Orden enviada. Esperando que el dispositivo entre a recovery..."
    ),
    "tui.op.enter.log_ok": "[{time}] Entrar a recovery: OK",
    "tui.op.enter.error.not_paired_status": (
        "Error: el dispositivo no está emparejado."
    ),
    "tui.op.enter.error.not_paired_log": (
        "[{time}] Entrar a recovery: fallido\n"
        " El dispositivo no está emparejado con esta Mac.\n"
        " Conecta el dispositivo, desbloquea la pantalla y acepta\n"
        " 'Confiar en esta computadora', luego reintenta."
    ),
    "tui.op.enter.error.not_trusted_status": (
        "Error: el dispositivo rechazó el emparejamiento."
    ),
    "tui.op.enter.error.not_trusted_log": (
        "[{time}] Entrar a recovery: fallido\n"
        " lockdownd rechazó el HostID. Desbloquea el dispositivo y acepta\n"
        " 'Confiar en esta computadora', luego reintenta."
    ),
    "tui.op.enter.error.tls_status": (
        "No se pudo establecer la conexión segura con el dispositivo."
    ),
    "tui.op.enter.error.tls_log": (
        "[{time}] Entrar a recovery: fallido\n"
        " El handshake TLS no se completó. El Python del sistema\n"
        " (LibreSSL) puede no soportar el cifrado requerido por este\n"
        " dispositivo. Prueba con un Python compilado con OpenSSL, o\n"
        " verifica que el par record esté actualizado."
    ),
    "tui.op.enter.error.generic_log": "[{time}] Entrar a recovery: fallido\n {exc}",

    # ------------------------------------------------------------------
    # TUI — app.py — exit recovery/DFU operation
    # ------------------------------------------------------------------
    "tui.op.exit.progress_dfu": "Intentando salir de DFU... espera.",
    "tui.op.exit.progress_recovery": "Intentando salir de recovery... espera.",
    "tui.op.exit.success_dfu_status": "Intento emitido. Verificando...",
    "tui.op.exit.log_ok_dfu": "[{time}] Salir de DFU: OK tras intento USB",
    "tui.op.exit.success_recovery_status": "El dispositivo salió de recovery.",
    "tui.op.exit.log_ok_recovery": "[{time}] Salir de recovery: OK",
    "tui.op.exit.error_status": "No se logró salir de recovery. Ver Guía.",
    "tui.op.exit.log_fail": (
        "[{time}] Salir de {mode}: fallido (best-effort)\n"
        " {msg}\n"
        " Ver pestaña Guía para instrucciones manuales."
    ),
    "tui.op.exit.log_error": "[{time}] Salir de recovery: error\n {exc}",

    # ------------------------------------------------------------------
    # TUI — app.py — forget device operation
    # ------------------------------------------------------------------
    "tui.op.forget.progress": "Olvidando dispositivo...",
    "tui.op.forget.success_status": "Dispositivo olvidado. Re-enumeración USB iniciada.",
    "tui.op.forget.success_log": (
        "[{time}] Olvidar {name}: OK\n"
        " El dispositivo fue quitado de la vista. La re-enumeración\n"
        " USB se inició correctamente."
    ),
    "tui.op.forget.warn_status": "Dispositivo olvidado. Re-enumeración no disponible.",
    "tui.op.forget.warn_log": (
        "[{time}] Olvidar {name}: OK (vista limpiada)\n"
        " {msg}\n"
        " Si el dispositivo sigue conectado, presiona [r] para volver\n"
        " a detectarlo."
    ),

    # ------------------------------------------------------------------
    # TUI — app.py — terminal too small screen
    # ------------------------------------------------------------------
    "tui.too_small.line1": "  Terminal demasiado",
    "tui.too_small.line2": "  pequeña.",
    "tui.too_small.minimum": "  Mínimo requerido:",
    "tui.too_small.size": "  {cols} columnas x {rows} filas",
    "tui.too_small.actual": "  Actual: {cols} x {rows}",
    "tui.too_small.resize": "  Amplía la ventana; la TUI",
    "tui.too_small.resize2": "  se redibujará sola.",
    "tui.too_small.quit": "  [q] salir",

    # ------------------------------------------------------------------
    # TUI — app.py + device_list.py — device name
    # ------------------------------------------------------------------
    "tui.device.name_fallback": "Dispositivo",

    # ------------------------------------------------------------------
    # TUI — device_list.py — panels [B] and [C]
    # ------------------------------------------------------------------
    "tui.panel.status_header": " ESTADO",
    "tui.panel.devices_header": " DISPOSITIVOS",
    "tui.panel.no_devices": "  Sin dispositivos",
    "tui.source.available": "disponible",
    "tui.source.unavailable": "NO DISP",

    # ------------------------------------------------------------------
    # TUI — device_detail.py — tabs and fields
    # ------------------------------------------------------------------
    # Actions tab (first tab; short forms used when width is tight).
    "tui.tab.actions": "Acciones",
    "tui.tab.actions_short": "Acc.",
    "tui.tab.detail": "Detalle",
    "tui.tab.detail_short": "Det.",
    "tui.tab.guide": "Guía",
    "tui.tab.guide_short": "Guía",
    "tui.tab.log": "Bitácora",
    "tui.tab.log_short": "Bitác.",
    # Diagnostics tab.
    "tui.tab.diagnose": "Diagnóstico",
    "tui.tab.diagnose_short": "Diag.",
    "tui.diagnose.no_device": " Sin dispositivo seleccionado.",
    "tui.diagnose.not_normal": " Diagnóstico no disponible en modo {mode}.",
    "tui.diagnose.loading": " Cargando diagnóstico...",
    "tui.diagnose.not_available": "no disponible",
    "tui.diagnose.field.ios_version": "iOS:",
    "tui.diagnose.field.build": "Build:",
    "tui.diagnose.field.device_class": "Clase:",
    "tui.diagnose.field.product_type": "Tipo:",
    "tui.diagnose.field.hardware_model": "Hardware:",
    "tui.diagnose.field.serial_number": "Serie:",
    "tui.diagnose.field.udid": "UDID:",
    "tui.diagnose.field.battery": "Batería:",
    "tui.diagnose.field.storage": "Almacén:",
    "tui.diagnose.field.ecid": "ECID:",
    "tui.diagnose.field.activation_state": "Activación:",
    "tui.detail.no_device": " Sin dispositivo seleccionado.",
    "tui.detail.hint1": " Conecta un dispositivo iOS por USB y presiona [r]",
    "tui.detail.hint2": " para detectarlo, o espera el refresco automático (~2 s).",
    "tui.detail.field.mode": "Modo:",
    "tui.detail.field.variant": "Variante DFU:",
    "tui.detail.field.udid": "UDID:",
    "tui.detail.field.product": "Producto:",
    "tui.detail.field.connection": "Conexión:",
    "tui.detail.field.source": "Origen:",
    # Pairing status field.
    # Value text makes clear that "par record" != "trust activo".
    "tui.detail.field.paired": "Emparejado:",
    "tui.detail.value.paired_yes": "si (par record)",
    "tui.detail.value.paired_no": "no",
    "tui.detail.value.paired_na": "-",
    "tui.guide.empty": " (sin guía disponible)",
    "tui.log.empty": " (sin actividad en esta sesión)",

    # ------------------------------------------------------------------
    # TUI — device_actions.py — actions tab content
    # ------------------------------------------------------------------
    "tui.actions.header": "ACCIONES — {name} ({mode})",
    "tui.actions.enter_recovery": "Entrar a modo recuperación",
    "tui.actions.exit_recovery": "Salir de modo recuperación",
    "tui.actions.exit_dfu": "Salir de modo DFU",
    "tui.actions.guide": "Abrir guía",
    "tui.actions.diagnose": "Diagnóstico del dispositivo",
    "tui.actions.forget": "Olvidar dispositivo",
    "tui.actions.refresh": "Refrescar lista de dispositivos",
    "tui.actions.copy_udid": "Copiar UDID al portapapeles",
    "tui.actions.best_effort_suffix": "(intento)",
    "tui.actions.best_effort_footnote": "* Intento: puede requerir pasos manuales.",
    "tui.actions.disabled_diagnose": "(solo en modo Normal)",
    "tui.actions.disabled_generic": "(no disponible)",
    "tui.actions.hint_focus_list": " Sin dispositivo seleccionado.",
    "tui.actions.hint_nav": " [Arriba/Abajo] mover  [Enter] ejecutar  [Esc] volver",

    # ------------------------------------------------------------------
    # TUI — help_overlay.py — help overlay
    # ------------------------------------------------------------------
    "tui.help.title": " Ayuda ",
    "tui.help.nav_header": "  Navegación",
    "tui.help.nav_arrows": "  Flechas arriba / abajo   Mover selección en la lista",
    "tui.help.nav_jk": "  j / k                    Mover selección (estilo vim)",
    "tui.help.nav_tab": "  Tab                      Cambiar foco entre paneles",
    "tui.help.nav_lr": "  Flechas izq. / der.      Cambiar pestaña (foco en panel D)",
    "tui.help.nav_click": "  Clic del mouse           Seleccionar / activar botón",
    "tui.help.nav_click_note": "                           (si la terminal lo soporta)",
    "tui.help.actions_header": "  Acciones sobre el dispositivo seleccionado",
    "tui.help.action_e": "  e   Entrar a recovery         (solo en modo Normal)",
    "tui.help.action_x": "  x   Salir de recovery / DFU   (best-effort)",
    "tui.help.action_d": "  d   Abrir pestaña Guía",
    "tui.help.action_c": "  c   Copiar UDID al portapapeles",
    "tui.help.action_k": "  o   Olvidar dispositivo de la vista (reversible con [r]",
    "tui.help.action_k_note": "        si el dispositivo sigue conectado)",
    "tui.help.action_r": "  r   Refrescar / re-detectar dispositivos",
    "tui.help.action_l": "  l   Cambiar idioma (es/en)",
    "tui.help.general_header": "  General",
    "tui.help.general_q": "  ?       Mostrar / cerrar esta ayuda",
    "tui.help.general_quit": "  q       Salir de la TUI",
    "tui.help.general_ctrlc": "  Ctrl-C  Salir (interrupción; código 130)",
    "tui.help.general_esc": "  Esc     Cancelar diálogo / cerrar overlay",
    "tui.help.note": "  Nota: [e] y [x] reinician el dispositivo y piden",
    "tui.help.note2": "  confirmación antes de ejecutarse. [x] es best-effort.",
    "tui.help.action_enter": "  Enter  Abrir menu de acciones (foco en lista con dispositivo)",
    "tui.help.close": "  Presiona [?] o Esc para cerrar.",
    "tui.help.disclaimer1": "  Pulseboot no esta afiliado ni respaldado por Apple Inc.",
    "tui.help.disclaimer2": "  Apple, iPhone e iPad son marcas de Apple Inc.",

    # ------------------------------------------------------------------
    # TUI — status_bar.py — shortcut bar segments [E]
    # ------------------------------------------------------------------
    "tui.bar.guide": "[d] guía",
    "tui.bar.forget": "[o] olvidar",
    "tui.bar.tab": "[Tab] panel",
    "tui.bar.refresh_short": "[r]",
    "tui.bar.help_short": "[?]",
    "tui.bar.quit_short": "[q]",
    "tui.bar.refresh_long": "[r] refrescar",
    "tui.bar.help_long": "[?] ayuda",
    "tui.bar.quit_long": "[q] salir",
    "tui.bar.actions": "[Enter] acciones",
    "tui.bar.execute": "[Enter] ejecutar",
    "tui.bar.tabs_lr": "[Izq/Der] pestanas",
    "tui.bar.enter": "[e] entrar recovery",
    "tui.bar.exit_long": "[x] salir (intento)",
    "tui.bar.exit_mid": "[x] salir*",
    "tui.bar.exit_short": "[x]",
    "tui.bar.exit_dfu_long": "[x] salir DFU (intento)",
    "tui.bar.exit_dfu_mid": "[x] salir DFU*",
    "tui.bar.exit_dfu_short": "[x]",
    "tui.bar.in_progress": "Operación en progreso...",
    "tui.bar.lang": "[l] idioma",

    # ------------------------------------------------------------------
    # Text guides — guides.py
    # ------------------------------------------------------------------
    "guide.dfu_enter.header": (
        "  Cómo entrar a DFU según el modelo del dispositivo\n\n"
        "  IMPORTANTE: la entrada a DFU requiere la secuencia física de botones.\n"
        "  No es posible forzar el modo DFU por software.\n"
    ),
    "guide.dfu_enter.footer": (
        "\n\n  Si no sabes el modelo, sigue el grupo que corresponda y\n"
        "  presiona [r] para confirmar que el dispositivo entró a DFU."
    ),
    "guide.dfu_enter.group_a": (
        "  Grupo A — Face ID (iPhone 8 / SE 2a/3a gen / iPhone X y posteriores):\n"
        "    1. Presiona rápidamente el botón de Volumen arriba.\n"
        "    2. Presiona rápidamente el botón de Volumen abajo.\n"
        "    3. Mantén presionado el botón lateral hasta que la pantalla\n"
        "       se apague (aprox. 10 s). NO la sueltes aunque aparezca\n"
        "       el modo recovery.\n"
        "    4. Sin soltar el lateral, mantén presionado Volumen abajo\n"
        "       durante 5 s.\n"
        "    5. Suelta el botón lateral sin soltar Volumen abajo.\n"
        "    6. Mantén presionado Volumen abajo 10 s más.\n"
        "    7. La pantalla debe quedar NEGRA. Si ves el logo de Apple,\n"
        "       repite desde el paso 1.\n"
        "    Presiona [r] para confirmar que el dispositivo entró a DFU."
    ),
    "guide.dfu_enter.group_b": (
        "  Grupo B — iPhone 7 / 7 Plus (sin botón Home, sin Face ID):\n"
        "    1. Mantén presionados el botón lateral y Volumen abajo\n"
        "       al mismo tiempo durante 10 s.\n"
        "    2. Suelta el botón lateral sin soltar Volumen abajo.\n"
        "    3. Mantén presionado Volumen abajo 5 s más.\n"
        "    4. La pantalla debe quedar NEGRA.\n"
        "    Presiona [r] para confirmar que el dispositivo entró a DFU."
    ),
    "guide.dfu_enter.group_c": (
        "  Grupo C — iPhone 6s y anteriores (con botón Home físico):\n"
        "    1. Mantén presionados el botón Home y el botón\n"
        "       superior/lateral al mismo tiempo durante 10 s.\n"
        "    2. Suelta el botón superior/lateral sin soltar Home.\n"
        "    3. Mantén presionado Home 5 s más.\n"
        "    4. La pantalla debe quedar NEGRA.\n"
        "    Presiona [r] para confirmar que el dispositivo entró a DFU."
    ),
    "guide.exit.header": (
        "  Cómo salir de recovery o DFU manualmente\n\n"
        "  El intento por software no logró el resultado esperado.\n"
    ),
    "guide.exit.footer": (
        "\n\n  Presiona [r] después de soltar para confirmar el cambio de modo."
    ),
    "guide.exit.group_a": (
        "  Grupo A — Face ID (iPhone 8 / SE 2a/3a gen / iPhone X y posteriores):\n"
        "    1. Presiona rápidamente Volumen arriba.\n"
        "    2. Presiona rápidamente Volumen abajo.\n"
        "    3. Mantén presionado el botón lateral hasta que aparezca\n"
        "       el logo de Apple (aprox. 10-15 s).\n"
        "    4. Suelta al ver el logo."
    ),
    "guide.exit.group_b": (
        "  Grupo B — iPhone 7 / 7 Plus (sin botón Home, sin Face ID):\n"
        "    1. Mantén presionados el botón lateral y Volumen abajo.\n"
        "    2. Suelta cuando aparezca el logo de Apple."
    ),
    "guide.exit.group_c": (
        "  Grupo C — iPhone 6s y anteriores (con botón Home físico):\n"
        "    1. Mantén presionados el botón Home y el botón\n"
        "       superior/lateral.\n"
        "    2. Suelta cuando aparezca el logo de Apple."
    ),

    # iPad groups. Confidence: medium; not validated against iPad hardware.
    "guide.dfu_enter.group_d": (
        "  Grupo D — iPad sin botón de inicio\n"
        "  (iPad Pro 11\", iPad Pro 12.9\" 3a gen+, iPad Air 4a gen+,\n"
        "  iPad mini 6a gen+, iPad 10a gen+):\n"
        "    1. Presiona rápidamente el botón de Volumen arriba.\n"
        "    2. Presiona rápidamente el botón de Volumen abajo.\n"
        "    3. Mantén presionado el botón superior hasta que la pantalla\n"
        "       se apague (aprox. 10 s). NO lo sueltes aunque aparezca\n"
        "       el modo recovery.\n"
        "    4. Sin soltar el superior, mantén presionado Volumen abajo\n"
        "       durante 5 s.\n"
        "    5. Suelta el botón superior sin soltar Volumen abajo.\n"
        "    6. Mantén presionado Volumen abajo 10 s más.\n"
        "    7. La pantalla debe quedar NEGRA. Si ves el logo de Apple,\n"
        "       repite desde el paso 1.\n"
        "    Presiona [r] para confirmar que el dispositivo entró a DFU."
    ),
    "guide.dfu_enter.group_e": (
        "  Grupo E — iPad con botón de inicio\n"
        "  (iPad, iPad Air 1a-3a gen, iPad mini 1a-5a gen,\n"
        "  iPad Pro 9.7\"/10.5\"/12.9\" 1a-2a gen):\n"
        "    1. Mantén presionados el botón de inicio y el botón\n"
        "       superior al mismo tiempo durante 10 s.\n"
        "    2. Suelta el botón superior sin soltar el de inicio.\n"
        "    3. Mantén presionado el botón de inicio 5 s más.\n"
        "    4. La pantalla debe quedar NEGRA.\n"
        "    Presiona [r] para confirmar que el dispositivo entró a DFU."
    ),
    "guide.exit.group_d": (
        "  Grupo D — iPad sin botón de inicio:\n"
        "    1. Presiona rápidamente Volumen arriba.\n"
        "    2. Presiona rápidamente Volumen abajo.\n"
        "    3. Mantén presionado el botón superior hasta que aparezca\n"
        "       el logo de Apple (aprox. 10-15 s).\n"
        "    4. Suelta al ver el logo."
    ),
    "guide.exit.group_e": (
        "  Grupo E — iPad con botón de inicio:\n"
        "    1. Mantén presionados el botón de inicio y el botón superior.\n"
        "    2. Suelta cuando aparezca el logo de Apple."
    ),

    # ------------------------------------------------------------------
    # CLI — runner.py (--watch)
    # ------------------------------------------------------------------
    "cli.flag.watch": (
        "Monitorea cambios de dispositivos en tiempo real (re-detecta en bucle). "
        "Combinable con --json y --udid. Termina con Ctrl-C."
    ),
    "runner.watch.header": "Monitoreo en tiempo real. Presiona Ctrl-C para salir.",
    "runner.watch.no_devices": "Sin dispositivos al iniciar.",
    "runner.watch.one_device": "Dispositivo al iniciar: {label} [{mode}]",
    "runner.watch.n_devices": "{count} dispositivos al iniciar.",
    "runner.watch.connected": "[{ts}] Conectado:      {label}  [{mode}]",
    "runner.watch.disconnected": "[{ts}] Desconectado:  {label}",
    "runner.watch.mode_changed": "[{ts}] Cambio de modo: {label}  {mode_before} -> {mode_after}",

    # ------------------------------------------------------------------
    # Presentation — diagnostics field formatting (battery + storage).
    # Used by format_battery() and format_storage() in presentation/cli/formatters.py.
    # ------------------------------------------------------------------
    "diag.battery.charging": "{level}% (cargando)",
    "diag.battery.not_charging": "{level}%",
    "diag.storage.used_of_total": "{used:.1f} GB usados de {total:.1f} GB",
    "diag.storage.total_only": "{total:.1f} GB",

    # ------------------------------------------------------------------
    # main.py
    # ------------------------------------------------------------------
    "main.interrupted": "\nInterrumpido por el usuario.",

    # ------------------------------------------------------------------
    # Domain and Application error translations by message_key.
    # The es-MX text must be byte-for-byte identical to the string carried
    # by the exception as str(exc), so fallback and catalog produce the
    # same result in es-MX.
    # ------------------------------------------------------------------

    # domain/rules.py — pick_device()
    "error.device_not_found_by_udid": (
        "no se encontró un dispositivo con UDID {udid}."
    ),
    "error.device_not_found": (
        "no hay dispositivos que cumplan el criterio."
    ),
    "error.ambiguous_device": (
        "hay varios dispositivos; especifica el UDID para elegir uno."
    ),

    # application/use_cases/enter_recovery.py
    "error.device_no_udid": (
        "El dispositivo no expone un UDID reconocible; no se puede leer "
        "el pair record. Conecta el dispositivo y acepta 'Confiar'."
    ),
    "error.device_not_paired": (
        "El dispositivo no esta emparejado con esta Mac. "
        "Conecta el dispositivo, desbloquea y acepta 'Confiar' cuando "
        "aparezca el dialogo en la pantalla del telefono, luego reintenta."
    ),
    "error.no_device_id": (
        "El dispositivo no tiene un ID de usbmux asignado; "
        "no se puede abrir el canal con lockdownd."
    ),
    "error.tunnel_failed": (
        "No se pudo establecer el canal con lockdownd: {detail}."
    ),

    # application/use_cases/exit_recovery.py
    "error.device_wrong_mode": (
        "El dispositivo no está en Recovery ni DFU "
        "(modo actual: {mode}); no se puede salir de recovery."
    ),

    # infrastructure/lockdown/adapter.py
    "error.device_not_trusted": (
        "lockdownd rechazó el HostID del host: desbloquea el dispositivo "
        "y acepta Confiar en esta Mac, luego reintenta."
    ),
    "error.tls_handshake": (
        "falló el handshake TLS con lockdownd. El Python del sistema "
        "(LibreSSL) puede no ser compatible con este dispositivo; "
        "prueba con un Python compilado contra OpenSSL."
    ),
    "error.enter_recovery_rejected": (
        "lockdownd rechazó EnterRecovery: {detail}."
    ),
    "error.enter_recovery_unexpected": (
        "error inesperado al intentar entrar a recovery: {detail}."
    ),

    # infrastructure/iokit/iboot.py
    "error.ioctl_unavailable": (
        "IOKit no está disponible; usa la guía de botones manual."
    ),
    "error.usb_transfer": (
        "falló el control transfer USB al iBoot: {detail}."
    ),
    "error.recovery_command": (
        "error al enviar comandos al iBoot: {detail}."
    ),

    # ------------------------------------------------------------------
    # Best-effort operation results — OperationResult.
    # Presentation renders these with t(key, **params) in the active language.
    # ------------------------------------------------------------------

    # application/use_cases/exit_recovery.py
    "exit.recovery_ok": (
        "El dispositivo está saliendo del modo de recuperación; "
        "espera a que reinicie."
    ),
    "exit.iokit_down": (
        "IOKit no está disponible en este entorno. "
        "Usa la guía de botones manual para salir de recovery."
    ),
    "exit.command_fail": (
        "Falló el envío del comando al dispositivo ({exc}). "
        "Usa la guía de botones manual para salir de recovery."
    ),
    "exit.dfu_reenumerate_ok": (
        "Se emitió el intento de re-enumeración USB (operación best-effort). "
        "Verifica si el dispositivo salió de DFU; en muchos casos esto no es "
        "suficiente. Si el equipo sigue en DFU, usa la guía de botones manual."
    ),
    "exit.dfu_reenumerate_fail": (
        "No fue posible emitir la re-enumeración USB. "
        "Usa la guía de botones manual para salir de DFU "
        "(generalmente basta desconectar o mantener el botón lateral)."
    ),
    "exit.dfu_no_location": (
        "El dispositivo no expone un locationID; no se puede intentar la "
        "re-enumeración USB. "
        "Usa la guía de botones manual para salir de DFU."
    ),

    # application/use_cases/forget_device.py
    "forget.no_location": (
        "El dispositivo no tiene un locationID registrado; "
        "no se puede intentar la re-enumeración USB."
    ),
    "forget.ok": (
        "Se emitió el intento de re-enumeración USB "
        "(operación best-effort; el éxito real depende del hardware)."
    ),
    "forget.fail": (
        "No fue posible re-enumerar el dispositivo en el bus USB. "
        "Esto es esperado si IOKit no está disponible o si el locationID "
        "ya no corresponde a un dispositivo activo."
    ),
}
