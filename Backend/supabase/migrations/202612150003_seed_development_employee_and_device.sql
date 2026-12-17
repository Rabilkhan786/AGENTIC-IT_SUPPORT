-- Phase 2, 02.03: seed the permanent local development identity.

insert into public.employees (id, name, role, is_active)
values (
    '00000000-0000-4000-8000-000000000001',
    'Development Employee',
    'employee',
    true
)
on conflict (id) do update
set name = excluded.name,
    role = excluded.role,
    is_active = excluded.is_active,
    updated_at = now();

insert into public.devices (
    id,
    employee_id,
    name,
    manufacturer,
    model,
    operating_system,
    os_version,
    processor,
    ram_capacity_mb,
    storage_capacity_gb,
    storage_type,
    system_architecture,
    installed_applications,
    last_synchronized_at
)
values (
    '00000000-0000-4000-8000-000000000002',
    '00000000-0000-4000-8000-000000000001',
    'Development laptop',
    'Synthetic',
    'Laptop-1',
    'Windows',
    '11',
    'Synthetic CPU',
    16384,
    512,
    'SSD',
    'x86_64',
    '{"browser": "1.0", "vpn-client": "1.0"}'::jsonb,
    now()
)
on conflict (id) do update
set employee_id = excluded.employee_id,
    name = excluded.name,
    manufacturer = excluded.manufacturer,
    model = excluded.model,
    operating_system = excluded.operating_system,
    os_version = excluded.os_version,
    processor = excluded.processor,
    ram_capacity_mb = excluded.ram_capacity_mb,
    storage_capacity_gb = excluded.storage_capacity_gb,
    storage_type = excluded.storage_type,
    system_architecture = excluded.system_architecture,
    installed_applications = excluded.installed_applications,
    last_synchronized_at = excluded.last_synchronized_at,
    updated_at = now();
