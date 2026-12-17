-- Phase 3, 03.01b: store ordered conversation turns and messages.

create table public.conversation_turns (
    id uuid primary key default gen_random_uuid(),
    conversation_id uuid not null
        references public.conversations(id) on delete restrict,
    issue_id uuid,
    request_id text not null check (btrim(request_id) <> ''),
    route text check (route is null or route in (
        'DIRECT', 'CLARIFY', 'KNOWLEDGE', 'ACTION', 'ESCALATE'
    )),
    status text not null default 'queued'
        check (status in (
            'queued', 'running', 'answered', 'needs_input',
            'pending_approval', 'pending_execution', 'pending_verification',
            'escalated', 'completed', 'denied', 'cancelled', 'expired', 'failed'
        )),
    evidence_status text check (evidence_status is null or evidence_status in (
        'kb', 'web', 'insufficient', 'not_applicable'
    )),
    response_snapshot jsonb,
    error_code text,
    claim_token uuid,
    lease_until timestamptz,
    finished_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (conversation_id, request_id),
    unique (id, issue_id),
    foreign key (issue_id, conversation_id)
        references public.issues (id, conversation_id)
        on delete restrict
);

create table public.messages (
    id uuid primary key default gen_random_uuid(),
    turn_id uuid not null
        references public.conversation_turns(id) on delete restrict,
    speaker text not null check (speaker in ('employee', 'assistant')),
    body text not null check (btrim(body) <> ''),
    ordinal integer not null check (ordinal > 0),
    created_at timestamptz not null default now(),
    unique (turn_id, ordinal)
);

create unique index conversation_turns_running_issue_idx
    on public.conversation_turns (issue_id)
    where status = 'running';

create index conversation_turns_conversation_created_idx
    on public.conversation_turns (conversation_id, created_at, id);

create index messages_turn_ordinal_idx
    on public.messages (turn_id, ordinal);

alter table public.conversation_turns enable row level security;
alter table public.conversation_turns force row level security;
alter table public.messages enable row level security;
alter table public.messages force row level security;

revoke all on public.conversation_turns from public, anon, authenticated;
revoke all on public.messages from public, anon, authenticated;

grant usage on schema public to it_support_backend;
grant select on public.conversation_turns, public.messages to it_support_backend;

create policy conversation_turns_read_owned_rows
    on public.conversation_turns
    for select
    to it_support_backend
    using (
        exists (
            select 1
            from public.conversations
            where conversations.id = conversation_turns.conversation_id
              and conversations.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );

create policy messages_read_owned_rows
    on public.messages
    for select
    to it_support_backend
    using (
        exists (
            select 1
            from public.conversation_turns
            join public.conversations
              on conversations.id = conversation_turns.conversation_id
            where conversation_turns.id = messages.turn_id
              and conversations.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );

create trigger conversation_turns_set_updated_at
before update on public.conversation_turns
for each row execute function public.set_updated_at();
