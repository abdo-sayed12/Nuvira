-- Nuvira - initial database schema
--
-- Apply this file before 0002_row_level_security.sql.
-- It creates the four tables the application uses:
--   conversations  - one row per chat thread          (backend/api.py writes it)
--   messages       - one row per user/assistant turn   (backend/api.py writes it)
--   feedback       - thumbs up/down per assistant message (backend/api.py writes it)
--   user_profiles  - optional profile data, not used by the backend yet
--
-- The backend talks to these tables with the Supabase service role key, which
-- bypasses Row Level Security. RLS still matters: it is what stops a browser
-- holding a normal user JWT from reading another user's rows.

create extension if not exists pgcrypto;

-- ---------------------------------------------------------------------------
-- conversations
-- ---------------------------------------------------------------------------
create table if not exists public.conversations (
    id          uuid primary key default gen_random_uuid(),
    user_id     uuid not null references auth.users (id) on delete cascade,
    title       varchar(255),
    created_at  timestamptz not null default now(),
    updated_at  timestamptz not null default now()
);

create index if not exists idx_conversations_user_id    on public.conversations (user_id);
create index if not exists idx_conversations_created_at on public.conversations (created_at desc);

-- ---------------------------------------------------------------------------
-- messages
-- ---------------------------------------------------------------------------
create table if not exists public.messages (
    id              uuid primary key default gen_random_uuid(),
    conversation_id uuid not null references public.conversations (id) on delete cascade,
    user_id         uuid not null references auth.users (id) on delete cascade,
    role            varchar(20) not null check (role in ('user', 'assistant')),
    content         text not null,
    created_at      timestamptz not null default now()
);

create index if not exists idx_messages_conversation_id on public.messages (conversation_id);
create index if not exists idx_messages_user_id         on public.messages (user_id);
create index if not exists idx_messages_created_at      on public.messages (created_at desc);

-- ---------------------------------------------------------------------------
-- feedback
-- The unique constraint is required by the backend: /api/feedback upserts with
-- "Prefer: resolution=merge-duplicates", which needs a conflict target.
-- ---------------------------------------------------------------------------
create table if not exists public.feedback (
    id          uuid primary key default gen_random_uuid(),
    user_id     uuid not null references auth.users (id) on delete cascade,
    message_id  uuid not null references public.messages (id) on delete cascade,
    feedback    varchar(10) not null check (feedback in ('up', 'down')),
    created_at  timestamptz not null default now(),
    unique (user_id, message_id)
);

create index if not exists idx_feedback_user_id    on public.feedback (user_id);
create index if not exists idx_feedback_message_id on public.feedback (message_id);

-- ---------------------------------------------------------------------------
-- user_profiles (optional)
-- Nothing in the backend reads or writes this table yet; it is created so the
-- schema is complete and future profile work does not need a migration on the
-- live project.
-- ---------------------------------------------------------------------------
create table if not exists public.user_profiles (
    user_id      uuid primary key references auth.users (id) on delete cascade,
    display_name varchar(255),
    avatar_url   varchar(2048),
    language     varchar(10) default 'en',
    timezone     varchar(50) default 'UTC',
    created_at   timestamptz not null default now(),
    updated_at   timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- updated_at maintenance
-- ---------------------------------------------------------------------------
create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

drop trigger if exists trg_conversations_updated_at on public.conversations;
create trigger trg_conversations_updated_at
    before update on public.conversations
    for each row execute function public.set_updated_at();

drop trigger if exists trg_user_profiles_updated_at on public.user_profiles;
create trigger trg_user_profiles_updated_at
    before update on public.user_profiles
    for each row execute function public.set_updated_at();
