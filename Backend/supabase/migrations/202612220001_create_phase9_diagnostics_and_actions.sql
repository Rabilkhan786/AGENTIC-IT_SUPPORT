-- Phase 9 (reconciled): bounded investigations, reviewed external actions and verification.
-- Removed retired device-repair and Docker sandbox structures.

create table public.accounts (
    id uuid primary key default gen_random_uuid(),
    employee_id uuid not null unique references public.employees(id) on delete restrict,
    is_locked boolean not null default false,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (id, employee_id)
);

create schema if not exists private;

create table private.investigations (
    id uuid primary key default gen_random_uuid(),
    ticket_id uuid not null references public.tickets(id) on delete restrict,
    episode_no integer not null check (episode_no > 0),
    limits jsonb not null check (jsonb_typeof(limits) = 'object'),
    calls_used integer not null default 0 check (calls_used >= 0),
    retries_used integer not null default 0 check (retries_used >= 0),
    failures integer not null default 0 check (failures >= 0),
    elapsed_ms bigint not null default 0 check (elapsed_ms >= 0),
    created_at timestamptz not null default now(),
    ended_at timestamptz,
    unique (ticket_id, episode_no)
);

create unique index investigations_one_active_idx
    on private.investigations (ticket_id)
    where ended_at is null;

create table private.diagnostic_steps (
    id uuid primary key default gen_random_uuid(),
    investigation_id uuid not null
        references private.investigations(id) on delete restrict,
    step_key text not null check (btrim(step_key) <> ''),
    check_name text not null check (btrim(check_name) <> ''),
    target_ref text not null check (btrim(target_ref) <> ''),
    input_digest text not null check (btrim(input_digest) <> ''),
    outcome_code text,
    finding jsonb check (finding is null or jsonb_typeof(finding) = 'object'),
    observed_at timestamptz,
    unique (investigation_id, step_key)
);

create table private.action_requests (
    action_id uuid primary key default gen_random_uuid(),
    issue_id uuid not null references public.issues(id) on delete restrict,
    ticket_id uuid not null references public.tickets(id) on delete restrict,
    requester_id uuid not null references public.employees(id) on delete restrict,
    account_id uuid,
    connection_ref text check (connection_ref is null or btrim(connection_ref) <> ''),
    target_ref text check (target_ref is null or btrim(target_ref) <> ''),
    origin_turn_id uuid references public.conversation_turns(id) on delete restrict,
    thread_id text not null unique check (btrim(thread_id) <> ''),
    proposal_key text not null check (btrim(proposal_key) <> ''),
    operation text not null check (btrim(operation) <> ''),
    arguments jsonb not null check (jsonb_typeof(arguments) = 'object'),
    expected_outcome text not null check (btrim(expected_outcome) <> ''),
    policy_revision text not null check (btrim(policy_revision) <> ''),
    schema_digest text not null check (btrim(schema_digest) <> ''),
    authorization_mode text not null check (
        authorization_mode in ('preapproved', 'review_required', 'blocked')
    ),
    reviewer_scope text,
    proposal_digest text not null check (btrim(proposal_digest) <> ''),
    status text not null check (status in (
        'pending_approval', 'pending_execution', 'executing',
        'pending_verification', 'verified', 'no_op', 'failed', 'denied',
        'expired', 'cancelled'
    )),
    expires_at timestamptz not null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (ticket_id, proposal_key),
    unique (action_id, ticket_id),
    unique (action_id, proposal_digest),
    foreign key (ticket_id, issue_id)
        references public.tickets(id, issue_id) on delete restrict,
    foreign key (origin_turn_id, issue_id)
        references public.conversation_turns(id, issue_id) on delete restrict,
    foreign key (account_id, requester_id)
        references public.accounts(id, employee_id) on delete restrict,
    check (
        (account_id is not null and connection_ref is null and target_ref is null)
        or (account_id is null and connection_ref is not null and target_ref is not null)
    ),
    check (operation <> 'mock_unlock' or account_id is not null),
    check (operation = 'mock_unlock' or account_id is null)
);

create unique index action_requests_one_open_unlock_idx
    on private.action_requests (account_id)
    where account_id is not null
      and operation = 'mock_unlock'
      and status in ('pending_approval', 'pending_execution', 'executing', 'pending_verification');

create table private.approvals (
    approval_id uuid primary key default gen_random_uuid(),
    action_id uuid not null unique references private.action_requests(action_id) on delete restrict,
    proposal_digest text not null,
    reviewer_id uuid not null references public.employees(id) on delete restrict,
    decision text not null check (decision in ('approved', 'denied', 'cancelled', 'expired')),
    reason text,
    decided_at timestamptz not null default now(),
    foreign key (action_id, proposal_digest)
        references private.action_requests(action_id, proposal_digest) on delete restrict
);

create table private.execution_claims (
    action_id uuid primary key references private.action_requests(action_id) on delete restrict,
    dispatch_key text not null unique check (btrim(dispatch_key) <> ''),
    proposal_digest text not null,
    claimed_at timestamptz not null default now(),
    foreign key (action_id, proposal_digest)
        references private.action_requests(action_id, proposal_digest) on delete restrict
);

create table private.action_executions (
    execution_id uuid primary key default gen_random_uuid(),
    action_id uuid not null unique references private.execution_claims(action_id) on delete restrict,
    result text not null check (result in ('succeeded', 'no_op', 'failed')),
    provider_ref text,
    locked_before boolean,
    locked_after boolean,
    error_code text,
    check ((locked_before is null) = (locked_after is null))
);

create table private.execution_verifications (
    id uuid primary key default gen_random_uuid(),
    execution_id uuid not null references private.action_executions(execution_id) on delete restrict,
    check_key text not null check (btrim(check_key) <> ''),
    check_name text not null check (btrim(check_name) <> ''),
    observed_at timestamptz not null default now(),
    result text not null check (result in ('passed', 'failed', 'unknown')),
    evidence_ref text,
    unique (execution_id, check_key)
);

create table private.audit_events (
    id uuid primary key default gen_random_uuid(),
    employee_id uuid references public.employees(id) on delete restrict,
    actor_kind text not null check (actor_kind in ('user', 'system')),
    object_kind text not null check (btrim(object_kind) <> ''),
    object_id uuid not null,
    event text not null check (btrim(event) <> ''),
    request_id text not null check (btrim(request_id) <> ''),
    event_key text not null unique check (btrim(event_key) <> ''),
    outcome text not null check (btrim(outcome) <> ''),
    created_at timestamptz not null default now(),
    check (
        (actor_kind = 'user' and employee_id is not null)
        or (actor_kind = 'system' and employee_id is null)
    )
);

alter table public.accounts enable row level security;
alter table public.accounts force row level security;
alter table private.investigations enable row level security;
alter table private.investigations force row level security;
alter table private.diagnostic_steps enable row level security;
alter table private.diagnostic_steps force row level security;
alter table private.action_requests enable row level security;
alter table private.action_requests force row level security;
alter table private.approvals enable row level security;
alter table private.approvals force row level security;
alter table private.execution_claims enable row level security;
alter table private.execution_claims force row level security;
alter table private.action_executions enable row level security;
alter table private.action_executions force row level security;
alter table private.execution_verifications enable row level security;
alter table private.execution_verifications force row level security;
alter table private.audit_events enable row level security;
alter table private.audit_events force row level security;

revoke all on public.accounts from public, anon, authenticated;
revoke all on all tables in schema private from public, anon, authenticated;
grant select, insert, update on public.accounts to it_support_backend;
grant usage on schema private to it_support_backend;
grant select, insert, update on private.investigations, private.diagnostic_steps
    to it_support_backend;
grant select, insert on private.action_requests to it_support_backend;
grant update (status, updated_at) on private.action_requests to it_support_backend;
grant select, insert on private.approvals,
    private.execution_claims, private.action_executions,
    private.execution_verifications, private.audit_events
    to it_support_backend;

create policy accounts_owned_rows on public.accounts
    for all to it_support_backend
    using (employee_id = nullif(current_setting('app.employee_id', true), '')::uuid)
    with check (employee_id = nullif(current_setting('app.employee_id', true), '')::uuid);

create policy investigations_owned_rows on private.investigations
    for all to it_support_backend
    using (exists (
        select 1 from public.tickets t
        join public.issues i on i.id = t.issue_id
        join public.conversations c on c.id = i.conversation_id
        where t.id = investigations.ticket_id
          and c.employee_id = nullif(current_setting('app.employee_id', true), '')::uuid
    ))
    with check (exists (
        select 1 from public.tickets t
        join public.issues i on i.id = t.issue_id
        join public.conversations c on c.id = i.conversation_id
        where t.id = investigations.ticket_id
          and c.employee_id = nullif(current_setting('app.employee_id', true), '')::uuid
    ));

create policy diagnostic_steps_owned_rows on private.diagnostic_steps
    for all to it_support_backend
    using (exists (
        select 1 from private.investigations inv
        where inv.id = diagnostic_steps.investigation_id
    ))
    with check (exists (
        select 1 from private.investigations inv
        where inv.id = diagnostic_steps.investigation_id
    ));

create policy action_requests_owned_rows on private.action_requests
    for all to it_support_backend
    using (
        requester_id = nullif(current_setting('app.employee_id', true), '')::uuid
        and exists (
            select 1 from public.tickets t
            join public.issues i on i.id = t.issue_id
            join public.conversations c on c.id = i.conversation_id
            where t.id = action_requests.ticket_id
              and i.id = action_requests.issue_id
              and c.employee_id = action_requests.requester_id
        )
    )
    with check (
        requester_id = nullif(current_setting('app.employee_id', true), '')::uuid
        and exists (
            select 1 from public.tickets t
            join public.issues i on i.id = t.issue_id
            join public.conversations c on c.id = i.conversation_id
            where t.id = action_requests.ticket_id
              and i.id = action_requests.issue_id
              and c.employee_id = action_requests.requester_id
        )
    );

create policy action_requests_reviewer_read on private.action_requests
    for select to it_support_backend
    using (
        requester_id <> nullif(current_setting('app.employee_id', true), '')::uuid
        and status in (
            'pending_approval', 'pending_execution', 'executing', 'pending_verification',
            'verified', 'no_op', 'failed', 'denied', 'cancelled', 'expired'
        )
        and exists (
            select 1 from public.employees e
            where e.id = nullif(current_setting('app.employee_id', true), '')::uuid
              and e.role = 'reviewer'
              and e.is_active
        )
    );

create policy action_requests_reviewer_update on private.action_requests
    for update to it_support_backend
    using (
        status = 'pending_approval'
        and requester_id <> nullif(current_setting('app.employee_id', true), '')::uuid
        and exists (
            select 1 from public.employees e
            where e.id = nullif(current_setting('app.employee_id', true), '')::uuid
              and e.role = 'reviewer'
              and e.is_active
        )
    )
    with check (
        status in ('pending_execution', 'denied', 'cancelled', 'expired')
        and requester_id <> nullif(current_setting('app.employee_id', true), '')::uuid
        and exists (
            select 1 from public.employees e
            where e.id = nullif(current_setting('app.employee_id', true), '')::uuid
              and e.role = 'reviewer'
              and e.is_active
        )
    );

create policy approvals_read_owned_or_reviewer on private.approvals
    for select to it_support_backend
    using (
        exists (
            select 1 from private.action_requests a
            where a.action_id = approvals.action_id
              and a.requester_id = nullif(current_setting('app.employee_id', true), '')::uuid
        )
        or reviewer_id = nullif(current_setting('app.employee_id', true), '')::uuid
    );

create policy approvals_insert_independent_reviewer on private.approvals
    for insert to it_support_backend
    with check (
        reviewer_id = nullif(current_setting('app.employee_id', true), '')::uuid
        and exists (
            select 1 from public.employees e
            where e.id = reviewer_id
              and e.role = 'reviewer'
              and e.is_active
        )
        and exists (
            select 1 from private.action_requests a
            where a.action_id = approvals.action_id
              and a.proposal_digest = approvals.proposal_digest
              and a.requester_id <> approvals.reviewer_id
              and a.status = 'pending_approval'
        )
    );

create policy execution_claims_owned_rows on private.execution_claims
    for all to it_support_backend
    using (exists (
        select 1 from private.action_requests a
        where a.action_id = execution_claims.action_id
          and a.requester_id = nullif(current_setting('app.employee_id', true), '')::uuid
    ))
    with check (exists (
        select 1 from private.action_requests a
        where a.action_id = execution_claims.action_id
          and a.requester_id = nullif(current_setting('app.employee_id', true), '')::uuid
    ));

create policy action_executions_owned_rows on private.action_executions
    for all to it_support_backend
    using (exists (
        select 1 from private.execution_claims c
        join private.action_requests a on a.action_id = c.action_id
        where c.action_id = action_executions.action_id
          and a.requester_id = nullif(current_setting('app.employee_id', true), '')::uuid
    ))
    with check (exists (
        select 1 from private.execution_claims c
        join private.action_requests a on a.action_id = c.action_id
        where c.action_id = action_executions.action_id
          and a.requester_id = nullif(current_setting('app.employee_id', true), '')::uuid
    ));

create policy execution_verifications_owned_rows on private.execution_verifications
    for all to it_support_backend
    using (exists (
        select 1 from private.action_executions e
        where e.execution_id = execution_verifications.execution_id
    ))
    with check (exists (
        select 1 from private.action_executions e
        where e.execution_id = execution_verifications.execution_id
    ));

create policy audit_events_owned_rows on private.audit_events
    for all to it_support_backend
    using (employee_id = nullif(current_setting('app.employee_id', true), '')::uuid)
    with check (employee_id = nullif(current_setting('app.employee_id', true), '')::uuid);

create trigger accounts_set_updated_at
before update on public.accounts
for each row execute function public.set_updated_at();

create trigger action_requests_set_updated_at
before update on private.action_requests
for each row execute function public.set_updated_at();

alter table public.ticket_events
    add constraint ticket_events_action_ticket_fkey
    foreign key (action_id, ticket_id)
    references private.action_requests(action_id, ticket_id)
    on delete restrict;

-- Checkpoint tables are created later by AsyncPostgresSaver.setup(). If they
-- already exist, replace legacy/existing policies atomically with one policy.
do $$
declare
    table_name text;
begin
    foreach table_name in array array['checkpoints', 'checkpoint_blobs', 'checkpoint_writes']
    loop
        if to_regclass(format('private.%s', table_name)) is not null then
            execute format('alter table private.%1$I enable row level security', table_name);
            execute format('alter table private.%1$I force row level security', table_name);
            execute format('drop policy if exists %1$I_owned_issue_thread on private.%1$I', table_name);
            execute format('drop policy if exists %1$I_owned_threads on private.%1$I', table_name);
            execute format($policy$
                create policy %1$I_owned_threads on private.%1$I
                for all to it_support_backend
                using (
                    exists (
                        select 1
                        from public.issues i
                        join public.conversations c on c.id = i.conversation_id
                        where i.thread_id = %1$I.thread_id
                          and c.employee_id =
                              nullif(current_setting('app.employee_id', true), '')::uuid
                    )
                    or exists (
                        select 1
                        from private.action_requests a
                        join public.tickets t on t.id = a.ticket_id
                        join public.issues i on i.id = t.issue_id
                        join public.conversations c on c.id = i.conversation_id
                        where a.thread_id = %1$I.thread_id
                          and a.requester_id =
                              nullif(current_setting('app.employee_id', true), '')::uuid
                          and c.employee_id = a.requester_id
                    )
                )
                with check (
                    exists (
                        select 1
                        from public.issues i
                        join public.conversations c on c.id = i.conversation_id
                        where i.thread_id = %1$I.thread_id
                          and c.employee_id =
                              nullif(current_setting('app.employee_id', true), '')::uuid
                    )
                    or exists (
                        select 1
                        from private.action_requests a
                        join public.tickets t on t.id = a.ticket_id
                        join public.issues i on i.id = t.issue_id
                        join public.conversations c on c.id = i.conversation_id
                        where a.thread_id = %1$I.thread_id
                          and a.requester_id =
                              nullif(current_setting('app.employee_id', true), '')::uuid
                          and c.employee_id = a.requester_id
                    )
                )
            $policy$, table_name);
        end if;
    end loop;
end $$;