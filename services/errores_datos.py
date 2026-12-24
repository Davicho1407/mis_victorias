"""Mensajes seguros para errores de operaciones de datos."""
from httpx import HTTPStatusError, RequestError
from postgrest.exceptions import APIError


class ErrorValidacionDatos(ValueError):
    """Validación de negocio definida por la aplicación."""


class LimitePrioridades(ErrorValidacionDatos):
    """Se alcanzó el límite de prioridades."""


class RegistroNoEncontrado(ValueError):
    """La operación no encontró un registro accesible."""


class RegistroNoEncontradoOperacion(RuntimeError):
    """Una actualización no encontró un registro accesible."""


def es_error_conexion(error: Exception) -> bool:
    """Fallo de red o del servicio (no de los datos): conviene reintentar."""
    if isinstance(error, (RequestError, ConnectionError, TimeoutError)):
        return True
    if isinstance(error, HTTPStatusError):
        return error.response.status_code in (502, 503, 504)
    if isinstance(error, APIError):
        codigo = str(error.code or "")
        return codigo.startswith("08") or codigo in ("PGRST000", "PGRST001", "PGRST002")
    return False


def mensaje_error_datos(error: Exception, contexto: str) -> str:
    """Clasifica sin mostrar mensajes ni detalles de la excepción."""
    if isinstance(error, LimitePrioridades):
        return "Ya tienes 3 prioridades principales. Quita una antes de agregar otra."
    if isinstance(error, (RegistroNoEncontrado, RegistroNoEncontradoOperacion)):
        return "No se encontró el registro solicitado."
    if isinstance(error, ErrorValidacionDatos):
        return "Los datos ingresados no son válidos."
    if es_error_conexion(error):
        return "No se pudo conectar con el servicio. Comprueba tu conexión."
    if isinstance(error, HTTPStatusError):
        if error.response.status_code in (401, 403):
            return "No tienes autorización para realizar esta operación."
    if isinstance(error, APIError):
        codigo = str(error.code or "")
        if codigo == "P0001" and "limite_prioridades" in str(error.message or ""):
            # Límite impuesto por la base (migración 20261218).
            return "Ya tienes 3 prioridades principales. Quita una antes de agregar otra."
        if codigo in ("42501", "PGRST301", "PGRST302", "401", "403"):
            return "No tienes autorización para realizar esta operación."
        if codigo.startswith(("22", "23")):
            return "Los datos ingresados no son válidos."
    return contexto
