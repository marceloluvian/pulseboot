# Pruebas de integracion — iphone-recovery

Este directorio contiene pruebas y procedimientos que requieren un iPhone fisico
conectado por USB y NO entran a la verificacion automatica por defecto.

## Procedimiento de validacion (Fase 3)

El procedimiento MANUAL, paso a paso, con comandos exactos, resultados esperados,
codigos de salida, evidencia a registrar, criterio de promocion honesto y
checklist esta en:

- `docs/VALIDACION-HARDWARE.md`

Ese documento es la guia principal para el usuario. Este README solo resume por
que estas pruebas estan separadas y como no se mezclan con la suite automatica.

## Estos casos son MANUALES, no automaticos

- Los casos de validacion contra hardware NO se ejecutan con
  `python3 -m unittest discover`. Se ejecutan A MANO siguiendo
  `docs/VALIDACION-HARDWARE.md`, y solo contra un iPhone de pruebas dedicado.
- La suite automatica (Domain y Application con fakes, sin hardware) se corre por
  separado:
  `python3 -m unittest discover -s tests/domain tests/application -p "test_*.py"`.
- Para que ningun archivo de este directorio sea descubierto como test
  automatico, los scripts de apoyo NO usan el prefijo `test_` ni definen
  `unittest.TestCase`. Son OPT-IN: se invocan a proposito.

## Por que estan separadas

Las pruebas de `tests/domain/` y `tests/application/` validan toda la logica de
negocio y los casos de uso usando adaptadores falsos (fakes), sin tocar hardware.
Son las que corren con `unittest discover`.

Las pruebas de este directorio prueban comportamiento que solo el hardware puede
confirmar: handshake TLS real con lockdownd, respuesta de `EnterRecovery`,
apertura USB por IOKit, control transfers al iBoot, indices de vtable y bytes de
CFUUID.

## Que requiere hardware real (no testeable sin iPhone)

| Prueba | Condicion previa | Caso en VALIDACION-HARDWARE.md |
|---|---|---|
| Handshake TLS con lockdownd | iPhone emparejado, desbloqueado, confiado | VC-03 |
| EnterRecovery exitoso | Par record valido; iPhone en modo Normal | VC-03 |
| Nombre de producto (GetValue ProductType) | iPhone en Normal, confiado | VC-02 |
| Salir de recovery | iPhone en modo Recovery; IOKit disponible | VC-05 |
| Apertura USB (USBDeviceOpenSeize) | iPhone en recovery/DFU; sin otra app tomandolo | VC-05, VC-07 |
| Control transfers al iBoot | iPhone en recovery; vtable COM correcta | VC-05 |
| Deteccion real de DFU | iPhone en modo DFU fisicamente | VC-06 |
| Salir de DFU / Port DFU | iPhone en DFU; IOKit disponible | VC-07 |
| Re-enumeracion USB (olvidar) | iPhone en la lista de la TUI | VC-08 |
| Ajuste de indices de vtable | iPhone en recovery/DFU; hardware de pruebas | VC-05, VC-07 |

## SEGURIDAD

Estas pruebas NO se deben correr contra un dispositivo en uso. Usar un iPhone
dedicado a pruebas y con respaldo. Entrar y salir de recovery/DFU REINICIAN el
dispositivo y pierden estado; antes de ejecutar cualquier prueba que reinicie,
confirmar que el equipo no tiene datos importantes sin guardar. NUNCA probar
contra hardware ajeno. Ver las reglas completas en
`docs/VALIDACION-HARDWARE.md` seccion 1.

## Helper OPT-IN para capturar evidencia (no destructivo)

`capture_evidence.py` recolecta la evidencia NO destructiva de una sesion
(salida de `--status`, `--status --json`, `--help`, sus codigos de salida y el
entorno). NO ejecuta `--enter` ni `--exit`; solo lee. Es opt-in: se invoca a
mano y no lo descubre `unittest` (no tiene prefijo `test_` ni `TestCase`).

```
# Desde la raiz del proyecto:
python3 tests/integration/capture_evidence.py
```

Imprime a stdout un reporte que el usuario pega en la checklist de
`docs/VALIDACION-HARDWARE.md`. Las operaciones que reinician (VC-03, VC-05, VC-07)
se ejecutan a mano segun el procedimiento; el helper no las cubre a proposito.

## Estado de validacion

Ninguna prueba de integracion ha sido validada aun contra hardware real. Toda la
funcionalidad de salir de recovery/DFU se declara como best-effort experimental
hasta que la Fase 3 del roadmap la confirme con la evidencia y el criterio de
promocion de `docs/VALIDACION-HARDWARE.md` seccion 4 (y `PLAN-DESARROLLO.md`
seccion 13).
</content>
