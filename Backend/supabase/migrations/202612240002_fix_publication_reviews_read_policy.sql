-- Phase 10 corrective migration: restrict publication-review reads to the
-- reviewer's own authorized review or the employee who owns the draft.

create or replace function private.resolution_draft_source_info(
    p_confirmation_event_id uuid
)
returns table(source_employee_id uuid, event_kind text, ticket_status text)
language sql
stable
security definer
set search_path = pg_catalog, public
as $$
    select c.employee_id, e.kind, t.status
    from public.ticket_events e
    join public.tickets t on t.id = e.ticket_id
    join public.issues i on i.id = t.issue_id
    join public.conversations c on c.id = i.conversation_id
    where e.id = p_confirmation_event_id;
$$;

revoke all on function private.resolution_draft_source_info(uuid)
    from public, anon, authenticated;
grant execute on function private.resolution_draft_source_info(uuid)
    to it_support_backend;

drop policy if exists publication_reviews_read_owner_or_reviewer
    on private.publication_reviews;

create policy publication_reviews_read_owner_or_reviewer
    on private.publication_reviews
    for select
    to it_support_backend
    using (
        reviewer_id = nullif(current_setting('app.employee_id', true), '')::uuid
        and exists (
            select 1
            from public.employees r
            where r.id = reviewer_id
              and r.role = 'reviewer'
              and r.is_active
        )
        or exists (
            select 1
            from private.resolution_drafts d
            cross join lateral private.resolution_draft_source_info(
                d.confirmation_event_id
            ) src
            where d.id = publication_reviews.draft_id
              and src.source_employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );
