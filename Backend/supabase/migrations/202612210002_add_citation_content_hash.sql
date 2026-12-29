-- Phase 6 follow-up: retain the exact chunk hash used by each citation.

alter table public.citations
    add column if not exists content_hash text;
