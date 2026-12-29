-- Phase 6: save verified source references with assistant replies.

create table public.citations (
    id uuid primary key default gen_random_uuid(),
    message_id uuid not null
        references public.messages(id) on delete restrict,
    ordinal integer not null check (ordinal > 0),
    source_kind text not null check (source_kind in ('kb', 'web')),
    title text not null check (btrim(title) <> ''),
    chunk_id text,
    source_url text,
    anchor text,
    page_number integer check (page_number is null or page_number > 0),
    created_at timestamptz not null default now(),
    unique (message_id, ordinal),
    check (
        (source_kind = 'kb' and chunk_id is not null and source_url is null)
        or (source_kind = 'web' and chunk_id is null and source_url is not null)
    )
);

create index citations_message_idx on public.citations (message_id, ordinal);

alter table public.citations enable row level security;
alter table public.citations force row level security;

revoke all on public.citations from public, anon, authenticated;
grant select, insert on public.citations to it_support_backend;

create policy citations_read_owned_rows
    on public.citations
    for select
    to it_support_backend
    using (
        exists (
            select 1
            from public.messages
            join public.conversation_turns
              on conversation_turns.id = messages.turn_id
            join public.conversations
              on conversations.id = conversation_turns.conversation_id
            where messages.id = citations.message_id
              and conversations.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );

create policy citations_insert_owned_rows
    on public.citations
    for insert
    to it_support_backend
    with check (
        exists (
            select 1
            from public.messages
            join public.conversation_turns
              on conversation_turns.id = messages.turn_id
            join public.conversations
              on conversations.id = conversation_turns.conversation_id
            where messages.id = citations.message_id
              and messages.speaker = 'assistant'
              and conversations.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );
