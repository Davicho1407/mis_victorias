# Incidente AUTH-ANDROID-01

> Corrección posterior: la comparación de `.env` de este informe utilizó nombres de variables incorrectos, por lo que su conclusión de discrepancia no es fiable. Los archivos `.env` y APK también cambiaron después de esta revisión. Véase `INCIDENTE_AUTH_ANDROID_02.md` para la comparación actual.

Estado: investigación pendiente; reparación y acceso en Android no confirmados.

## Hallazgos

- El mensaje genérico aparece en `main.py`, en `entrar`, al capturar una categoría desconocida de `ErrorAutenticacion` o cualquier otra excepción lanzada por `auth.iniciar_sesion`. La operación inmediatamente anterior es `sign_in_with_password`, seguida de la comprobación de `respuesta.user`. La captura general oculta el tipo real. La navegación posterior mediante `render_app` queda fuera de esa captura; los fallos al cargar la vista tienen otro mensaje.
- No se dispone de la excepción ni de la etapa exacta del dispositivo. `crear_cliente` ocurre antes de mostrar el formulario, por lo que un fallo de configuración durante su creación no explica por sí solo este mensaje tras pulsar el botón.
- El APK contiene `config.pyc`, `main.pyc`, `services/autenticacion.pyc` y `config_publica.json` juntos en `assets/app.zip`, y Supabase, supabase_auth, httpx, certifi y dotenv en `assets/sitepackages.zip`. El JSON del APK coincide con el archivo local, es válido, contiene URL HTTPS y clave con prefijo publicable. La configuración se busca junto a `config.py`; no se ha verificado su ruta en ejecución Android.
- Windows carga `.env` y usa variables `NEXT_PUBLIC_*`; la configuración pública empaquetada contiene una URL y una clave diferentes. Es una hipótesis relevante de proyecto equivocado, no una causa confirmada: no se ha demostrado que Windows funcione con esa configuración ni que ambos proyectos deban coincidir. No se sustituyeron valores sin esa evidencia.
- El manifiesto generado declara INTERNET. La resolución DNS de la URL pública funcionó en este entorno; HTTPS falló localmente con `httpx.ConnectError` y WinError 10013, una restricción de acceso al socket. No se obtuvo respuesta HTTP ni se verificaron TLS, timeout o conectividad del teléfono. ADB no pudo iniciarse por restricciones de acceso a su directorio de configuración.
- La versión release generada usa firma debug y paquete `com.misvictorias.app`; no se ha comprobado su compatibilidad con la aplicación instalada.

## Cambio y pruebas

Se añadió diagnóstico optativo en `services/diagnostico_auth.py` y en la captura de inicio de sesión. Solo se activa con `MIS_VICTORIAS_DIAGNOSTICO=1` en el entorno del proceso Python; muestra etapa, tipo, categoría, plataforma, versión y estado HTTP numérico cuando existe, sin mensajes ni credenciales. No se ha establecido un mecanismo para activar esa variable en el APK distribuido. No se alteró el flujo de autenticación ni la configuración pública.

La suite existente ejecutó 109 pruebas: una falló porque falta `docs/VF_02_1_SIMULACION_SOLO_LECTURA.sql`; las demás pasaron. La prueba nueva del registro pasó por separado. `prueba_logica.py`, `pip check`, compilación de sintaxis e importaciones pasaron en `.venv` con Flet 1.1.2 y Supabase 2.34.1. La cobertura adicional solicitada para todas las categorías de autenticación queda pendiente.

## APK y siguientes pasos

No se generó un APK nuevo: no se ha identificado la excepción y la suite completa no pasa. El APK inspeccionado es `build/apk/mis-victorias.apk`, SHA-256 `57F464DA008180F7FC03BB09219431C9C4DD11A7730686304C3B930831277666`; es anterior al cambio de diagnóstico.

Para continuar, obtener un registro seguro del fallo en Android, confirmar cuál configuración corresponde al proyecto de la cuenta y recuperar el archivo SQL ausente o aclarar su procedencia. Después corregir la causa comprobada, repetir las pruebas y comprobar firma antes de generar un APK. El usuario debe instalarlo sin desinstalar ni borrar datos, iniciar sesión con su cuenta y verificar que puede acceder a Inicio y sus datos. No compartir correos, contraseñas, tokens, claves ni trazas completas.
