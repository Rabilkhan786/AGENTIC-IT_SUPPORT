-- Phase 3, 03.02b and 03.05a: owned conversation writes and replay receipts.

grant insert on public.conversations to it_support_backend;

create policy conversations_insert_owned_rows
    on public.conversations
    for insert
    to it_support_backend
    with check (
        employee_id = nullif(current_setting('app.employee_id', true), '')::uuid
    );

create schema if not exists private;

create table private.request_receipts (
    employee_id uuid not null references public.employees(id) on delete restrict,
    operation text not null check (btrim(operation) <> ''),
    request_id text not null check (btrim(request_id) <> ''),
    input_digest text not null check (btrim(input_digest) <> ''),
    state text not null check (state in ('accepted', 'committed', 'failed')),
    resource_kind text,
    resource_id uuid,
    error_code text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    primary key (employee_id, operation, request_id),
    check (
        (resource_kind is null and resource_id is null)
        or (resource_kind is not null and resource_id is not null)
    ),
    check (
        (state in ('accepted', 'committed')
         and resource_kind is not null and resource_id is not null)
        or state = 'failed'
    )
);

alter table private.request_receipts enable row level security;
alter table private.request_receipts force row level security;

revoke all on schema private from public, anon, authenticated;
revoke all on private.request_receipts from public, anon, authenticated;
grant usage on schema private to it_support_backend;
grant select, insert, update on private.request_receipts to it_support_backend;

create policy request_receipts_owned_rows
    on private.request_receipts
    for all
    to it_support_backend
    using (
        employee_id = nullif(current_setting('app.employee_id', true), '')::uuid
    )
    with check (
        employee_id = nullif(current_setting('app.employee_id', true), '')::uuid
    );

create trigger request_receipts_set_updated_at
before update on private.request_receipts
for each row execute function public.set_updated_at();
