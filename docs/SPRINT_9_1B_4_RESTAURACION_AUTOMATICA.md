# Sprint 9.1B.4: restauración automática

Estado: implementación integrada y probada con simulaciones; validación funcional con cuenta real en Windows pendiente. Android no está validado.

## Archivos y flujo

- `main.py`: muestra «Preparando tu espacio…» al arrancar y ejecuta la comprobación antes de mostrar Login o Inicio. El arranque comparte la tarea de restauración, ofrece Reintentar tras un límite visual de 15 segundos y conserva la operación en curso para no duplicar la renovación. No se muestra información privada hasta obtener un usuario confirmado.
- `services/autenticacion.py`: `restaurar` usa el bloqueo y la generación del coordinador, lee los estados seguros y actualiza el mismo cliente de los repositorios. Varias solicitudes simultáneas comparten el resultado. Una operación invalidada por cierre o nuevo login no abre Inicio.
- `tests/test_restauracion_sesion.py` añade 15 pruebas simuladas, incluida una prueba del cliente SDK real con la respuesta de usuario simulada y sin conexión. Los dobles de interfaz de pruebas existentes se adaptaron al arranque asíncrono.

Para un token vigente se consulta `get_user(access_token)` al servidor. Solo si responde con un usuario se instala la sesión en el cliente compartido. Se utilizan los métodos internos del SDK instalado `_save_session` y `_notify_all_subscribers`: así se evita que `set_session` renueve implícitamente si el token vence mientras se consulta al usuario. Es una dependencia privada adicional que deberá revisarse al actualizar Supabase. El resultado del servidor, no los campos no verificados del JWT, determina la identidad. El vencimiento del JWT únicamente decide la ruta de ejecución.

Para un token expirado se verifica primero la marca `renovacion_pendiente`, se llama una sola vez a `set_session` bajo el bloqueo y se guarda la pareja que devuelve Supabase. Si la escritura posterior falla se conserva la sesión en memoria, se avisa y no se afirma que pueda recuperarse; queda la marca pendiente. Una respuesta de autenticación revocada requiere Login. Los estados `cerrada`, `renovacion_pendiente`, `ausente` y corrupto nunca se interpretan como sesiones recuperables.

Para una sesión vigente, un fallo temporal de red conserva la pareja y muestra Reintentar. Para una sesión expirada, un error de conexión antes de establecerse la conexión permite volver a guardar la pareja anterior y ofrecer Reintentar. Si la petición pudo llegar al servidor, el resultado de una rotación es incierto: se mantiene la marca pendiente y se solicita Login para evitar reutilizar ciegamente el refresh token. Una lectura segura fallida ofrece Reintentar. Las credenciales no se escriben en registros.

## Cierre y límites

Tras un cierre confirmado y eliminación verificada, la siguiente apertura muestra Login. Se mantienen la marca de cierre, el bloqueo y el aviso cuando falla la limpieza. **Si la marca y la eliminación fallan o el proceso termina antes de confirmar la marca, una credencial residual aún puede restaurarse en una apertura posterior**. La revocación remota fallida agrava ese caso; el aviso de cierre incompleto no equivale a una revocación. No hay forma de garantizar la invalidación duradera cuando fallan simultáneamente los mecanismos disponibles. Esta limitación debe considerarse al usar la restauración, especialmente en equipos compartidos. Una terminación abrupta también puede interrumpir una operación que estaba protegida frente a cancelación cooperativa.

El cambio de cuenta usa el cierre existente, que descarta borradores y la referencia al carrusel en memoria; el login nuevo sustituye la sesión. No se borraron datos personales ni se cambiaron las pantallas de productividad.

## Pruebas

- `python -m unittest discover -s tests -p 'test_restauracion_sesion.py' -v`: 15 pruebas aprobadas. Cubren arranque, usuario vigente, SDK compartido, expiración y rotación, escritura fallida, revocación, marcas, corrupción, red, timeout, almacenamiento, cierre simultáneo, operaciones duplicadas, cambio de cuenta y archivo personal.
- `python -m unittest discover -s tests -v`: 169 pruebas; 168 aprobadas y un error preexistente por ausencia de `docs/VF_02_1_SIMULACION_SOLO_LECTURA.sql`.
- `python prueba_logica.py`, `python -m pip check` y compilación de sintaxis: correctos con `.venv`.

Se ejecutó la aplicación en Windows para comprobar que el proceso arranca, sin realizar personalmente el recorrido de cuenta ni verificar visualmente sus resultados. Según lo informado por el usuario, en el sprint anterior se observaron `AUTH_ALMACEN tras_guardar_existe=True`, `AUTH_ALMACEN tras_eliminar_existe=False` y `AUTH_RENOVACION confirmada=True verificada=True`. Eso no sustituye la validación de restauración de este sprint.

## Validación funcional pendiente en Windows

1. Desde la raíz del proyecto ejecutar `.\.venv\Scripts\python.exe main.py`.
2. Iniciar sesión manualmente con la cuenta propia y comprobar Inicio.
3. Cerrar completamente la aplicación sin pulsar Cerrar sesión. Ejecutar otra vez el mismo comando y confirmar que abre Inicio sin introducir credenciales; comprobar Victorias y Hábitos.
4. Pulsar Cerrar sesión, cerrar el proceso, ejecutar de nuevo y confirmar que aparece Login.
5. Para probar sin Internet, iniciar sesión, cerrar el proceso sin cerrar sesión, desconectar temporalmente la red y volver a abrir. Confirmar que no se muestra información privada y aparece Reintentar; reconectar y pulsar Reintentar. Si la renovación ya había sido enviada y el resultado es incierto, se solicitará Login en lugar de reintentar el token.

No se usaron cuentas reales en pruebas automatizadas ni se realizaron escrituras de prueba en tablas. No se generó APK. El código puede prepararse para una prueba posterior en Android, pero no está validado en ese sistema ni debe declararse validado hasta probar el APK.
