-- Phase 3 review: allow the backend to maintain owned conversation timestamps.

grant update on public.conversations to it_support_backend;

create policy conversations_update_owned_rows
    on public.conversations
    for update
    to it_support_backend
    using (
        employee_id = nullif(current_setting('app.employee_id', true), '')::uuid
    )
    with check (
        employee_id = nullif(current_setting('app.employee_id', true), '')::uuid
    );
