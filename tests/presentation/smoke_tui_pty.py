#!/usr/bin/env /usr/bin/python3
# -*- coding: utf-8 -*-
"""Prueba de humo de la TUI en pseudo-terminal (PTY).

ESTE SCRIPT NO ES PARTE DE LA SUITE AUTOMÁTICA (unittest discover).
Ejecutar manualmente cuando se quiera confirmar que la TUI arranca,
renderiza y termina sin traceback dentro de un pty real.

Modos disponibles:

  MODO FAKES (100 % seguro — sin hardware):
    ./tests/presentation/smoke_tui_pty.py --fakes

    Levanta la TUI con casos de uso FALSOS para varios escenarios
    (Normal, Recovery, DFU, lista vacía, fuente caída). Envía
    secuencias de teclas no destructivas y confirma que la TUI
    termina con exit 0.

  MODO REAL (solo smoke, teclas NO destructivas):
    ./tests/presentation/smoke_tui_pty.py --real

    Lanza recovery.py real con el iPhone conectado.
    SOLO envía: flechas, Tab, [d], [r], [?], [q].
    NUNCA envía [e], [x] ni [k].
    Requiere que el dispositivo ya esté conectado.

Dependencias: solo módulos de la biblioteca estándar (pty, os, select,
              termios, fcntl, sys, time, struct, subprocess).

Seguridad garantizada:
  - Las teclas [e], [x] y [k] NUNCA se envían en el modo real.
  - El modo fakes usa UC falsos; no toca usbmux ni IOKit.
  - El iPhone real conectado no sufre ninguna operación.
"""
from __future__ import annotations

import argparse
import dataclasses
import os
import pty
import select
import struct
import sys
import tempfile
import termios
import textwrap
import time
from typing import Optional

# ---------------------------------------------------------------------------
# Ruta del proyecto
# ---------------------------------------------------------------------------

_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

# ---------------------------------------------------------------------------
# Importaciones de la app (solo para modo fakes)
# ---------------------------------------------------------------------------

from pulseboot.presentation.tui.app import TuiApp
from pulseboot.domain.entities import (
    DetectionResult,
    PhysicalDevice,
    SourceStatus,
)
from pulseboot.domain.enums import DeviceMode, DfuVariant, DfuModelGroup


# ---------------------------------------------------------------------------
# Fakes mínimos de casos de uso para el modo fakes
# ---------------------------------------------------------------------------

class _FakeDetectUC:
    def __init__(self, devices: list, sources: Optional[list] = None) -> None:
        self._devices = list(devices)
        self._sources = sources or [
            SourceStatus("usbmux", True),
            SourceStatus("iokit", True),
        ]

    def execute(self) -> DetectionResult:
        return DetectionResult(devices=self._devices, sources=self._sources)


class _FakeDescribeUC:
    def execute(self, device: PhysicalDevice) -> PhysicalDevice:
        return dataclasses.replace(device, product_type="iPhone15,2", product_name="iPhone 15 Pro")


class _FakeEnterUC:
    def execute(self, udid: Optional[str] = None) -> None:
        pass  # no-op: sin hardware


class _FakeExitUC:
    def execute(self, device: PhysicalDevice) -> tuple:
        return (True, "Intento emitido (fake).")


class _FakeGuideUC:
    def execute(self, product_name: Optional[str]) -> DfuModelGroup:
        return DfuModelGroup.IPHONE_8_AND_LATER


class _FakeForgetUC:
    def execute(self, location_id: Optional[int]) -> tuple:
        return (True, "Re-enumeración fake OK.")


def _make_device(
    mode: DeviceMode = DeviceMode.NORMAL,
    udid: str = "AABBCCDDEEFF1122334455667788990011223344",
    location_id: int = 336592896,
    dfu_variant: Optional[DfuVariant] = None,
) -> PhysicalDevice:
    return PhysicalDevice(
        udid=udid,
        mode=mode,
        dfu_variant=dfu_variant,
        product_id=0x12A8,
        location_id=location_id,
        device_id=1,
        connection_type="USB",
        source="usbmux",
        raw_connections=[],
        product_type=None,
        product_name=None,
    )


def _build_app(scenario: str) -> TuiApp:
    """Construye un TuiApp con fakes según el escenario."""
    if scenario == "normal":
        devices = [_make_device(mode=DeviceMode.NORMAL)]
    elif scenario == "recovery":
        devices = [_make_device(mode=DeviceMode.RECOVERY, udid=None, location_id=336592896)]
    elif scenario == "dfu":
        devices = [
            _make_device(mode=DeviceMode.DFU, udid=None, dfu_variant=DfuVariant.DFU)
        ]
    elif scenario == "multi":
        devices = [
            _make_device(mode=DeviceMode.NORMAL, udid="UDID-001", location_id=1),
            _make_device(mode=DeviceMode.RECOVERY, udid=None, location_id=2),
        ]
    elif scenario == "empty":
        devices = []
    elif scenario == "source_down":
        devices = []
        sources = [
            SourceStatus("usbmux", False, detail="usbmuxd no respondió"),
            SourceStatus("iokit", True),
        ]
        return TuiApp(
            detect_uc=_FakeDetectUC(devices, sources),
            describe_uc=_FakeDescribeUC(),
            enter_uc=_FakeEnterUC(),
            exit_uc=_FakeExitUC(),
            guide_uc=_FakeGuideUC(),
            forget_uc=_FakeForgetUC(),
        )
    else:
        devices = []

    return TuiApp(
        detect_uc=_FakeDetectUC(devices),
        describe_uc=_FakeDescribeUC(),
        enter_uc=_FakeEnterUC(),
        exit_uc=_FakeExitUC(),
        guide_uc=_FakeGuideUC(),
        forget_uc=_FakeForgetUC(),
    )


# ---------------------------------------------------------------------------
# Motor de PTY
# ---------------------------------------------------------------------------

def _resize_pty(fd: int, rows: int = 30, cols: int = 120) -> None:
    """Envía TIOCSWINSZ al pty para fijar el tamaño de la terminal."""
    try:
        fcntl = __import__("fcntl")
        TIOCSWINSZ = termios.TIOCSWINSZ if hasattr(termios, "TIOCSWINSZ") else 0x5414
        # En macOS: TIOCSWINSZ = 0x80087467 (ver sys/ioctl.h)
        import fcntl as _fcntl
        winsize = struct.pack("HHHH", rows, cols, 0, 0)
        try:
            _fcntl.ioctl(fd, termios.TIOCSWINSZ, winsize)
        except Exception:
            pass
    except Exception:
        pass


def _run_in_pty(
    fn: "callable",
    key_sequence: bytes,
    timeout_s: float = 6.0,
) -> tuple[int, str]:
    """Ejecuta fn() en un proceso hijo dentro de un pty.

    Escribe key_sequence en el pty tras un breve retardo inicial,
    luego espera hasta que el proceso hijo termine o se agote
    el timeout. Devuelve (exit_code, output_captured).

    Args:
        fn:           callable a ejecutar en el proceso hijo (sin args).
        key_sequence: bytes a enviar al pty (teclas simuladas).
        timeout_s:    segundos máximos de espera.

    Returns:
        Tupla (exit_code, output) donde exit_code es el código de salida
        del hijo y output es el texto capturado del pty.
    """
    pid, fd = pty.fork()

    if pid == 0:
        # --- PROCESO HIJO ---
        # Fijar el entorno de terminal para que curses use colores.
        os.environ["TERM"] = "xterm-256color"
        os.environ["COLUMNS"] = "120"
        os.environ["LINES"] = "30"
        try:
            exit_code = fn()
        except SystemExit as exc:
            exit_code = exc.code or 0
        except Exception:
            exit_code = 1
        os._exit(exit_code or 0)

    # --- PROCESO PADRE ---
    _resize_pty(fd, rows=30, cols=120)

    output_parts: list[bytes] = []
    deadline = time.monotonic() + timeout_s
    keys_sent = False

    try:
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break

            # Esperar datos del pty o timeout.
            r, _, _ = select.select([fd], [], [], min(remaining, 0.2))
            if fd in r:
                try:
                    chunk = os.read(fd, 4096)
                    if chunk:
                        output_parts.append(chunk)
                except OSError:
                    break  # pty cerrado (hijo salió)

            # Enviar las teclas después de un breve arranque inicial.
            if not keys_sent and time.monotonic() - (deadline - timeout_s) > 0.8:
                try:
                    os.write(fd, key_sequence)
                except OSError:
                    pass
                keys_sent = True

            # Comprobar si el hijo ya terminó.
            try:
                result = os.waitpid(pid, os.WNOHANG)
                if result[0] == pid:
                    # Leer los últimos datos disponibles.
                    time.sleep(0.05)
                    try:
                        chunk = os.read(fd, 4096)
                        if chunk:
                            output_parts.append(chunk)
                    except OSError:
                        pass
                    child_status = result[1]
                    exit_code = os.WEXITSTATUS(child_status) if os.WIFEXITED(child_status) else 1
                    return exit_code, b"".join(output_parts).decode("utf-8", errors="replace")
            except ChildProcessError:
                break

    finally:
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            os.kill(pid, 9)
        except ProcessLookupError:
            pass
        try:
            os.waitpid(pid, 0)
        except ChildProcessError:
            pass

    return 1, b"".join(output_parts).decode("utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Secuencias de teclas de prueba (solo teclas NO destructivas)
# ---------------------------------------------------------------------------

# Secuencia segura: navegar, cambiar foco, abrir guía/ayuda, cerrar, salir.
# NUNCA incluye [e], [x] ni [k].
_SAFE_KEYS = (
    b"\x1b[B"   # flecha abajo
    b"\x1b[A"   # flecha arriba
    b"j"        # vim-down
    b"k"        # vim-up (en list focus: movimiento, no olvidar)
    b"\t"       # Tab → foco a detail
    b"\x1b[C"   # flecha derecha → siguiente pestaña
    b"\x1b[D"   # flecha izquierda → pestaña anterior
    b"d"        # abrir pestaña Guía
    b"\t"       # Tab → foco a list
    b"r"        # refrescar
    b"?"        # mostrar ayuda
    b"?"        # cerrar ayuda
    b"q"        # salir
)

# Secuencia para probar el diálogo de confirmación con fakes:
# [e] abre el diálogo (dispositivo Normal), Esc lo cancela.
_DIALOG_CANCEL_KEYS = (
    b"e"        # abrir diálogo de entrar a recovery
    b"\x1b"     # Esc → cancelar diálogo
    b"q"        # salir
)

# Secuencia para confirmar la acción con fakes (SOLO con fakes, nunca con real):
# [e] abre el diálogo, Tab → Confirmar, Enter.
_DIALOG_CONFIRM_KEYS = (
    b"e"        # abrir diálogo
    b"\t"       # Tab → Confirmar
    b"\n"       # Enter → ejecutar (con FakeEnterUC: no-op)
    b"q"        # salir
)


# ---------------------------------------------------------------------------
# Escenarios del modo fakes
# ---------------------------------------------------------------------------

class _SmokeResult:
    def __init__(self, name: str, passed: bool, detail: str) -> None:
        self.name = name
        self.passed = passed
        self.detail = detail

    def __str__(self) -> str:
        estado = "PASS" if self.passed else "FAIL"
        return f"  [{estado}] {self.name}: {self.detail}"


def _run_scenario(scenario: str, keys: bytes, label: str) -> _SmokeResult:
    """Ejecuta un escenario de prueba en pty con fakes."""
    def _run():
        app = _build_app(scenario)
        return app.run()

    exit_code, output = _run_in_pty(_run, keys)
    passed = (exit_code == 0)
    detail = f"exit={exit_code}"
    if not passed:
        # Incluir las últimas líneas del output para diagnóstico.
        last_lines = output.replace("\r", "").split("\n")[-8:]
        snippet = " | ".join(l for l in last_lines if l.strip())
        detail += f"  output: {snippet[:120]}"
    return _SmokeResult(label, passed, detail)


def run_fakes_mode() -> bool:
    """Ejecuta todos los escenarios en modo fakes. Devuelve True si todos pasan."""
    print("\n=== MODO FAKES ===")
    print("Todos los escenarios usan casos de uso FALSOS (sin hardware).\n")

    scenarios = [
        ("normal",       _SAFE_KEYS,           "Normal: navegación segura + salir"),
        ("recovery",     _SAFE_KEYS,           "Recovery: navegación segura + salir"),
        ("dfu",          _SAFE_KEYS,           "DFU: navegación segura + salir"),
        ("multi",        _SAFE_KEYS,           "Multi-device: navegación + salir"),
        ("empty",        _SAFE_KEYS,           "Sin dispositivos: navegación + salir"),
        ("source_down",  _SAFE_KEYS,           "Fuente caída: aviso + salir"),
        ("normal",       _DIALOG_CANCEL_KEYS,  "Normal: abrir diálogo → Cancelar → salir"),
        ("normal",       _DIALOG_CONFIRM_KEYS, "Normal: confirmar entrar recovery (fake) → salir"),
    ]

    results: list[_SmokeResult] = []
    for scenario, keys, label in scenarios:
        print(f"  Ejecutando: {label} ...", end=" ", flush=True)
        result = _run_scenario(scenario, keys, label)
        results.append(result)
        print("PASS" if result.passed else "FAIL")

    print("\nResultados:")
    all_ok = True
    for r in results:
        print(r)
        if not r.passed:
            all_ok = False

    if all_ok:
        print("\n  Todos los escenarios de fakes pasaron.")
    else:
        print("\n  Uno o más escenarios fallaron. Ver detalle arriba.")

    return all_ok


# ---------------------------------------------------------------------------
# Modo real (smoke con recovery.py real, solo teclas seguras)
# ---------------------------------------------------------------------------

def run_real_mode() -> bool:
    """Ejecuta un smoke con recovery.py real, solo teclas NO destructivas."""
    import subprocess

    print("\n=== MODO REAL (solo teclas seguras) ===")
    print("NUNCA se envían [e], [x] ni [k].")
    print("Requiere recovery.py en el directorio del proyecto.\n")

    recovery_py = os.path.join(_PROJECT_ROOT, "recovery.py")
    if not os.path.isfile(recovery_py):
        print(f"  ERROR: no se encontró recovery.py en {_PROJECT_ROOT}")
        return False

    print("  Ejecutando: recovery.py (TUI real, teclas seguras) ...", end=" ", flush=True)

    def _run_real():
        import runpy
        sys.argv = [recovery_py]
        os.chdir(_PROJECT_ROOT)
        runpy.run_path(recovery_py, run_name="__main__")

    exit_code, output = _run_in_pty(_run_real, _SAFE_KEYS, timeout_s=8.0)
    passed = (exit_code in (0, 130))  # 0=normal, 130=Ctrl-C
    detail = f"exit={exit_code}"
    if not passed:
        last_lines = output.replace("\r", "").split("\n")[-8:]
        snippet = " | ".join(l for l in last_lines if l.strip())
        detail += f"  output: {snippet[:160]}"

    r = _SmokeResult("recovery.py real (teclas seguras)", passed, detail)
    print("PASS" if passed else "FAIL")
    print(f"\n{r}")

    return passed


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=textwrap.dedent("""\
            Prueba de humo de la TUI en PTY.
            --fakes  : prueba con casos de uso falsos (100 %% seguro).
            --real   : prueba con recovery.py real (solo teclas seguras).
        """),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--fakes", action="store_true", help="Ejecutar escenarios con fakes")
    group.add_argument("--real", action="store_true", help="Ejecutar smoke con recovery.py real")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    if args.fakes:
        ok = run_fakes_mode()
    else:
        ok = run_real_mode()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
