-- Phase 3, 03.01c: allow the backend to save owned turns and messages.

grant insert on public.conversation_turns, public.messages to it_support_backend;

create policy conversation_turns_insert_owned_rows
    on public.conversation_turns
    for insert
    to it_support_backend
    with check (
        exists (
            select 1
            from public.conversations
            where conversations.id = conversation_turns.conversation_id
              and conversations.employee_id =
                  nullif(current_setting('app.employee_id', true), '')::uuid
        )
        and (
            issue_id is null
            or exists (
                select 1
                from public.issues
                where issues.id = conversation_turns.issue_id
                  and issues.conversation_id = conversation_turns.conversation_id
            )
        )
    );

create policy messages_insert_owned_rows
    on public.messages
    for insert
    to it_support_backend
    with check (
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
