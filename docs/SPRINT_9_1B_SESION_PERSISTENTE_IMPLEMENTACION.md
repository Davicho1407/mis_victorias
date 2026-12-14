# Sprint 9.1B: sesión persistente

Estado: **pendiente de implementación y validación**. La aplicación continúa mostrando Login al iniciar; no se ha integrado una sesión persistente en producción.

El adaptador preexistente `services/almacen_sesion.py` utiliza los métodos asíncronos `get`, `set` y `remove` de SecureStorage para una sola clave. Las cuatro pruebas simuladas existentes de este adaptador pasan. No se ha comprobado aquí su funcionamiento con el servicio nativo de Windows.

La inspección del SDK instalado confirma que `set_session` valida el usuario de un token vigente o renueva uno expirado. `get_session` también puede renovar, y `sign_out` llama a `get_session`: desactivar el temporizador no basta para coordinar todas las renovaciones. El coordinador, la integración en Login, arranque y cierre, las pruebas de concurrencia y los demás casos solicitados siguen pendientes. No se ha cambiado el código de autenticación ni se ha validado la recuperación tras un fallo de almacenamiento durante una rotación.

## Regresiones ejecutadas

- `python -m unittest discover -s tests -v` con el intérprete de `.venv`: 119 pruebas, 118 aprobadas y un error por ausencia de `docs/VF_02_1_SIMULACION_SOLO_LECTURA.sql`.
- `python prueba_logica.py`: completada correctamente.
- `python -m pip check`: sin dependencias incompatibles.
- `python -m compileall -q main.py config.py services`: completada correctamente.

No se ha realizado la prueba funcional de inicio, cierre y reapertura en Windows. Tampoco se ha generado ni probado un APK; Android no está validado. No se han usado credenciales reales ni escrito en Supabase.
