#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Recolector OPT-IN de evidencia NO destructiva para la validacion de hardware.

Este script apoya el procedimiento manual de `docs/VALIDACION-HARDWARE.md`.
Recolecta unicamente informacion SEGURA y de solo lectura:
    - entorno (macOS, python del sistema, backend TLS, SDK si esta disponible),
    - salida y codigo de salida de `recovery.py --help`,
    - salida y codigo de salida de `recovery.py --status --no-tui`,
    - salida y codigo de salida de `recovery.py --status --json --no-tui`.

Lo que este script NUNCA hace (por diseno):
    - NO ejecuta `--enter` ni `--exit` (operaciones que reinician el equipo).
    - NO abre el dispositivo USB ni manda control transfers.
    - Los casos que reinician (VC-03, VC-05, VC-07) se ejecutan A MANO segun el
      procedimiento; este helper solo cubre la parte no destructiva.

Es OPT-IN: se invoca a proposito y NO lo descubre `unittest` (no tiene el prefijo
`test_` ni define `unittest.TestCase`). Uso, desde la raiz del proyecto:

    python3 tests/integration/capture_evidence.py

Imprime un reporte a stdout que el usuario pega en la checklist de
`docs/VALIDACION-HARDWARE.md`.
"""
from __future__ import annotations

import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Tuple

# La raiz del proyecto es dos niveles arriba de este archivo
# (tests/integration/capture_evidence.py -> raiz).
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_ENTRYPOINT = _PROJECT_ROOT / "recovery.py"

# Comandos NO destructivos que se van a capturar. Cada tupla es una lista de
# argumentos que se agregan tras el interprete y el entrypoint.
_SAFE_COMMANDS: List[List[str]] = [
    ["--help"],
    ["--status", "--no-tui"],
    ["--status", "--json", "--no-tui"],
]


def _tls_backend() -> str:
    """Devuelve la version del backend TLS del interprete actual.

    Sirve para diagnosticar el riesgo de LibreSSL vs OpenSSL del handshake
    (VC-03, punto INCIERTO 4). Es solo lectura; no abre ninguna conexion.
    """
    try:
        import ssl

        return ssl.OPENSSL_VERSION
    except Exception as exc:  # pragma: no cover - entorno sin ssl es raro
        return f"(no disponible: {exc})"


def _sdk_name() -> str:
    """Devuelve el nombre canonico del SDK de macOS si se puede leer.

    Contrasta con la version verificada en ARQUITECTURA seccion 11 (macosx26.5).
    Usa xcrun, que es parte de las Command Line Tools; si no esta, informa.
    """
    try:
        out = subprocess.run(
            ["xcrun", "--show-sdk-version"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        version = out.stdout.strip()
        return version or "(desconocido)"
    except Exception as exc:
        return f"(no disponible: {exc})"


def _run_safe(args: List[str]) -> Tuple[int, str, str]:
    """Ejecuta el entrypoint con argumentos NO destructivos y captura la salida.

    Devuelve (codigo_de_salida, stdout, stderr). Usa el mismo interprete que
    ejecuta este script. Nunca pasa `--enter` ni `--exit`.
    """
    cmd = [sys.executable, str(_ENTRYPOINT)] + args
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60,
            cwd=str(_PROJECT_ROOT),
        )
        return proc.returncode, proc.stdout, proc.stderr
    except Exception as exc:
        return -1, "", f"(error al ejecutar {' '.join(args)}: {exc})"


def _guard_destructive() -> None:
    """Impide que el script se use para operaciones que reinician el equipo.

    Este helper es solo para evidencia no destructiva. Si alguien lo invoca con
    banderas de riesgo, aborta con un mensaje que remite al procedimiento manual.
    """
    forbidden = {"--enter", "--exit"}
    if forbidden.intersection(sys.argv[1:]):
        print(
            "Este helper es solo para evidencia NO destructiva. No ejecuta "
            "--enter ni --exit.\n"
            "Realiza esas operaciones a mano siguiendo docs/VALIDACION-HARDWARE.md "
            "(casos VC-03, VC-05, VC-07).",
            file=sys.stderr,
        )
        raise SystemExit(1)


def main() -> int:
    """Imprime el reporte de evidencia no destructiva y devuelve 0."""
    _guard_destructive()

    print("=" * 70)
    print("Evidencia de validacion (NO destructiva) — iphone-recovery")
    print("=" * 70)
    print(f"Fecha y hora: {datetime.now().isoformat(timespec='seconds')}")
    print(f"macOS: {platform.mac_ver()[0]}  ({platform.platform()})")
    print(f"Interprete: {sys.executable}")
    print(f"Python: {sys.version.split()[0]}")
    print(f"Backend TLS: {_tls_backend()}")
    print(f"SDK macOS (xcrun): {_sdk_name()}")
    print(f"Entrypoint: {_ENTRYPOINT}")
    print()

    if not _ENTRYPOINT.exists():
        print(
            f"No se encontro el entrypoint en {_ENTRYPOINT}. "
            "Ejecuta este helper desde el repositorio del proyecto.",
            file=sys.stderr,
        )
        return 1

    for args in _SAFE_COMMANDS:
        title = "recovery.py " + " ".join(args)
        print("-" * 70)
        print(f"Comando: {title}")
        code, out, err = _run_safe(args)
        print(f"Codigo de salida: {code}")
        if out:
            print("stdout:")
            print(out.rstrip("\n"))
        if err:
            print("stderr:")
            print(err.rstrip("\n"))
        print()

    print("=" * 70)
    print(
        "Pega este reporte en la checklist de docs/VALIDACION-HARDWARE.md.\n"
        "Los casos que reinician (VC-03, VC-05, VC-07) se ejecutan a mano."
    )
    print("=" * 70)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
