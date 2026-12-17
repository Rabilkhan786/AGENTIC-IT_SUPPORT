-- Phase 2 review: use one active role and maintain update timestamps.

drop policy employees_read_own_row on public.employees;
drop policy devices_read_owned_rows on public.devices;

revoke all on public.employees from it_support_readonly;
revoke all on public.devices from it_support_readonly;
revoke usage on schema public from it_support_readonly;
drop role it_support_readonly;

create policy employees_read_own_row
    on public.employees
    for select
    to it_support_backend
    using (id = nullif(current_setting('app.employee_id', true), '')::uuid);

create policy devices_read_owned_rows
    on public.devices
    for select
    to it_support_backend
    using (employee_id = nullif(current_setting('app.employee_id', true), '')::uuid);

grant it_support_backend to postgres with set true;

create or replace function public.set_updated_at()
returns trigger
language plpgsql
set search_path = public
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

revoke all on function public.set_updated_at() from public, anon, authenticated;

create trigger employees_set_updated_at
before update on public.employees
for each row execute function public.set_updated_at();

create trigger devices_set_updated_at
before update on public.devices
for each row execute function public.set_updated_at();
