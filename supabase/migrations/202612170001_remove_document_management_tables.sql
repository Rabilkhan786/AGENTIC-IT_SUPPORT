-- Simplified knowledge-base architecture.
-- Apply only in an approved isolated database migration window.
-- No CASCADE is used so unexpected dependencies fail safely.

drop table if exists public.document_chunks;
drop table if exists public.document_revisions;
drop table if exists public.documents;
