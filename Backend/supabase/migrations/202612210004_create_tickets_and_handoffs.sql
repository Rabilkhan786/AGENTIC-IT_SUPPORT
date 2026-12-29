-- Phase 8: one owned ticket per issue and append-only ticket history.

create table public.tickets (
    id uuid primary key default gen_random_uuid(),
    issue_id uuid not null unique
        references public.issues(id) on delete restrict,
    reference text not null unique check (btrim(reference) <> ''),
    summary text not null check (btrim(summary) <> ''),
    category text check (
        category is null or category in ('network', 'application', 'access', 'other')
    ),
    priority text check (
        priority is null or priority in ('low', 'normal', 'high')
    ),
    status text not null default 'open' check (status in (
        'open', 'in_progress', 'waiting_for_employee', 'pending_approval',
        'escalated', 'resolved', 'closed', 'reopened', 'cancelled'
    )),
    version bigint not null default 1 check (version > 0),
    resolved_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (id, issue_id)
);

create table public.ticket_events (
    id uuid primary key default gen_random_uuid(),
    ticket_id uuid not null references public.tickets(id) on delete restrict,
    sequence_no bigint not null check (sequence_no > 0),
    request_id text not null check (btrim(request_id) <> ''),
    event_key text not null check (btrim(event_key) <> ''),
    kind text not null check (kind in (
        'created', 'updated', 'diagnostic', 'approval', 'execution',
        'verification', 'handoff', 'confirmed', 'reopened', 'cancelled'
    )),
    status_after text not null check (status_after in (
        'open', 'in_progress', 'waiting_for_employee', 'pending_approval',
        'escalated', 'resolved', 'closed', 'reopened', 'cancelled'
    )),
    summary text,
    action_id uuid,
    created_at timestamptz not null default now(),
    unique (ticket_id, sequence_no),
    unique (ticket_id, event_key)
);

alter table public.tickets enable row level security;
alter table public.tickets force row level security;
alter table public.ticket_events enable row level security;
alter table public.ticket_events force row level security;

revoke all on public.tickets from public, anon, authenticated;
revoke all on public.ticket_events from public, anon, authenticated;

grant select, insert, update on public.tickets to it_support_backend;
grant select, insert on public.ticket_events to it_support_backend;

create policy tickets_read_owned_rows
    on public.tickets
    for select
    to it_support_backend
    using (
        exists (
            select 1
            from public.issues as i
            join public.conversations as c on c.id = i.conversation_id
            where i.id = tickets.issue_id
              and c.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );

create policy tickets_insert_owned_rows
    on public.tickets
    for insert
    to it_support_backend
    with check (
        exists (
            select 1
            from public.issues as i
            join public.conversations as c on c.id = i.conversation_id
            where i.id = tickets.issue_id
              and c.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );

create policy tickets_update_owned_rows
    on public.tickets
    for update
    to it_support_backend
    using (
        exists (
            select 1
            from public.issues as i
            join public.conversations as c on c.id = i.conversation_id
            where i.id = tickets.issue_id
              and c.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    )
    with check (
        exists (
            select 1
            from public.issues as i
            join public.conversations as c on c.id = i.conversation_id
            where i.id = tickets.issue_id
              and c.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );

create policy ticket_events_read_owned_rows
    on public.ticket_events
    for select
    to it_support_backend
    using (
        exists (
            select 1
            from public.tickets as t
            join public.issues as i on i.id = t.issue_id
            join public.conversations as c on c.id = i.conversation_id
            where t.id = ticket_events.ticket_id
              and c.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );

create policy ticket_events_insert_owned_rows
    on public.ticket_events
    for insert
    to it_support_backend
    with check (
        exists (
            select 1
            from public.tickets as t
            join public.issues as i on i.id = t.issue_id
            join public.conversations as c on c.id = i.conversation_id
            where t.id = ticket_events.ticket_id
              and c.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );

create trigger tickets_set_updated_at
before update on public.tickets
for each row execute function public.set_updated_at();
