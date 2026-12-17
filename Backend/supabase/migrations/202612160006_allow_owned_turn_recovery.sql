-- Phase 3, 03.08b: allow the backend to release its own stale turn claims.

grant update on public.conversation_turns to it_support_backend;

create policy conversation_turns_update_owned_rows
    on public.conversation_turns
    for update
    to it_support_backend
    using (
        exists (
            select 1
            from public.conversations
            where conversations.id = conversation_turns.conversation_id
              and conversations.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    )
    with check (
        exists (
            select 1
            from public.conversations
            where conversations.id = conversation_turns.conversation_id
              and conversations.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
    );
