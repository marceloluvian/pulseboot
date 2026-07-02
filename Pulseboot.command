#!/bin/bash
# Lanzador de doble clic para Pulseboot (TUI en Terminal).
#
# Al hacerle doble clic en Finder, macOS abre Terminal y ejecuta la app
# con el Python del sistema. No instala ni depende de nada externo.
#
# Cambia al directorio de este archivo para que se encuentre el paquete
# pulseboot/ junto a recovery.py.
cd "$(dirname "$0")" || exit 1
exec /usr/bin/python3 recovery.py
