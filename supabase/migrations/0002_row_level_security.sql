-- Nuvira - Row Level Security
--
-- Run after 0001_initial_schema.sql.
-- Every policy below is written so that a request carrying a normal user JWT
-- (role "authenticated") can only reach rows owned by that user. The backend
-- uses the service role key, which bypasses RLS by design.
--
-- Policies are dropped before being created so this file can be re-run.

alter table public.conversations  enable row level security;
alter table public.messages       enable row level security;
alter table public.feedback       enable row level security;
alter table public.user_profiles  enable row level security;

-- Nothing is readable by the anonymous role.
revoke all on public.conversations from anon;
revoke all on public.messages      from anon;
revoke all on public.feedback      from anon;
revoke all on public.user_profiles from anon;

grant select, insert, update, delete on public.conversations to authenticated;
grant select, insert, update, delete on public.messages      to authenticated;
grant select, insert, update, delete on public.feedback      to authenticated;
grant select, update                 on public.user_profiles to authenticated;

-- ---------------------------------------------------------------------------
-- conversations: owner only
-- ---------------------------------------------------------------------------
drop policy if exists conversations_select_own on public.conversations;
create policy conversations_select_own on public.conversations
    for select using (auth.uid() = user_id);

drop policy if exists conversations_insert_own on public.conversations;
create policy conversations_insert_own on public.conversations
    for insert with check (auth.uid() = user_id);

drop policy if exists conversations_update_own on public.conversations;
create policy conversations_update_own on public.conversations
    for update using (auth.uid() = user_id) with check (auth.uid() = user_id);

drop policy if exists conversations_delete_own on public.conversations;
create policy conversations_delete_own on public.conversations
    for delete using (auth.uid() = user_id);

-- ---------------------------------------------------------------------------
-- messages: rows in a conversation the user owns, written as the user
-- ---------------------------------------------------------------------------
drop policy if exists messages_select_own on public.messages;
create policy messages_select_own on public.messages
    for select using (
        user_id = auth.uid()
        and exists (
            select 1 from public.conversations c
            where c.id = messages.conversation_id and c.user_id = auth.uid()
        )
    );

drop policy if exists messages_insert_own on public.messages;
create policy messages_insert_own on public.messages
    for insert with check (
        user_id = auth.uid()
        and exists (
            select 1 from public.conversations c
            where c.id = messages.conversation_id and c.user_id = auth.uid()
        )
    );

drop policy if exists messages_update_own on public.messages;
create policy messages_update_own on public.messages
    for update using (user_id = auth.uid()) with check (user_id = auth.uid());

drop policy if exists messages_delete_own on public.messages;
create policy messages_delete_own on public.messages
    for delete using (user_id = auth.uid());

-- ---------------------------------------------------------------------------
-- feedback: only on messages the user can see
-- ---------------------------------------------------------------------------
drop policy if exists feedback_select_own on public.feedback;
create policy feedback_select_own on public.feedback
    for select using (
        user_id = auth.uid()
        and exists (
            select 1 from public.messages m
            join public.conversations c on c.id = m.conversation_id
            where m.id = feedback.message_id and c.user_id = auth.uid()
        )
    );

drop policy if exists feedback_insert_own on public.feedback;
create policy feedback_insert_own on public.feedback
    for insert with check (
        user_id = auth.uid()
        and exists (
            select 1 from public.messages m
            join public.conversations c on c.id = m.conversation_id
            where m.id = feedback.message_id and c.user_id = auth.uid()
        )
    );

drop policy if exists feedback_update_own on public.feedback;
create policy feedback_update_own on public.feedback
    for update using (user_id = auth.uid()) with check (user_id = auth.uid());

drop policy if exists feedback_delete_own on public.feedback;
create policy feedback_delete_own on public.feedback
    for delete using (user_id = auth.uid());

-- ---------------------------------------------------------------------------
-- user_profiles: owner only
-- ---------------------------------------------------------------------------
drop policy if exists user_profiles_select_own on public.user_profiles;
create policy user_profiles_select_own on public.user_profiles
    for select using (auth.uid() = user_id);

drop policy if exists user_profiles_insert_own on public.user_profiles;
create policy user_profiles_insert_own on public.user_profiles
    for insert with check (auth.uid() = user_id);

drop policy if exists user_profiles_update_own on public.user_profiles;
create policy user_profiles_update_own on public.user_profiles
    for update using (auth.uid() = user_id) with check (auth.uid() = user_id);
