-- =====================================================================
-- Protección de datos (2026-12-18)
--
-- 1. La base impone como máximo 3 prioridades por usuario y día en
--    public.victorias (antes solo lo controlaba la app). Un bloqueo por
--    usuario y fecha evita que dos guardados simultáneos (p. ej. desde dos
--    dispositivos) superen el límite.
-- 2. tareas y eventos se borran junto con su usuario (on delete cascade),
--    como el resto de tablas.
--
-- No modifica datos. Si ya hubiera un día con más de 3 prioridades, esas
-- filas se conservan; el límite se aplica a los cambios nuevos.
-- Se puede ejecutar más de una vez.
-- =====================================================================

-- 1. Límite de 3 prioridades ------------------------------------------------
create or replace function public.victorias_limite_prioridades()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
declare
    otras integer;
begin
    if not new.es_prioridad then
        return new;
    end if;
    -- Si la fila ya era prioridad del mismo día, no cambia el recuento.
    if tg_op = 'UPDATE' and old.es_prioridad and old.fecha = new.fecha and old.user_id = new.user_id then
        return new;
    end if;
    perform pg_advisory_xact_lock(hashtextextended(new.user_id::text || ':' || new.fecha::text, 0));
    select count(*) into otras
      from public.victorias v
     where v.user_id = new.user_id
       and v.fecha = new.fecha
       and v.es_prioridad
       and v.id <> new.id;
    if otras >= 3 then
        raise exception 'limite_prioridades'
            using errcode = 'P0001',
                  hint = 'Ya hay 3 prioridades para ese día.';
    end if;
    return new;
end;
$$;

drop trigger if exists victorias_limite_prioridades on public.victorias;
create trigger victorias_limite_prioridades
    before insert or update of es_prioridad, fecha, user_id on public.victorias
    for each row execute function public.victorias_limite_prioridades();

-- 2. Borrado en cascada en tareas y eventos --------------------------------
alter table public.tareas drop constraint if exists tareas_user_id_fkey;
alter table public.tareas
    add constraint tareas_user_id_fkey
    foreign key (user_id) references auth.users(id) on delete cascade;

alter table public.eventos drop constraint if exists eventos_user_id_fkey;
alter table public.eventos
    add constraint eventos_user_id_fkey
    foreign key (user_id) references auth.users(id) on delete cascade;
