-- Phase 2, 02.01: create employee-owned development records.

create role it_support_backend
    nologin
    nosuperuser
    nocreatedb
    nocreaterole
    noinherit
    noreplication
    nobypassrls;

create role it_support_readonly
    nologin
    nosuperuser
    nocreatedb
    nocreaterole
    noinherit
    noreplication
    nobypassrls;

create table public.employees (
    id uuid primary key default gen_random_uuid(),
    name text not null check (btrim(name) <> ''),
    role text not null check (role in ('employee', 'engineer', 'reviewer')),
    is_active boolean not null default true,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table public.devices (
    id uuid primary key default gen_random_uuid(),
    employee_id uuid not null references public.employees(id) on delete restrict,
    name text not null check (btrim(name) <> ''),
    manufacturer text not null check (btrim(manufacturer) <> ''),
    model text not null check (btrim(model) <> ''),
    operating_system text not null check (btrim(operating_system) <> ''),
    os_version text not null check (btrim(os_version) <> ''),
    processor text not null check (btrim(processor) <> ''),
    ram_capacity_mb integer not null check (ram_capacity_mb > 0),
    storage_capacity_gb integer not null check (storage_capacity_gb > 0),
    storage_type text not null check (btrim(storage_type) <> ''),
    system_architecture text not null check (btrim(system_architecture) <> ''),
    installed_applications jsonb not null default '{}'::jsonb
        check (jsonb_typeof(installed_applications) = 'object'),
    last_synchronized_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index devices_employee_id_idx on public.devices (employee_id);
