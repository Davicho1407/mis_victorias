-- =====================================================================
-- Mis Victorias · Módulo Aprendizaje: permisos de las tablas
-- ---------------------------------------------------------------------
-- Las migraciones 20261215 y 20261216 crearon las tablas y sus políticas
-- RLS, pero no dieron permiso de tabla (GRANT) al rol "authenticated".
-- En los proyectos de Supabase que no exponen automáticamente las tablas
-- nuevas a la API, eso hace que cada consulta falle con
-- "permission denied" (código 42501), que la app muestra como
-- "No tienes autorización para realizar esta operación".
--
-- El GRANT solo abre la puerta de la tabla: las políticas RLS siguen
-- limitando cada consulta a las filas del propio usuario.
-- No se da ningún permiso al rol "anon" (usuarios sin sesión).
--
-- Se puede ejecutar más de una vez sin efectos secundarios.
-- =====================================================================
begin;

grant select, insert, update, delete on table
    public.aprendizaje_fases,
    public.aprendizaje_semanas,
    public.aprendizaje_temas,
    public.sesiones_estudio,
    public.notas,
    public.tarjetas_repaso,
    public.repasos
to authenticated;

commit;
