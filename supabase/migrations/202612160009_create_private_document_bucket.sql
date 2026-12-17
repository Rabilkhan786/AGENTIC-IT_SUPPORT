-- Phase 4, 04.01: keep original support documents private and backend-only.

insert into storage.buckets (id, name, public)
values ('it-support-documents', 'it-support-documents', false)
on conflict (id) do update
set name = excluded.name,
    public = false;
