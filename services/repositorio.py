"""Repositorio de acceso a datos para Mis Victorias (paso 6.2.4)."""
from supabase import Client
from datetime import datetime, timezone
from services.errores_datos import (
    ErrorValidacionDatos, LimitePrioridades, RegistroNoEncontrado,
    RegistroNoEncontradoOperacion,
)


class Repositorio:
    def __init__(self, cliente: Client):
        self.db = cliente

    def consultar_victorias(self, usuario_id: str, desde: str, hasta: str) -> list[dict]:
        respuesta = (
            self.db.table("victorias")
            .select("id,fecha,titulo,categoria,es_prioridad,completada,created_at")
            .eq("user_id", usuario_id)
            .gte("fecha", desde)
            .lte("fecha", hasta)
            .order("created_at")
            .execute()
        )
        return respuesta.data or []

    def consultar_habitos(
        self,
        usuario_id: str,
        solo_activos: bool = False
    ) -> list[dict]:
        """Consulta los hábitos pertenecientes al usuario."""

        consulta = (
            self.db.table("habitos")
            .select(
                "id,nombre,categoria,"
                "dias_semana,activo,created_at"
            )
            .eq("user_id", usuario_id)
            .order("created_at")
        )

        if solo_activos:
            consulta = consulta.eq("activo", True)

        respuesta = consulta.execute()

        return respuesta.data or []

    
    def consultar_marcas(
        self,
        usuario_id: str,
        desde: str,
        hasta: str
    ) -> set[tuple[str, str]]:
        """Obtiene las marcas de hábitos completados."""

        respuesta = (
            self.db.table("habito_registros")
            .select("habito_id,fecha,completado")
            .eq("user_id", usuario_id)
            .gte("fecha", desde)
            .lte("fecha", hasta)
            .execute()
        )

        return {
            (registro["habito_id"], registro["fecha"])
            for registro in (respuesta.data or [])
            if registro["completado"]
        }
    
    def consultar_cierre(
        self,
        usuario_id: str,
        fecha: str
    ) -> dict:
        """Obtiene la reflexión diaria del usuario."""

        respuesta = (
            self.db.table("cierres_diarios")
            .select("logros,siguiente_paso")
            .eq("user_id", usuario_id)
            .eq("fecha", fecha)
            .limit(1)
            .execute()
        )

        registros = respuesta.data or []

        return registros[0] if registros else {}

    
    def crear_victoria(
        self,
        usuario_id: str,
        fecha: str,
        titulo: str,
        categoria: str,
        es_prioridad: bool = False,
        completada: bool = False
    ) -> dict:
        """Guarda una nueva victoria en Supabase.

        completada=True se usa para victorias que nacen ya logradas
        (p. ej. una sesión de estudio terminada).
        """

        titulo = titulo.strip()

        if not titulo:
            raise ErrorValidacionDatos(
                "El título de la victoria no puede estar vacío."
            )

        if len(titulo) > 160:
            raise ErrorValidacionDatos(
                "El título no puede superar los 160 caracteres."
            )

        datos = {
            "user_id": usuario_id,
            "fecha": fecha,
            "titulo": titulo,
            "categoria": categoria or "Personal",
            "es_prioridad": es_prioridad,
            "completada": bool(completada)
        }

        respuesta = (
            self.db.table("victorias")
            .insert(datos)
            .execute()
        )

        if not respuesta.data:
            raise RuntimeError(
                "Supabase no devolvió la victoria creada."
            )

        return respuesta.data[0]
    

    def actualizar_titulo_victoria(self, usuario_id: str, victoria_id: str, titulo: str) -> None:
        """Actualiza únicamente el título y exige una respuesta verificable."""
        titulo = (titulo or "").strip()
        if not titulo or len(titulo) > 160:
            raise ErrorValidacionDatos("El título debe tener entre 1 y 160 caracteres.")
        respuesta = (
            self.db.table("victorias")
            .update({"titulo": titulo})
            .eq("id", victoria_id)
            .eq("user_id", usuario_id)
            .execute()
        )
        filas = respuesta.data
        if not isinstance(filas, list) or not filas:
            raise RegistroNoEncontradoOperacion("No se encontró una victoria accesible.")
        if (len(filas) != 1 or not isinstance(filas[0], dict)
                or str(filas[0].get("id")) != str(victoria_id)
                or filas[0].get("titulo") != titulo):
            raise RuntimeError("No se pudo verificar la actualización de la victoria.")

    def eliminar_victoria(self, usuario_id: str, victoria_id: str) -> None:
        """Borra una victoria del usuario y exige confirmación de la base."""
        respuesta = (
            self.db.table("victorias")
            .delete()
            .eq("id", victoria_id)
            .eq("user_id", usuario_id)
            .execute()
        )
        filas = respuesta.data
        if not isinstance(filas, list) or len(filas) != 1 or str(filas[0].get("id")) != str(victoria_id):
            raise RegistroNoEncontradoOperacion("No se encontró una victoria accesible.")

    def actualizar_estado_victoria(
        self,
        usuario_id: str,
        victoria_id: str,
        completada: bool
    ) -> None:
        """Actualiza y verifica el estado de una victoria."""

        respuesta = (
            self.db.table("victorias")
            .update({"completada": completada})
            .eq("id", victoria_id)
            .eq("user_id", usuario_id)
            .select("id,completada")
            .execute()
        )

        if not respuesta.data:
            raise RegistroNoEncontradoOperacion(
                "No se encontró una victoria para actualizar."
            )


    def actualizar_prioridad_victoria(
        self,
        usuario_id: str,
        victoria_id: str,
        fecha: str,
        es_prioridad: bool
    ) -> None:
        """Actualiza la prioridad de una victoria."""

        # 1. Consultar las victorias del día
        tareas = self.consultar_victorias(
            usuario_id,
            fecha,
            fecha
        )

        # 2. Buscar la victoria que queremos modificar
        victoria = next(
            (
                tarea for tarea in tareas
                if tarea["id"] == victoria_id
            ),
            None
        )

        if victoria is None:
            raise RegistroNoEncontrado(
                "No se encontró la victoria seleccionada."
            )

        # 3. Evitar una actualización innecesaria
        if bool(victoria["es_prioridad"]) == es_prioridad:
            return

        # 4. Validar el límite de tres prioridades
        prioridades_actuales = sum(
            1 for tarea in tareas
            if tarea["es_prioridad"]
        )

        if es_prioridad and prioridades_actuales >= 3:
            raise LimitePrioridades(
                "Ya tienes 3 prioridades principales. "
                "Quita una antes de agregar otra."
            )

        # 5. Actualizar la prioridad en Supabase
        respuesta = (
            self.db.table("victorias")
            .update({
                "es_prioridad": es_prioridad
            })
            .eq("id", victoria_id)
            .eq("user_id", usuario_id)
            .eq("fecha", fecha)
            .select("id,es_prioridad")
            .execute()
        )

        # 6. Comprobar que Supabase actualizó el registro
        if not respuesta.data:
            raise RuntimeError(
                "No se pudo actualizar la prioridad."
            )

    
    def crear_habito(
        self,
        usuario_id: str,
        nombre: str,
        categoria: str,
        dias_semana: list[int]
    ) -> dict:
        """Crea un hábito recurrente en Supabase."""

        nombre = nombre.strip()

        if not nombre:
            raise ErrorValidacionDatos(
                "El nombre del hábito no puede estar vacío."
            )

        if len(nombre) > 160:
            raise ErrorValidacionDatos(
                "El nombre no puede superar los 160 caracteres."
            )

        dias = sorted(set(dias_semana))

        if not dias or any(
            type(dia) is not int or dia not in range(1, 8)
            for dia in dias
        ):
            raise ErrorValidacionDatos(
                "Selecciona días válidos del 1 al 7."
            )

        datos = {
            "user_id": usuario_id,
            "nombre": nombre,
            "categoria": categoria or "Personal",
            "dias_semana": dias,
            "activo": True
        }

        respuesta = (
            self.db.table("habitos")
            .insert(datos)
            .select("id,nombre,categoria,dias_semana,activo")
            .execute()
        )

        if not respuesta.data:
            raise RuntimeError(
                "Supabase no confirmó la creación del hábito."
            )

        return respuesta.data[0]


    def actualizar_activo_habito(
        self,
        usuario_id: str,
        habito_id: str,
        activo: bool
    ) -> dict:
        """Pausa o reactiva un hábito recurrente."""

        respuesta = (
            self.db.table("habitos")
            .update({
                "activo": activo
            })
            .eq("id", habito_id)
            .eq("user_id", usuario_id)
            .select("id,nombre,activo")
            .execute()
        )

        if not respuesta.data:
            raise RegistroNoEncontradoOperacion(
                "No se encontró el hábito para actualizar."
            )

        return respuesta.data[0]


    def guardar_marca_habito(
        self,
        usuario_id: str,
        habito_id: str,
        fecha: str,
        completado: bool
    ) -> None:
        """Marca o desmarca un hábito en una fecha."""

        if completado:
            # Crear o actualizar la marca diaria.
            respuesta = (
                self.db.table("habito_registros")
                .upsert(
                    {
                        "user_id": usuario_id,
                        "habito_id": habito_id,
                        "fecha": fecha,
                        "completado": True,
                    },
                    on_conflict="user_id,habito_id,fecha"
                )
                .select("habito_id,fecha,completado")
                .execute()
            )

            if not respuesta.data:
                raise RuntimeError(
                    "Supabase no confirmó la marca del hábito."
                )

        else:
            # Eliminar solamente la marca de ese día.
            (
                self.db.table("habito_registros")
                .delete()
                .eq("user_id", usuario_id)
                .eq("habito_id", habito_id)
                .eq("fecha", fecha)
                .execute()
            )

            verificacion = (
                self.db.table("habito_registros")
                .select("habito_id")
                .eq("user_id", usuario_id)
                .eq("habito_id", habito_id)
                .eq("fecha", fecha)
                .limit(1)
                .execute()
            )
            if not isinstance(verificacion.data, list) or verificacion.data:
                raise RuntimeError(
                    "No se pudo verificar la eliminación de la marca."
                )


    def guardar_cierre(
        self,
        usuario_id: str,
        fecha: str,
        logros: str,
        siguiente_paso: str
    ) -> dict:
        """Crea o actualiza el cierre diario."""

        # 1. Limpiar los textos
        logros = (logros or "").strip()
        siguiente_paso = (siguiente_paso or "").strip()

        # 2. Validar longitud
        if len(logros) > 2000:
            raise ErrorValidacionDatos(
                "Los logros no pueden superar 2000 caracteres."
            )

        if len(siguiente_paso) > 2000:
            raise ErrorValidacionDatos(
                "El siguiente paso no puede superar 2000 caracteres."
            )

        # 3. Preparar los datos
        datos = {
            "user_id": usuario_id,
            "fecha": fecha,
            "logros": logros,
            "siguiente_paso": siguiente_paso,
            "updated_at": datetime.now(
                timezone.utc
            ).isoformat()
        }

        # 4. Crear o actualizar el cierre
        respuesta = (
            self.db.table("cierres_diarios")
            .upsert(
                datos,
                on_conflict="user_id,fecha"
            )
            .select(
                "user_id,fecha,logros,"
                "siguiente_paso,updated_at"
            )
            .execute()
        )

        # 5. Confirmar la operación
        if not respuesta.data:
            raise RuntimeError(
                "Supabase no confirmó el cierre diario."
            )

        return respuesta.data[0]

    def editar_habito(
        self,
        usuario_id: str,
        habito_id: str,
        nombre: str,
        categoria: str,
        dias_semana: list[int]
    ) -> dict:
        """Cambia nombre, categoría y días de un hábito. Su historial se conserva."""
        nombre = (nombre or "").strip()
        if not nombre or len(nombre) > 160:
            raise ErrorValidacionDatos("El nombre debe tener entre 1 y 160 caracteres.")
        dias = sorted(set(dias_semana))
        if not dias or any(type(dia) is not int or dia not in range(1, 8) for dia in dias):
            raise ErrorValidacionDatos("Selecciona días válidos del 1 al 7.")
        datos = {"nombre": nombre, "categoria": categoria or "Personal", "dias_semana": dias}
        respuesta = (
            self.db.table("habitos")
            .update(datos)
            .eq("id", habito_id)
            .eq("user_id", usuario_id)
            .select("id,nombre,categoria,dias_semana,activo")
            .execute()
        )
        filas = respuesta.data
        if not isinstance(filas, list) or len(filas) != 1:
            raise RegistroNoEncontradoOperacion("No se encontró el hábito para actualizar.")
        if filas[0].get("nombre") != nombre:
            raise RuntimeError("No se pudo verificar la actualización del hábito.")
        return filas[0]

    def eliminar_habito(self, usuario_id: str, habito_id: str) -> None:
        """Borra el hábito y su historial de marcas (cascada en la base)."""
        respuesta = (
            self.db.table("habitos")
            .delete()
            .eq("id", habito_id)
            .eq("user_id", usuario_id)
            .execute()
        )
        filas = respuesta.data
        if not isinstance(filas, list) or len(filas) != 1 or str(filas[0].get("id")) != str(habito_id):
            raise RegistroNoEncontradoOperacion("No se encontró el hábito para eliminar.")
