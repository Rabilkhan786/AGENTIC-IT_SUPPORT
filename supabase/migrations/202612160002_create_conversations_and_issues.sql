-- Phase 3, 03.01a: store employee-owned conversations and issues.

create table public.conversations (
    id uuid primary key default gen_random_uuid(),
    employee_id uuid not null references public.employees(id) on delete restrict,
    title text,
    archived_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table public.issues (
    id uuid primary key default gen_random_uuid(),
    conversation_id uuid not null
        references public.conversations(id) on delete restrict,
    kind text not null check (kind in ('troubleshooting', 'information', 'action')),
    summary text not null check (btrim(summary) <> ''),
    confirmed_facts jsonb not null default '{}'::jsonb
        check (jsonb_typeof(confirmed_facts) = 'object'),
    pending_field text,
    status text not null
        check (status in ('open', 'waiting', 'escalated', 'resolved', 'reopened', 'cancelled')),
    thread_id text not null unique check (btrim(thread_id) <> ''),
    resolved_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (id, conversation_id)
);

create index conversations_employee_updated_idx
    on public.conversations (employee_id, updated_at desc, id);

create index issues_conversation_updated_idx
    on public.issues (conversation_id, updated_at desc);

alter table public.conversations enable row level security;
alter table public.conversations force row level security;
alter table public.issues enable row level security;
alter table public.issues force row level security;

revoke all on public.conversations from public, anon, authenticated;
revoke all on public.issues from public, anon, authenticated;

grant usage on schema public to it_support_backend;
grant select on public.conversations, public.issues to it_support_backend;

create policy conversations_read_own_rows
    on public.conversations
    for select
    to it_support_backend
    using (employee_id = nullif(current_setting('app.employee_id', true), '')::uuid);

create policy issues_read_owned_rows
    on public.issues
    for select
    to it_support_backend
    using (
        exists (
            select 1
            from public.conversations
            where conversations.id = issues.conversation_id
              and conversations.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );

create trigger conversations_set_updated_at
before update on public.conversations
for each row execute function public.set_updated_at();

create trigger issues_set_updated_at
before update on public.issues
for each row execute function public.set_updated_at();
