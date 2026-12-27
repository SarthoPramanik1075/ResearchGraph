-- Phase 5: entities (one per thing, not per spelling) and the project graph.
-- See docs/PLAN_PHASE5.md.

-- A model, dataset or metric in one project.
create table public.entities (
  id uuid primary key default gen_random_uuid(),
  project_id uuid not null references public.projects (id) on delete cascade,
  type text not null check (type in ('model', 'dataset', 'metric')),
  -- The name shown; one of its aliases.
  name text not null check (char_length(name) between 1 and 1000),
  created_at timestamptz not null default now()
);
create index entities_project on public.entities (project_id, type);

-- Every way a project's papers write an entity's name. Merging moves aliases, so a name
-- read again later joins the merged entity.
create table public.entity_aliases (
  id uuid primary key default gen_random_uuid(),
  entity_id uuid not null references public.entities (id) on delete cascade,
  project_id uuid not null references public.projects (id) on delete cascade,
  type text not null check (type in ('model', 'dataset', 'metric')),
  name text not null check (char_length(name) between 1 and 1000),
  -- The name without case, spaces or punctuation: "ResNet-50" and "resnet 50" are one key.
  key text not null check (char_length(key) between 1 and 1000),
  unique (project_id, type, key)
);
create index entity_aliases_entity on public.entity_aliases (entity_id);

-- A paper uses an entity: one edge per extracted item, which is the evidence.
create table public.edges (
  id uuid primary key default gen_random_uuid(),
  project_id uuid not null references public.projects (id) on delete cascade,
  paper_id uuid not null references public.papers (id) on delete cascade,
  entity_id uuid not null references public.entities (id) on delete cascade,
  evidence_id uuid not null unique references public.extracted_items (id) on delete cascade
);
create index edges_project on public.edges (project_id);
create index edges_entity on public.edges (entity_id);

-- "Not the same": two name keys the user said are different things. Kept by key, so the
-- answer stands after other merges.
create table public.merge_rejections (
  project_id uuid not null references public.projects (id) on delete cascade,
  type text not null check (type in ('model', 'dataset', 'metric')),
  key_a text not null,
  key_b text not null,
  check (key_a < key_b),
  primary key (project_id, type, key_a, key_b)
);

-- Only our API reads and writes these; it checks ownership itself.
alter table public.entities enable row level security;
alter table public.entity_aliases enable row level security;
alter table public.edges enable row level security;
alter table public.merge_rejections enable row level security;
revoke all on public.entities, public.entity_aliases, public.edges, public.merge_rejections
  from anon, authenticated;
