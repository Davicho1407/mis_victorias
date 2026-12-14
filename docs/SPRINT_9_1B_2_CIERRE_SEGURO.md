# Sprint 9.1B.2: cierre de sesión y limpieza segura

Estado: implementado e integrado; pruebas simuladas aprobadas. La validación con SecureStorage nativo en Windows sigue pendiente. La persistencia completa aún no está terminada.

## Cambios y funcionamiento

- `main.py`: el controlador asíncrono `cerrar_sesion` bloquea el acceso a la interfaz privada, descarta borradores en memoria y espera el cierre. Si falla la limpieza, presenta **Reintentar limpieza** y no permite iniciar sesión. Si falla el cierre local del SDK, pide cerrar la aplicación.
- `services/autenticacion.py`: `cerrar_y_limpiar` invalida la generación de las operaciones anteriores y serializa el login, su escritura y la eliminación con un bloqueo asíncrono. Un login que termina después de solicitar el cierre no abre Inicio ni deja una escritura posterior a la limpieza. Una segunda solicitud de cierre concurrente no ejecuta otro cierre. `reintentar_limpieza` conserva el bloqueo de nuevos inicios hasta verificar la eliminación.
- `services/almacen_sesion.py`: `eliminar` elimina solo `mis_victorias.sesion.v1` y comprueba con `contains_key` que la clave ya no existe. No usa `clear`. Incluye diagnóstico opcional que muestra únicamente la existencia de la clave.
- `tests/test_cierre_seguro.py`, `tests/test_almacen_sesion.py`, `tests/test_errores_datos.py` y `tests/test_sprint_ui_03.py`: pruebas nuevas y adaptación de los dobles al cierre asíncrono.

La política remota sigue siendo `sign_out()` global, ejecutada en un hilo. En el SDK instalado, ese método llama a `get_session` y solo elimina la sesión del SDK después de una revocación global correcta. Si falla, se informa de que no se confirmó la revocación y se intenta limpiar la sesión en memoria y notificar `SIGNED_OUT` mediante los métodos internos `_remove_session` y `_notify_all_subscribers` de la versión instalada. Esa dependencia de API interna debe revisarse al actualizar Supabase. Si esa limpieza también falla, la interfaz permanece bloqueada y pide cerrar el proceso. No se confunde un fallo remoto con una revocación confirmada.

Si falla `remove` o la comprobación de ausencia, no se afirma que el almacenamiento esté limpio. Se mantiene el bloqueo en el proceso y se permite reintentar. No existe una marca duradera contra restauración: **la restauración debe seguir deshabilitada** hasta resolver ese caso, incluida la eventual terminación del proceso mientras queda una credencial residual. Tampoco se coordina en este sprint la renovación automática del SDK. Los tokens pueden quedar obsoletos tras una rotación.

## Pruebas

- `python -m unittest discover -s tests -p 'test_cierre_seguro.py' -v`: 9 pruebas aprobadas, con almacenamiento y Supabase simulados. Cubren cierre normal, fallo remoto y local, verificación de ausencia, escritura y autenticación tardías, doble cierre, nuevo login, archivo personal, diagnóstico sin secretos e interfaz de reintento.
- `python -m unittest discover -s tests -v`: 134 pruebas; 133 aprobadas y un error preexistente por ausencia de `docs/VF_02_1_SIMULACION_SOLO_LECTURA.sql`.
- Compilación de sintaxis y `python -m pip check`: correctos. Se utilizó `.venv`.

## Validación manual de Windows pendiente

En PowerShell, desde la raíz del proyecto, ejecutar:

```powershell
$env:MIS_VICTORIAS_DIAGNOSTICO_ALMACEN = '1'
.\.venv\Scripts\python.exe main.py
```

1. Iniciar sesión manualmente con la cuenta propia; no compartir ni registrar la contraseña.
2. En la consola comprobar `AUTH_ALMACEN tras_guardar_existe=True`. Solo indica existencia, no muestra tokens. Si aparece `False` o un aviso de almacenamiento, la prueba de escritura no está confirmada.
3. Pulsar **Cerrar sesión**. Comprobar `AUTH_ALMACEN tras_eliminar_existe=False` y que aparece Login. Si se muestra el botón de reintento, la eliminación no está confirmada.
4. Cerrar la aplicación y retirar la variable de la consola: `Remove-Item Env:MIS_VICTORIAS_DIAGNOSTICO_ALMACEN`.

Estas comprobaciones consultan `contains_key` en el servicio nativo de la propia aplicación y no muestran el valor guardado. No se ha realizado este recorrido con una cuenta real. No se ha generado ni validado un APK.
