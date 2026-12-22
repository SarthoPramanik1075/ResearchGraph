-- Phase 1 tables: projects, papers, their PDF files, notes, and saved OpenAlex answers.
--
-- Only the API reads and writes these tables. Row level security is on with no
-- policies, and the browser roles get no rights, so the public Supabase key
-- cannot read anything even if the Data API is turned on later.

create table public.projects (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references auth.users (id) on delete cascade,
  name text not null check (char_length(name) between 1 and 200),
  description text not null default '' check (char_length(description) <= 2000),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index projects_owner_id on public.projects (owner_id);

create table public.papers (
  id uuid primary key default gen_random_uuid(),
  project_id uuid not null references public.projects (id) on delete cascade,
  openalex_id text,
  -- Stored without "https://doi.org/" and in lower case, so the same DOI always matches.
  doi text check (doi = lower(doi) and doi like '10.%'),
  -- Without a version: "1512.03385", not "1512.03385v1".
  arxiv_id text check (arxiv_id !~ 'v[0-9]+$'),
  title text not null check (char_length(title) between 1 and 1000),
  authors text[] not null default '{}',
  year integer check (year between 1000 and 3000),
  venue text,
  type text,
  abstract text,
  tags text[] not null default '{}',
  -- How it was added: search, id (DOI or arXiv), bibtex or pdf.
  source text not null check (source in ('search', 'id', 'bibtex', 'pdf')),
  created_at timestamptz not null default now()
);
create index papers_project_id on public.papers (project_id);
-- The same paper cannot be added twice to one project.
create unique index papers_unique_openalex on public.papers (project_id, openalex_id)
  where openalex_id is not null;
create unique index papers_unique_doi on public.papers (project_id, doi) where doi is not null;
create unique index papers_unique_arxiv on public.papers (project_id, arxiv_id)
  where arxiv_id is not null;

create table public.paper_files (
  id uuid primary key default gen_random_uuid(),
  paper_id uuid not null unique references public.papers (id) on delete cascade,
  storage_path text not null unique,
  -- The file's fingerprint. Phase 3 uses it to avoid processing a PDF twice.
  sha256 text not null check (sha256 ~ '^[0-9a-f]{64}$'),
  size_bytes bigint not null check (size_bytes > 0),
  created_at timestamptz not null default now()
);

create table public.notes (
  id uuid primary key default gen_random_uuid(),
  project_id uuid not null references public.projects (id) on delete cascade,
  title text not null default '' check (char_length(title) <= 200),
  body text not null default '' check (char_length(body) <= 100000),
  tags text[] not null default '{}',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index notes_project_id on public.notes (project_id);

-- OpenAlex answers, so the same request is not paid for twice.
create table public.openalex_cache (
  request text primary key,
  response jsonb not null,
  fetched_at timestamptz not null default now()
);

create function public.set_updated_at() returns trigger
language plpgsql set search_path = '' as $$
begin
  new.updated_at := now();
  return new;
end;
$$;

create trigger projects_updated_at before update on public.projects
  for each row execute function public.set_updated_at();
create trigger notes_updated_at before update on public.notes
  for each row execute function public.set_updated_at();

alter table public.projects enable row level security;
alter table public.papers enable row level security;
alter table public.paper_files enable row level security;
alter table public.notes enable row level security;
alter table public.openalex_cache enable row level security;

revoke all on all tables in schema public from anon, authenticated;
revoke all on all functions in schema public from anon, authenticated, public;
alter default privileges in schema public revoke all on tables from anon, authenticated;
alter default privileges in schema public revoke all on functions from anon, authenticated, public;
