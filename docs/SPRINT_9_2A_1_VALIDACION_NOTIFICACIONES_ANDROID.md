# Sprint 9.2A.1: validación Android del recordatorio

**Estado: bloqueado.** No se generó ni instaló un APK nuevo; el recordatorio no está validado en Android.

## Compilación

La causa del intento anterior, interrumpido sin error documentado, no se pudo identificar. En esta sesión se realizaron dos intentos universales con Flet 1.1.2, `-vv --no-rich-output`, paquete `com.misvictorias.app` y salida `build/apk_9_2a_1`. El registro está en `docs/log_compilacion_9_2A_1.txt`.

El primer intento terminó al copiar plugins Flutter: Windows informó `PathAccessException`, error 32, archivo utilizado por otro proceso, en `build/site-packages/arm64-v8a/flutter`. El segundo superó ese punto para arm64, pero terminó con el mismo error en `build/site-packages/armeabi-v7a/flutter`. No se identificó el proceso que retiene el archivo. La salida avanzó entre pausas: estas no eran evidencia de bloqueo. No se borraron cachés ni se reinstalaron herramientas manualmente. Flet volvió a configurar Flutter para usar el JDK existente `C:\Users\david\java\17.0.13+11`.

Python de desarrollo 3.13.14; Python Android 3.13.18; Flutter detectado en `C:\Users\david\flutter\3.47.9`; Java disponible 17; wrapper Gradle configurado para 9.3.1; SDK Android y platform-tools detectados. Había aproximadamente 26,8 GB libres en C:. Las rutas son largas, pero el error observado es de archivo en uso, no prueba de un límite de longitud. Se observaron procesos Java y Dart, sin identificar con certeza al propietario del bloqueo. No se detuvo ningún proceso ajeno.

## Dependencias y pruebas

`pyproject.toml` declara `flet-notifications==1.1.2`, `flet==1.1.2` y `tzdata==2026.6`. Los metadatos del plugin requieren Flet y tzdata; `pip check` no encontró dependencias rotas. El empaquetador instaló el plugin y sus dependencias para arm64-v8a y armeabi-v7a y extrajo el paquete Flutter `flet_notifications`, que contiene Android. No se completó la integración nativa ni se verificó en un APK, por lo que su presencia en ejecución no está demostrada. Se mantuvieron las versiones declaradas; las versiones transitivas seleccionadas en esas arquitecturas coinciden con las registradas en el informe anterior. Las cinco pruebas simuladas del recordatorio pasaron; `prueba_logica.py` terminó correctamente.

Se excluyeron `.env` por defecto, documentación, pruebas y archivos de desarrollo especificados. No se cambiaron funciones, dependencias declaradas, autenticación ni Supabase.

## Firma y actualización

ADB se ejecutó con acceso al sistema y no encontró dispositivos. No se pudo consultar `com.misvictorias.app`, su código de versión ni certificado instalado. Los intentos usaron el código predeterminado únicamente como diagnóstico, sin asumir que permite actualizar. No existe APK nuevo verificable: fecha, tamaño, SHA-256, firma y versión del nuevo artefacto no están disponibles. El APK anterior documentado tenía certificado debug SHA-256 `BFE40413B2A0195CF1C49666AB76360EC118D38975E6633379DCB3F23ED4DA75`, pero esto no prueba la firma instalada.

Para continuar, conectar el teléfono con depuración USB autorizada y ejecutar `adb devices -l`, `adb shell pm path com.misvictorias.app` y `adb shell dumpsys package com.misvictorias.app`; extraer el APK base de la ruta indicada y verificarlo con `apksigner verify --print-certs`. Determinar un código superior al instalado, resolver el archivo ocupado identificando y cerrando normalmente el proceso correspondiente y repetir la compilación. Verificar metadatos, firma, hash, contenido y compatibilidad del nuevo APK antes de instalar. Solo tras confirmar firma compatible y versión adecuada, el comando de actualización es `adb install -r "RUTA_DEL_APK_VERIFICADO"`. No se ha ejecutado; no desinstalar ni borrar datos si falla.

## Protocolo pendiente en dispositivo

1. Abrir Mis Victorias y comprobar que conserva la sesión; entrar en Ajustes.
2. Activar Recordatorio diario, conceder el permiso y elegir una hora cercana.
3. Cerrar normalmente la aplicación y comprobar la llegada del aviso; no usar `force-stop` como equivalente.
4. Cambiar la hora y comprobar que no se duplican avisos; desactivar y comprobar la cancelación.
5. Reabrir y comprobar preferencias, frases, imágenes, hábitos y victorias.

La programación inexacta y las restricciones de batería pueden retrasar el aviso. No se ha cambiado a alarmas exactas. La funcionalidad solo se declarará validada cuando el usuario confirme el recorrido real.
