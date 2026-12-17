-- Phase 4, 04.02: store document metadata and Pinecone references.

create table public.documents (
    id uuid primary key default gen_random_uuid(),
    title text not null check (btrim(title) <> ''),
    source_origin text not null check (btrim(source_origin) <> ''),
    file_name text not null check (btrim(file_name) <> ''),
    media_type text not null check (btrim(media_type) <> ''),
    storage_key text not null unique check (btrim(storage_key) <> ''),
    content_digest text not null unique check (btrim(content_digest) <> ''),
    withdrawn_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table public.document_revisions (
    id uuid primary key default gen_random_uuid(),
    document_id uuid not null
        references public.documents(id) on delete restrict,
    ordinal integer not null check (ordinal > 0),
    storage_key text not null unique check (btrim(storage_key) <> ''),
    sha256 text not null check (btrim(sha256) <> ''),
    parser_config jsonb not null default '{}'::jsonb
        check (jsonb_typeof(parser_config) = 'object'),
    embedding_model text not null check (btrim(embedding_model) <> ''),
    state text not null
        check (state in ('staged', 'active', 'retired')),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (document_id, ordinal)
);

create unique index document_revisions_one_active_idx
    on public.document_revisions (document_id)
    where state = 'active';

create table public.document_chunks (
    id uuid primary key default gen_random_uuid(),
    revision_id uuid not null
        references public.document_revisions(id) on delete restrict,
    ordinal integer not null check (ordinal > 0),
    anchor text not null check (btrim(anchor) <> ''),
    content_hash text not null check (btrim(content_hash) <> ''),
    vector_id text not null unique check (btrim(vector_id) <> ''),
    created_at timestamptz not null default now(),
    unique (revision_id, ordinal)
);

create index document_revisions_document_idx
    on public.document_revisions (document_id, ordinal desc);

create index document_chunks_revision_idx
    on public.document_chunks (revision_id, ordinal);

alter table public.documents enable row level security;
alter table public.documents force row level security;
alter table public.document_revisions enable row level security;
alter table public.document_revisions force row level security;
alter table public.document_chunks enable row level security;
alter table public.document_chunks force row level security;

revoke all on public.documents from public, anon, authenticated;
revoke all on public.document_revisions from public, anon, authenticated;
revoke all on public.document_chunks from public, anon, authenticated;

grant usage on schema public to it_support_backend;
grant select, insert, update, delete on
    public.documents,
    public.document_revisions,
    public.document_chunks
    to it_support_backend;

create policy documents_backend_access
    on public.documents
    for all
    to it_support_backend
    using (true)
    with check (true);

create policy document_revisions_backend_access
    on public.document_revisions
    for all
    to it_support_backend
    using (true)
    with check (true);

create policy document_chunks_backend_access
    on public.document_chunks
    for all
    to it_support_backend
    using (true)
    with check (true);

create trigger documents_set_updated_at
before update on public.documents
for each row execute function public.set_updated_at();

create trigger document_revisions_set_updated_at
before update on public.document_revisions
for each row execute function public.set_updated_at();
