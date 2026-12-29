-- Phase 10 (unapplied): reviewed knowledge drafts and immutable publication reviews.
-- Does not create document, revision or chunk catalog tables.

create table private.resolution_drafts (
    id uuid primary key default gen_random_uuid(),
    confirmation_event_id uuid not null
        references public.ticket_events(id) on delete restrict,
    revision_no integer not null check (revision_no > 0),
    content text not null check (btrim(content) <> ''),
    content_digest text not null check (content_digest ~ '^[0-9a-f]{64}$'),
    publication_status text not null check (publication_status in (
        'draft',
        'pending_review',
        'approved',
        'denied',
        'publishing',
        'published',
        'failed',
        'withdrawn',
        'superseded'
    )),
    published_document_id text check (
        published_document_id is null
        or published_document_id ~ '^[0-9a-f]{64}$'
    ),
    published_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (confirmation_event_id, revision_no),
    unique (id, content_digest),
    check ((published_document_id is null) = (published_at is null)),
    check (
        publication_status <> 'published'
        or (published_document_id is not null and published_at is not null)
    )
);

create table private.publication_reviews (
    id uuid primary key default gen_random_uuid(),
    draft_id uuid not null unique
        references private.resolution_drafts(id) on delete restrict,
    reviewer_id uuid not null
        references public.employees(id) on delete restrict,
    review_digest text not null check (review_digest ~ '^[0-9a-f]{64}$'),
    decision text not null check (decision in ('approved', 'denied')),
    reason text,
    request_id text not null check (btrim(request_id) <> ''),
    decided_at timestamptz not null default now(),
    unique (reviewer_id, request_id),
    foreign key (draft_id, review_digest)
        references private.resolution_drafts(id, content_digest) on delete restrict
);

alter table private.resolution_drafts enable row level security;
alter table private.resolution_drafts force row level security;
alter table private.publication_reviews enable row level security;
alter table private.publication_reviews force row level security;

revoke all on private.resolution_drafts from public, anon, authenticated;
revoke all on private.publication_reviews from public, anon, authenticated;

grant usage on schema private to it_support_backend;
-- Keep content, content_digest, confirmation_event_id and revision_no immutable.
grant select, insert on private.resolution_drafts to it_support_backend;
grant update (publication_status, published_document_id, published_at, updated_at)
    on private.resolution_drafts to it_support_backend;
-- Reviews are append-only.
grant select, insert on private.publication_reviews to it_support_backend;

-- One-way RLS reference graph to avoid mutual recursion:
--   resolution_drafts   -> public.ticket_events / tickets / issues / conversations / employees
--   publication_reviews -> private.resolution_drafts (never the reverse)

create policy resolution_drafts_owner_read
    on private.resolution_drafts
    for select
    to it_support_backend
    using (
        exists (
            select 1
            from public.ticket_events e
            join public.tickets t on t.id = e.ticket_id
            join public.issues i on i.id = t.issue_id
            join public.conversations c on c.id = i.conversation_id
            where e.id = resolution_drafts.confirmation_event_id
              and c.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );

create policy resolution_drafts_owner_insert
    on private.resolution_drafts
    for insert
    to it_support_backend
    with check (
        publication_status in ('draft', 'pending_review')
        and published_document_id is null
        and published_at is null
        and exists (
            select 1
            from public.ticket_events e
            join public.tickets t on t.id = e.ticket_id
            join public.issues i on i.id = t.issue_id
            join public.conversations c on c.id = i.conversation_id
            where e.id = resolution_drafts.confirmation_event_id
              and e.kind = 'confirmed'
              and c.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );

-- Source employees cannot approve, publish or self-authorize their own drafts.
create policy resolution_drafts_owner_update
    on private.resolution_drafts
    for update
    to it_support_backend
    using (
        publication_status in ('draft', 'pending_review', 'approved')
        and exists (
            select 1
            from public.ticket_events e
            join public.tickets t on t.id = e.ticket_id
            join public.issues i on i.id = t.issue_id
            join public.conversations c on c.id = i.conversation_id
            where e.id = resolution_drafts.confirmation_event_id
              and c.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    )
    with check (
        publication_status in ('draft', 'pending_review', 'withdrawn', 'superseded')
        and published_document_id is null
        and published_at is null
        and exists (
            select 1
            from public.ticket_events e
            join public.tickets t on t.id = e.ticket_id
            join public.issues i on i.id = t.issue_id
            join public.conversations c on c.id = i.conversation_id
            where e.id = resolution_drafts.confirmation_event_id
              and c.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );

create policy resolution_drafts_reviewer_read
    on private.resolution_drafts
    for select
    to it_support_backend
    using (
        publication_status in (
            'pending_review', 'approved', 'denied', 'publishing',
            'published', 'failed', 'withdrawn', 'superseded'
        )
        and exists (
            select 1
            from public.employees r
            where r.id = nullif(current_setting('app.employee_id', true), '')::uuid
              and r.role = 'reviewer'
              and r.is_active
        )
        and exists (
            select 1
            from public.ticket_events e
            join public.tickets t on t.id = e.ticket_id
            join public.issues i on i.id = t.issue_id
            join public.conversations c on c.id = i.conversation_id
            where e.id = resolution_drafts.confirmation_event_id
              and c.employee_id <>
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );

create policy resolution_drafts_reviewer_update
    on private.resolution_drafts
    for update
    to it_support_backend
    using (
        publication_status in ('pending_review', 'approved', 'publishing', 'published')
        and exists (
            select 1
            from public.employees r
            where r.id = nullif(current_setting('app.employee_id', true), '')::uuid
              and r.role = 'reviewer'
              and r.is_active
        )
        and exists (
            select 1
            from public.ticket_events e
            join public.tickets t on t.id = e.ticket_id
            join public.issues i on i.id = t.issue_id
            join public.conversations c on c.id = i.conversation_id
            where e.id = resolution_drafts.confirmation_event_id
              and c.employee_id <>
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    )
    with check (
        publication_status in ('approved', 'denied', 'publishing', 'published', 'failed', 'withdrawn')
        and exists (
            select 1
            from public.employees r
            where r.id = nullif(current_setting('app.employee_id', true), '')::uuid
              and r.role = 'reviewer'
              and r.is_active
        )
        and exists (
            select 1
            from public.ticket_events e
            join public.tickets t on t.id = e.ticket_id
            join public.issues i on i.id = t.issue_id
            join public.conversations c on c.id = i.conversation_id
            where e.id = resolution_drafts.confirmation_event_id
              and c.employee_id <>
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );

create policy publication_reviews_read_owner_or_reviewer
    on private.publication_reviews
    for select
    to it_support_backend
    using (
        reviewer_id = nullif(current_setting('app.employee_id', true), '')::uuid
        or exists (
            select 1
            from private.resolution_drafts d
            where d.id = publication_reviews.draft_id
        )
    );

create policy publication_reviews_insert_independent_reviewer
    on private.publication_reviews
    for insert
    to it_support_backend
    with check (
        reviewer_id = nullif(current_setting('app.employee_id', true), '')::uuid
        and exists (
            select 1
            from public.employees r
            where r.id = reviewer_id
              and r.role = 'reviewer'
              and r.is_active
        )
        and exists (
            select 1
            from private.resolution_drafts d
            join public.ticket_events e on e.id = d.confirmation_event_id
            join public.tickets t on t.id = e.ticket_id
            join public.issues i on i.id = t.issue_id
            join public.conversations c on c.id = i.conversation_id
            where d.id = publication_reviews.draft_id
              and d.content_digest = publication_reviews.review_digest
              and d.publication_status = 'pending_review'
              and c.employee_id <> publication_reviews.reviewer_id
        )
    );

create trigger resolution_drafts_set_updated_at
before update on private.resolution_drafts
for each row execute function public.set_updated_at();