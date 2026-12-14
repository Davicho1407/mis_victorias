-- =====================================================================
-- Mis Victorias · Módulo Aprendizaje (Fase 1): ruta de estudio y sesiones
-- ---------------------------------------------------------------------
-- Crea 4 tablas nuevas. NO modifica ninguna tabla existente.
-- Ejecutar UNA vez en el SQL Editor de Supabase (es transaccional:
-- si algo falla, no se aplica nada).
--
-- Jerarquía:  fase  →  semana  →  tema  ←  sesión de estudio
--
-- Patrones copiados del esquema base:
--   * user_id con default auth.uid() y FK a auth.users con cascada.
--   * UNIQUE (user_id, id) + FK compuesta (user_id, padre_id): impide,
--     también en la base, colgar un hijo de un padre de otro usuario.
--   * RLS con 4 políticas "solo mis filas" por tabla.
-- =====================================================================
begin;

-- ---------------------------------------------------------------------
-- Fases de la ruta (p. ej. "Fase 1 · Fundamentos de Python")
-- ---------------------------------------------------------------------
create table public.aprendizaje_fases (
    id            uuid        not null default gen_random_uuid(),
    user_id       uuid        not null default auth.uid(),
    nombre        text        not null,
    descripcion   text        not null default ''::text,
    orden         integer     not null default 0,
    fecha_inicio  date,
    activa        boolean     not null default true,
    created_at    timestamptz not null default now(),
    constraint aprendizaje_fases_pkey primary key (id),
    constraint aprendizaje_fases_user_id_id_key unique (user_id, id),
    constraint aprendizaje_fases_nombre_check
        check (char_length(btrim(nombre)) between 1 and 160),
    constraint aprendizaje_fases_descripcion_check check (char_length(descripcion) <= 2000),
    constraint aprendizaje_fases_orden_check check (orden >= 0),
    constraint aprendizaje_fases_user_id_fkey
        foreign key (user_id) references auth.users(id) on delete cascade
);
create index aprendizaje_fases_usuario_orden_idx on public.aprendizaje_fases (user_id, orden);

-- ---------------------------------------------------------------------
-- Semanas dentro de una fase (numeradas 1, 2, 3… sin repetir por fase)
-- ---------------------------------------------------------------------
create table public.aprendizaje_semanas (
    id            uuid        not null default gen_random_uuid(),
    user_id       uuid        not null default auth.uid(),
    fase_id       uuid        not null,
    numero        smallint    not null,
    objetivo      text        not null default ''::text,
    fecha_inicio  date,
    created_at    timestamptz not null default now(),
    constraint aprendizaje_semanas_pkey primary key (id),
    constraint aprendizaje_semanas_user_id_id_key unique (user_id, id),
    constraint aprendizaje_semanas_numero_key unique (user_id, fase_id, numero),
    constraint aprendizaje_semanas_numero_check check (numero between 1 and 520),
    constraint aprendizaje_semanas_objetivo_check check (char_length(objetivo) <= 500),
    constraint aprendizaje_semanas_user_id_fkey
        foreign key (user_id) references auth.users(id) on delete cascade,
    constraint aprendizaje_semanas_fase_fkey
        foreign key (user_id, fase_id) references public.aprendizaje_fases(user_id, id) on delete cascade
);

-- ---------------------------------------------------------------------
-- Temas de una semana
-- ---------------------------------------------------------------------
create table public.aprendizaje_temas (
    id          uuid        not null default gen_random_uuid(),
    user_id     uuid        not null default auth.uid(),
    semana_id   uuid        not null,
    titulo      text        not null,
    estado      text        not null default 'pendiente'::text,
    orden       integer     not null default 0,
    created_at  timestamptz not null default now(),
    constraint aprendizaje_temas_pkey primary key (id),
    constraint aprendizaje_temas_user_id_id_key unique (user_id, id),
    constraint aprendizaje_temas_titulo_check
        check (char_length(btrim(titulo)) between 1 and 160),
    constraint aprendizaje_temas_estado_check
        check (estado in ('pendiente', 'en_curso', 'dominado')),
    constraint aprendizaje_temas_orden_check check (orden >= 0),
    constraint aprendizaje_temas_user_id_fkey
        foreign key (user_id) references auth.users(id) on delete cascade,
    constraint aprendizaje_temas_semana_fkey
        foreign key (user_id, semana_id) references public.aprendizaje_semanas(user_id, id) on delete cascade
);
create index aprendizaje_temas_usuario_semana_idx on public.aprendizaje_temas (user_id, semana_id);

-- ---------------------------------------------------------------------
-- Sesiones de estudio (temporizador)
--   * Una sesión "abierta" tiene fin = null; solo puede haber UNA abierta
--     por usuario (índice único parcial). Así el temporizador sobrevive a
--     cerrar la app: se recalcula como ahora − inicio.
--   * Borrar un tema NO borra las horas estudiadas: tema_id pasa a null.
--   * El enlace con la victoria automática se añadirá en la Fase 3.
-- ---------------------------------------------------------------------
create table public.sesiones_estudio (
    id            uuid        not null default gen_random_uuid(),
    user_id       uuid        not null default auth.uid(),
    tema_id       uuid,
    inicio        timestamptz not null,
    fin           timestamptz,
    duracion_seg  integer,
    nota          text        not null default ''::text,
    created_at    timestamptz not null default now(),
    constraint sesiones_estudio_pkey primary key (id),
    constraint sesiones_estudio_inicio_check check (isfinite(inicio)),
    constraint sesiones_estudio_estado_check check (
        (fin is null and duracion_seg is null)
        or (fin is not null and isfinite(fin) and fin > inicio
            and duracion_seg between 1 and 86400)),
    constraint sesiones_estudio_nota_check check (char_length(nota) <= 2000),
    constraint sesiones_estudio_user_id_fkey
        foreign key (user_id) references auth.users(id) on delete cascade,
    constraint sesiones_estudio_tema_fkey
        foreign key (user_id, tema_id) references public.aprendizaje_temas(user_id, id)
        on delete set null (tema_id)
);
create unique index sesiones_estudio_una_abierta_idx
    on public.sesiones_estudio (user_id) where (fin is null);
create index sesiones_estudio_usuario_inicio_idx on public.sesiones_estudio (user_id, inicio);

-- ---------------------------------------------------------------------
-- RLS: cada usuario solo ve y modifica sus filas
-- ---------------------------------------------------------------------
alter table public.aprendizaje_fases   enable row level security;
alter table public.aprendizaje_semanas enable row level security;
alter table public.aprendizaje_temas   enable row level security;
alter table public.sesiones_estudio    enable row level security;

create policy aprendizaje_fases_select on public.aprendizaje_fases
    for select to authenticated using (user_id = (select auth.uid()));
create policy aprendizaje_fases_insert on public.aprendizaje_fases
    for insert to authenticated with check (user_id = (select auth.uid()));
create policy aprendizaje_fases_update on public.aprendizaje_fases
    for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy aprendizaje_fases_delete on public.aprendizaje_fases
    for delete to authenticated using (user_id = (select auth.uid()));

create policy aprendizaje_semanas_select on public.aprendizaje_semanas
    for select to authenticated using (user_id = (select auth.uid()));
create policy aprendizaje_semanas_insert on public.aprendizaje_semanas
    for insert to authenticated with check (user_id = (select auth.uid()));
create policy aprendizaje_semanas_update on public.aprendizaje_semanas
    for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy aprendizaje_semanas_delete on public.aprendizaje_semanas
    for delete to authenticated using (user_id = (select auth.uid()));

create policy aprendizaje_temas_select on public.aprendizaje_temas
    for select to authenticated using (user_id = (select auth.uid()));
create policy aprendizaje_temas_insert on public.aprendizaje_temas
    for insert to authenticated with check (user_id = (select auth.uid()));
create policy aprendizaje_temas_update on public.aprendizaje_temas
    for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy aprendizaje_temas_delete on public.aprendizaje_temas
    for delete to authenticated using (user_id = (select auth.uid()));

create policy sesiones_estudio_select on public.sesiones_estudio
    for select to authenticated using (user_id = (select auth.uid()));
create policy sesiones_estudio_insert on public.sesiones_estudio
    for insert to authenticated with check (user_id = (select auth.uid()));
create policy sesiones_estudio_update on public.sesiones_estudio
    for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy sesiones_estudio_delete on public.sesiones_estudio
    for delete to authenticated using (user_id = (select auth.uid()));

commit;
