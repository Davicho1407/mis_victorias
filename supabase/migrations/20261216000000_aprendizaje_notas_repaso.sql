-- =====================================================================
-- Mis Victorias · Módulo Aprendizaje (Fase 2b): notas y repaso espaciado
-- ---------------------------------------------------------------------
-- Crea 3 tablas nuevas. NO modifica ninguna tabla existente.
-- Requiere haber ejecutado antes 20261215000000_aprendizaje_base.sql.
-- Ejecutar UNA vez en el SQL Editor de Supabase (transaccional).
--
--   notas            → ligadas opcionalmente a un tema
--   tarjetas_repaso  → pregunta/respuesta con programación SM-2
--   repasos          → historial de cada respuesta (no se pierde nada)
--
-- Borrar un tema o una nota NO borra notas ni tarjetas: el enlace pasa a null.
-- Borrar una tarjeta sí borra su historial de repasos.
-- =====================================================================
begin;

-- ---------------------------------------------------------------------
-- Notas
-- ---------------------------------------------------------------------
create table public.notas (
    id          uuid        not null default gen_random_uuid(),
    user_id     uuid        not null default auth.uid(),
    tema_id     uuid,
    titulo      text        not null,
    contenido   text        not null default ''::text,
    created_at  timestamptz not null default now(),
    updated_at  timestamptz not null default now(),
    constraint notas_pkey primary key (id),
    constraint notas_user_id_id_key unique (user_id, id),
    constraint notas_titulo_check check (char_length(btrim(titulo)) between 1 and 160),
    constraint notas_contenido_check check (char_length(contenido) <= 20000),
    constraint notas_user_id_fkey
        foreign key (user_id) references auth.users(id) on delete cascade,
    constraint notas_tema_fkey
        foreign key (user_id, tema_id) references public.aprendizaje_temas(user_id, id)
        on delete set null (tema_id)
);
create index notas_usuario_actualizacion_idx on public.notas (user_id, updated_at desc);

-- ---------------------------------------------------------------------
-- Tarjetas de repaso (algoritmo SM-2)
--   facilidad: factor de facilidad (mínimo 1.3, inicial 2.5)
--   repeticiones: aciertos seguidos; intervalo_dias: días hasta la próxima
--   proxima_revision: fecha local (America/Guayaquil) calculada por la app
-- ---------------------------------------------------------------------
create table public.tarjetas_repaso (
    id                uuid         not null default gen_random_uuid(),
    user_id           uuid         not null default auth.uid(),
    tema_id           uuid,
    nota_id           uuid,
    frente            text         not null,
    reverso           text         not null,
    facilidad         numeric(4,2) not null default 2.5,
    repeticiones      integer      not null default 0,
    intervalo_dias    integer      not null default 0,
    proxima_revision  date         not null,
    created_at        timestamptz  not null default now(),
    constraint tarjetas_repaso_pkey primary key (id),
    constraint tarjetas_repaso_user_id_id_key unique (user_id, id),
    constraint tarjetas_repaso_frente_check check (char_length(btrim(frente)) between 1 and 500),
    constraint tarjetas_repaso_reverso_check check (char_length(btrim(reverso)) between 1 and 2000),
    constraint tarjetas_repaso_facilidad_check check (facilidad between 1.3 and 5),
    constraint tarjetas_repaso_repeticiones_check check (repeticiones >= 0),
    constraint tarjetas_repaso_intervalo_check check (intervalo_dias between 0 and 36500),
    constraint tarjetas_repaso_proxima_check check (isfinite(proxima_revision)),
    constraint tarjetas_repaso_user_id_fkey
        foreign key (user_id) references auth.users(id) on delete cascade,
    constraint tarjetas_repaso_tema_fkey
        foreign key (user_id, tema_id) references public.aprendizaje_temas(user_id, id)
        on delete set null (tema_id),
    constraint tarjetas_repaso_nota_fkey
        foreign key (user_id, nota_id) references public.notas(user_id, id)
        on delete set null (nota_id)
);
create index tarjetas_repaso_usuario_proxima_idx on public.tarjetas_repaso (user_id, proxima_revision);

-- ---------------------------------------------------------------------
-- Historial de repasos (calificación SM-2: 1 otra vez · 3 difícil · 4 bien · 5 fácil)
-- ---------------------------------------------------------------------
create table public.repasos (
    id            uuid        not null default gen_random_uuid(),
    user_id       uuid        not null default auth.uid(),
    tarjeta_id    uuid        not null,
    calificacion  smallint    not null,
    created_at    timestamptz not null default now(),
    constraint repasos_pkey primary key (id),
    constraint repasos_calificacion_check check (calificacion between 0 and 5),
    constraint repasos_user_id_fkey
        foreign key (user_id) references auth.users(id) on delete cascade,
    constraint repasos_tarjeta_fkey
        foreign key (user_id, tarjeta_id) references public.tarjetas_repaso(user_id, id) on delete cascade
);
create index repasos_usuario_fecha_idx on public.repasos (user_id, created_at);

-- ---------------------------------------------------------------------
-- RLS: cada usuario solo ve y modifica sus filas
-- ---------------------------------------------------------------------
alter table public.notas           enable row level security;
alter table public.tarjetas_repaso enable row level security;
alter table public.repasos         enable row level security;

create policy notas_select on public.notas
    for select to authenticated using (user_id = (select auth.uid()));
create policy notas_insert on public.notas
    for insert to authenticated with check (user_id = (select auth.uid()));
create policy notas_update on public.notas
    for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy notas_delete on public.notas
    for delete to authenticated using (user_id = (select auth.uid()));

create policy tarjetas_repaso_select on public.tarjetas_repaso
    for select to authenticated using (user_id = (select auth.uid()));
create policy tarjetas_repaso_insert on public.tarjetas_repaso
    for insert to authenticated with check (user_id = (select auth.uid()));
create policy tarjetas_repaso_update on public.tarjetas_repaso
    for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy tarjetas_repaso_delete on public.tarjetas_repaso
    for delete to authenticated using (user_id = (select auth.uid()));

create policy repasos_select on public.repasos
    for select to authenticated using (user_id = (select auth.uid()));
create policy repasos_insert on public.repasos
    for insert to authenticated with check (user_id = (select auth.uid()));
create policy repasos_update on public.repasos
    for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy repasos_delete on public.repasos
    for delete to authenticated using (user_id = (select auth.uid()));

commit;
