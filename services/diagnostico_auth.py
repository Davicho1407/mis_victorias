"""Registro optativo sin mensajes de excepciones ni datos de usuario."""
import os
import platform


def registrar(etapa, error, categoria):
    if os.getenv("MIS_VICTORIAS_DIAGNOSTICO") != "1":
        return
    original = error.__cause__ or error
    estado = getattr(original, "status", None)
    if estado is None:
        estado = getattr(getattr(original, "response", None), "status_code", None)
    if estado is None:
        estado = getattr(error, "status", None)
    estado = estado if isinstance(estado, int) and 100 <= estado <= 599 else "-"
    codigos_permitidos = {"invalid_credentials", "invalid_jwt", "bad_jwt",
                          "email_not_confirmed", "user_banned", "validation_failed",
                          "unexpected_failure", "over_request_rate_limit"}
    codigo = getattr(error, "code", None)
    codigo = codigo if isinstance(codigo, str) and codigo in codigos_permitidos else "otro_o_ausente"
    print(f"AUTH_DIAG version=0.1.0 plataforma={platform.system()} "
          f"etapa={etapa} excepcion={type(error).__name__} "
          f"causa={type(original).__name__} "
          f"categoria={categoria} http={estado} codigo={codigo}", flush=True)
