-- =====================================================================
-- Mis Victorias · Esquema base (línea de partida)
-- ---------------------------------------------------------------------
-- Reconstruido el 2026-12-14 a partir del catálogo de la base de datos
-- de producción (information_schema, pg_constraint, pg_policies,
-- pg_indexes). Refleja el estado REAL en esa fecha.
--
-- NO EJECUTAR CONTRA PRODUCCIÓN: allí todo esto ya existe.
-- Sirve como documentación versionada y para recrear un entorno nuevo
-- (proyecto de pruebas o restauración).
--
-- En producción no hay triggers ni funciones propias en "public", ni
-- tareas programadas con pg_cron (no existe cron.job).
-- Las migraciones posteriores se añaden como archivos nuevos con fecha
-- mayor; este archivo no se modifica.
-- =====================================================================


-- ---------------------------------------------------------------------
-- victorias: resultados concretos de un día (máx. 3 prioridades, regla
-- aplicada solo por la app; la base no la impone).
-- ---------------------------------------------------------------------
create table public.victorias (
    id            uuid        not null default gen_random_uuid(),
    user_id       uuid        not null default auth.uid(),
    fecha         date        not null,
    titulo        text        not null,
    categoria     text        not null default 'Personal'::text,
    es_prioridad  boolean     not null default false,
    completada    boolean     not null default false,
    notas         text,                        -- existe en la base; la app no la usa
    created_at    timestamptz not null default now(),
    constraint victorias_pkey primary key (id),
    constraint victorias_titulo_check
        check (char_length(btrim(titulo)) >= 1 and char_length(btrim(titulo)) <= 160),
    constraint victorias_user_id_fkey
        foreign key (user_id) references auth.users(id) on delete cascade
);
create index victorias_usuario_fecha_idx on public.victorias using btree (user_id, fecha);


-- ---------------------------------------------------------------------
-- habitos: hábitos recurrentes; dias_semana usa ISO (1 = lunes … 7 = domingo).
-- ---------------------------------------------------------------------
create table public.habitos (
    id           uuid        not null default gen_random_uuid(),
    user_id      uuid        not null default auth.uid(),
    nombre       text        not null,
    categoria    text        not null default 'Personal'::text,
    -- Tipo deducido del valor por defecto (el catálogo informa solo "ARRAY").
    dias_semana  smallint[]  not null default array[1,2,3,4,5,6,7]::smallint[],
    activo       boolean     not null default true,
    created_at   timestamptz not null default now(),
    constraint habitos_pkey primary key (id),
    constraint habitos_user_id_id_key unique (user_id, id),
    constraint habitos_nombre_check
        check (char_length(btrim(nombre)) >= 1 and char_length(btrim(nombre)) <= 160),
    constraint habitos_dias_semana_check
        check (cardinality(dias_semana) >= 1 and cardinality(dias_semana) <= 7
               and dias_semana <@ array[1,2,3,4,5,6,7]::smallint[]),
    constraint habitos_user_id_fkey
        foreign key (user_id) references auth.users(id) on delete cascade
);
create index habitos_usuario_activo_idx on public.habitos using btree (user_id, activo);


-- ---------------------------------------------------------------------
-- habito_registros: una fila por hábito cumplido y día. Desmarcar borra
-- la fila. Borrar un hábito borra en cascada todo su historial.
-- ---------------------------------------------------------------------
create table public.habito_registros (
    user_id     uuid        not null default auth.uid(),
    habito_id   uuid        not null,
    fecha       date        not null,
    completado  boolean     not null default true,
    created_at  timestamptz not null default now(),
    constraint habito_registros_pkey primary key (user_id, habito_id, fecha),
    constraint habito_registros_user_id_fkey
        foreign key (user_id) references auth.users(id) on delete cascade,
    constraint habito_registros_user_id_habito_id_fkey
        foreign key (user_id, habito_id) references public.habitos(user_id, id) on delete cascade
);
create index habito_registros_usuario_fecha_idx on public.habito_registros using btree (user_id, fecha);


-- ---------------------------------------------------------------------
-- cierres_diarios: reflexión diaria, una por usuario y día.
-- ---------------------------------------------------------------------
create table public.cierres_diarios (
    user_id         uuid        not null default auth.uid(),
    fecha           date        not null,
    logros          text        not null default ''::text,
    siguiente_paso  text        not null default ''::text,
    updated_at      timestamptz not null default now(),
    constraint cierres_diarios_pkey primary key (user_id, fecha),
    constraint cierres_diarios_logros_check check (char_length(logros) <= 2000),
    constraint cierres_diarios_siguiente_paso_check check (char_length(siguiente_paso) <= 2000),
    constraint cierres_diarios_user_id_fkey
        foreign key (user_id) references auth.users(id) on delete cascade
);


-- ---------------------------------------------------------------------
-- tareas (Agenda)
-- Nota: su FK a auth.users NO tiene "on delete cascade" (a diferencia de
-- las tablas anteriores).
-- ---------------------------------------------------------------------
create table public.tareas (
    id              uuid        not null default gen_random_uuid(),
    user_id         uuid        not null default auth.uid(),
    titulo          text        not null,
    descripcion     text,
    fecha_objetivo  date,
    prioridad       text        not null default 'normal'::text,
    completada      boolean     not null default false,
    completada_en   timestamptz,
    created_at      timestamptz not null default now(),
    constraint tareas_pkey primary key (id),
    constraint tareas_id_no_nulo check (id <> '00000000-0000-0000-0000-000000000000'::uuid),
    constraint tareas_titulo_check
        check (char_length(btrim(titulo)) >= 1 and char_length(btrim(titulo)) <= 160),
    constraint tareas_prioridad_check
        check (prioridad = any (array['baja'::text, 'normal'::text, 'alta'::text])),
    constraint tareas_fecha_objetivo_check
        check (fecha_objetivo is null or isfinite(fecha_objetivo)),
    constraint tareas_estado_consistente
        check ((completada = false and completada_en is null)
            or (completada = true and completada_en is not null and isfinite(completada_en))),
    constraint tareas_creacion_finita check (isfinite(created_at)),
    constraint tareas_user_id_fkey foreign key (user_id) references auth.users(id)
);
create index tareas_usuario_fecha_idx on public.tareas using btree (user_id, fecha_objetivo);
create index tareas_pendientes_fecha_idx on public.tareas using btree (user_id, fecha_objetivo)
    where (completada = false);


-- ---------------------------------------------------------------------
-- eventos (Agenda): instantes en UTC; la app los muestra en America/Guayaquil.
-- Nota: FK sin "on delete cascade", igual que tareas.
-- ---------------------------------------------------------------------
create table public.eventos (
    id          uuid        not null default gen_random_uuid(),
    user_id     uuid        not null default auth.uid(),
    titulo      text        not null,
    inicio      timestamptz not null,
    fin         timestamptz,
    ubicacion   text,
    notas       text,
    created_at  timestamptz not null default now(),
    constraint eventos_pkey primary key (id),
    constraint eventos_id_no_nulo check (id <> '00000000-0000-0000-0000-000000000000'::uuid),
    constraint eventos_titulo_check
        check (char_length(btrim(titulo)) >= 1 and char_length(btrim(titulo)) <= 160),
    constraint eventos_inicio_check check (isfinite(inicio)),
    constraint eventos_check check (fin is null or (isfinite(fin) and fin > inicio)),
    constraint eventos_creacion_finita check (isfinite(created_at)),
    constraint eventos_user_id_fkey foreign key (user_id) references auth.users(id)
);
create index eventos_usuario_inicio_idx on public.eventos using btree (user_id, inicio);


-- =====================================================================
-- Seguridad a nivel de fila (RLS): cada usuario autenticado solo ve y
-- modifica sus propias filas. Patrón idéntico en las seis tablas.
-- "(select auth.uid())" se evalúa una vez por consulta (recomendado por Supabase).
-- =====================================================================
alter table public.victorias        enable row level security;
alter table public.habitos          enable row level security;
alter table public.habito_registros enable row level security;
alter table public.cierres_diarios  enable row level security;
alter table public.tareas           enable row level security;
alter table public.eventos          enable row level security;

-- victorias
create policy "Leer propias victorias" on public.victorias
    for select to authenticated using (user_id = (select auth.uid()));
create policy "Crear propias victorias" on public.victorias
    for insert to authenticated with check (user_id = (select auth.uid()));
create policy "Actualizar propias victorias" on public.victorias
    for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy "Eliminar propias victorias" on public.victorias
    for delete to authenticated using (user_id = (select auth.uid()));

-- habitos
create policy "Habitos: leer propios" on public.habitos
    for select to authenticated using (user_id = (select auth.uid()));
create policy "Habitos: crear propios" on public.habitos
    for insert to authenticated with check (user_id = (select auth.uid()));
create policy "Habitos: editar propios" on public.habitos
    for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy "Habitos: borrar propios" on public.habitos
    for delete to authenticated using (user_id = (select auth.uid()));

-- habito_registros
create policy "Registros: leer propios" on public.habito_registros
    for select to authenticated using (user_id = (select auth.uid()));
create policy "Registros: crear propios" on public.habito_registros
    for insert to authenticated with check (user_id = (select auth.uid()));
create policy "Registros: editar propios" on public.habito_registros
    for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy "Registros: borrar propios" on public.habito_registros
    for delete to authenticated using (user_id = (select auth.uid()));

-- cierres_diarios
create policy "Cierres: leer propios" on public.cierres_diarios
    for select to authenticated using (user_id = (select auth.uid()));
create policy "Cierres: crear propios" on public.cierres_diarios
    for insert to authenticated with check (user_id = (select auth.uid()));
create policy "Cierres: editar propios" on public.cierres_diarios
    for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy "Cierres: borrar propios" on public.cierres_diarios
    for delete to authenticated using (user_id = (select auth.uid()));

-- tareas
create policy tareas_select on public.tareas
    for select to authenticated using (user_id = (select auth.uid()));
create policy tareas_insert on public.tareas
    for insert to authenticated with check (user_id = (select auth.uid()));
create policy tareas_update on public.tareas
    for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy tareas_delete on public.tareas
    for delete to authenticated using (user_id = (select auth.uid()));

-- eventos
create policy eventos_select on public.eventos
    for select to authenticated using (user_id = (select auth.uid()));
create policy eventos_insert on public.eventos
    for insert to authenticated with check (user_id = (select auth.uid()));
create policy eventos_update on public.eventos
    for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy eventos_delete on public.eventos
    for delete to authenticated using (user_id = (select auth.uid()));
