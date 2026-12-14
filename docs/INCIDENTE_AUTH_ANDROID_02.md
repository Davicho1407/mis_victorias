# Incidente AUTH-ANDROID-02

Estado: discrepancia actual no confirmada; acceso Android pendiente de validación.

## Comparación y configuración

La referencia proporcionada es Windows, donde el usuario indica que el acceso funciona. `config.py` prioriza `SUPABASE_URL` y `SUPABASE_PUBLISHABLE_KEY`, después sus equivalentes `NEXT_PUBLIC_*`, y usa `config_publica.json` como alternativa si falta alguno. `.env` contiene las dos variables `NEXT_PUBLIC_*`. La comparación actual entre ellas, el JSON local y el JSON incluido en `assets/app.zip` del APK existente es:

- URL: COINCIDE.
- Proyecto, comparando el host: COINCIDE.
- Clave: COINCIDE.
- Tipo de clave: PUBLICABLE por formato `sb_publishable_`; URL HTTPS y JSON válido.

La pertenencia efectiva de la clave al proyecto y la selección del proyecto previsto no pueden demostrarse localmente por el prefijo. Verificar ambos en Supabase Dashboard, en la configuración de API del proyecto que usa Windows, sin compartir la clave. La comparación anterior del incidente 01 usó nombres de variables equivocados y no era válida; además `.env` y el APK actuales tienen fechas posteriores a esa revisión, por lo que no se puede reconstruir aquí la configuración de entonces.

No se modificaron `.env` ni `config_publica.json`: actualmente coinciden y no hay una discrepancia comprobada que corregir. No era necesaria una copia de respaldo. El APK actual no contiene `.env` en `app.zip`. En el runtime generado de Flet 1.1.2, Android prepara y extrae `app.zip` en un directorio de aplicación; los módulos y el JSON están juntos dentro de ese ZIP. Esto respalda la lectura junto a `config.py`, aunque no se ha verificado en ejecución en el dispositivo.

## Pruebas

`diagnostico_config_publica.py` fuerza un entorno sin variables, carga el JSON, construye el cliente real sin conectarse y compara con `.env` sin revelar valores. Resultado: coincidencia y cliente creado. Las pruebas `test_auth_android_02.py` pasaron: configuración presente, ausente e inválida; inicio simulado; credenciales inválidas, conexión, timeout, respuesta de servidor y cierre. Los errores de servidor siguen propagándose a la captura genérica, sin clasificación específica. Las pruebas existentes incluyen navegación y cierre simulados. Sintaxis e importaciones pasaron.

La suite completa ejecutó 113 pruebas y tuvo un error independiente: falta `docs/VF_02_1_SIMULACION_SOLO_LECTURA.sql`. No existe un repositorio Git accesible en este directorio ni sus padres, por lo que no se pudo recuperar desde historial. No se inventó el SQL ni se alteró la prueba.

El diagnóstico optativo previo sigue desactivado por defecto; no se dispone de un mecanismo para activarlo en el APK actual. No se ha obtenido la excepción Android. Las conclusiones de conectividad y ADB del informe anterior se limitan a aquel entorno y no prueban el estado del teléfono.

## APK y validación

No se generó APK nuevo porque la condición solicitada de corregir una discrepancia confirmada no se cumple. El APK actual, generado fuera de esta intervención, está en `build/apk/mis-victorias.apk`, mide 175866516 bytes, tiene fecha local 2026-11-30 12:31:24 y SHA-256 `6F46D137E3325C70B9CAFFF06811345B64CE49DDC51F4A5370771F7F67826031`. Su compatibilidad de firma con la instalación real permanece pendiente; no se instaló ni desinstaló nada.

Cuando exista una actualización cuya firma y procedencia se comprueben, instalarla sin desinstalar ni borrar datos; iniciar sesión con la cuenta habitual; comprobar Inicio, victorias y hábitos; cerrar y reabrir la aplicación y verificar las frases personalizadas. Si falla, obtener el tipo de excepción mediante un mecanismo de diagnóstico seguro de una compilación de prueba. No enviar contraseñas, correos completos, claves, tokens ni trazas completas. No declarar solucionado hasta verificar estos pasos en Android.
