-- Phase 7: allow the restricted backend to maintain employee-owned issue context.
-- No new issue columns are required: existing confirmed_facts, pending_field
-- and thread_id fields hold the approved Phase 7 context.

grant insert, update on public.issues to it_support_backend;

create policy issues_insert_owned_rows
    on public.issues
    for insert
    to it_support_backend
    with check (
        exists (
            select 1
            from public.conversations
            where conversations.id = issues.conversation_id
              and conversations.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );

create policy issues_update_owned_rows
    on public.issues
    for update
    to it_support_backend
    using (
        exists (
            select 1
            from public.conversations
            where conversations.id = issues.conversation_id
              and conversations.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    )
    with check (
        exists (
            select 1
            from public.conversations
            where conversations.id = issues.conversation_id
              and conversations.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );
