-- Phase 2, 02.02: close tables before granting scoped backend reads.

alter table public.employees enable row level security;
alter table public.employees force row level security;
alter table public.devices enable row level security;
alter table public.devices force row level security;

revoke all on public.employees from public, anon, authenticated;
revoke all on public.devices from public, anon, authenticated;

grant usage on schema public to it_support_backend, it_support_readonly;
grant select on public.employees, public.devices
    to it_support_backend, it_support_readonly;

create policy employees_read_own_row
    on public.employees
    for select
    to it_support_backend, it_support_readonly
    using (id = nullif(current_setting('app.employee_id', true), '')::uuid);

create policy devices_read_owned_rows
    on public.devices
    for select
    to it_support_backend, it_support_readonly
    using (employee_id = nullif(current_setting('app.employee_id', true), '')::uuid);
