# Configurar el registro y la recuperación de contraseña en Supabase

La app confirma las cuentas nuevas y recupera contraseñas con un **código de 6 dígitos**
que llega por correo y que se escribe dentro de la app. Así no hace falta ninguna página web
de destino. Para que el correo incluya ese código hay que ajustar Supabase una sola vez.

> Los nombres de los menús pueden variar un poco según la versión del panel de Supabase.

## 1. Permitir registros y exigir confirmación

**Authentication → Sign In / Providers → Email**

- **Allow new users to sign up**: activado.
- **Confirm email**: activado.
- **Email OTP Length**: 6. La app acepta códigos de 6 a 8 dígitos.

## 2. Poner el código en los correos

**Authentication → Emails → Templates**

El código se inserta con la variable `{{ .Token }}`. Edita estas dos plantillas.

**Confirm signup**

- Asunto: `Tu código para Mis Victorias`
- Cuerpo:

```html
<h2>¡Bienvenido a Mis Victorias!</h2>
<p>Escribe este código en la app para confirmar tu cuenta:</p>
<p style="font-size:28px;font-weight:bold;letter-spacing:6px">{{ .Token }}</p>
<p>Si no creaste una cuenta, ignora este correo.</p>
```

**Reset Password**

- Asunto: `Código para cambiar tu contraseña`
- Cuerpo:

```html
<h2>Cambia tu contraseña</h2>
<p>Escribe este código en la app y elige tu contraseña nueva:</p>
<p style="font-size:28px;font-weight:bold;letter-spacing:6px">{{ .Token }}</p>
<p>Si no lo pediste, ignora este correo: tu contraseña no cambia.</p>
```

## 3. Límite de correos

El servicio de correo que trae Supabase de serie solo envía **unos pocos correos por hora**
y está pensado para pruebas. Si se alcanza el límite, la app muestra: «Se enviaron demasiados
correos. Espera unos minutos e inténtalo de nuevo».

Antes de compartir la app con más personas, configura un proveedor de correo propio en
**Authentication → Emails → SMTP Settings** (por ejemplo Resend, Brevo o el SMTP de tu dominio).

## 4. Privacidad entre usuarios

Cada tabla tiene políticas RLS `user_id = auth.uid()`, así que cada persona solo ve y modifica
sus propios datos. No hace falta ningún cambio en la base para admitir más usuarios.
