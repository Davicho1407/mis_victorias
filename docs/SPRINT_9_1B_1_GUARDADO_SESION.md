# Sprint 9.1B.1: guardado de sesión después del login

Estado: implementación integrada y probada con simulaciones; validación nativa en Windows pendiente. La sesión persistente completa todavía no está implementada.

## Cambios

- `main.py`: `main` crea y conserva `SecureStorage` a través de `AlmacenSesion`. Flet 1.1.2 registra automáticamente el servicio en la página activa. El controlador asíncrono `render_login.entrar` deshabilita el botón, espera la autenticación y el guardado y abre Inicio.
- `services/autenticacion.py`: `ServicioAutenticacion.iniciar_y_guardar` ejecuta la llamada síncrona de Supabase en un hilo, obtiene `response.session`, comprueba sus dos tokens y espera una única llamada a `AlmacenSesion.guardar`. El cliente autenticado es el mismo que usan los repositorios. El método anterior sigue disponible.
- `tests/test_guardado_login.py`: pruebas de login, sesión incompleta, escritura fallida, registros y flujo de interfaz. `tests/test_errores_datos.py`, `tests/test_componentes_victorias.py` y `tests/test_sprint_ui_03.py` adaptan los dobles y eventos al controlador asíncrono.

El adaptador existente serializa únicamente los dos tokens como un valor de SecureStorage; no se crea un archivo JSON ni se guardan correo o contraseña. La escritura se considera confirmada cuando `set` termina sin excepción. Si falla, se conserva la sesión del cliente en memoria, se abre Inicio y se muestra un aviso sin detalles sensibles. No se declara activado el acceso automático.

## Pruebas

- `python -m unittest discover -s tests -p 'test_guardado_login.py' -v`: 6 pruebas aprobadas con objetos simulados.
- `python -m unittest discover -s tests -v`: 125 pruebas, 124 aprobadas y un error preexistente por ausencia de `docs/VF_02_1_SIMULACION_SOLO_LECTURA.sql`.
- `python prueba_logica.py`, `python -m pip check` y compilación de los archivos modificados: correctos. Se usó el intérprete de `.venv`.

No se usaron cuentas reales ni se hicieron escrituras de prueba en Supabase. No se ha comprobado la escritura nativa con un login real de Windows ni Android y no se generó APK.

## Límites

El arranque sigue mostrando Login. No se ha implementado lectura ni restauración, actualización tras renovación, ni eliminación de la credencial guardada al cerrar sesión. Por tanto, el valor guardado puede quedar obsoleto tras una rotación y permanecer después del cierre: antes de implementar restauración es imprescindible coordinar renovación y cierre, y no restaurar credenciales residuales sin resolver esos casos. Una escritura fallida tampoco garantiza que un valor anterior haya desaparecido.
