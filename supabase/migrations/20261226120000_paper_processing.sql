-- Phase 2: papers are read in the background. See docs/PLAN.md.

-- The job queue (Supabase Queues). pgmq claims jobs with FOR UPDATE SKIP LOCKED and
-- hides a taken job for a while: if the worker stops, the job comes back by itself.
create extension if not exists pgmq;
select pgmq.create('papers');

-- Only our API and worker use the queue. They connect as the database owner.
revoke all on schema pgmq from anon, authenticated;
revoke all on all tables in schema pgmq from anon, authenticated;
revoke all on all sequences in schema pgmq from anon, authenticated;
revoke all on all functions in schema pgmq from anon, authenticated;

-- Where each paper is in the pipeline, shown in the Papers table.
alter table public.papers
  add column status text not null default 'none'
    check (status in ('none', 'queued', 'fetching', 'reading', 'ready', 'failed')),
  -- Why it failed or found no PDF, in words for the user.
  add column status_reason text check (char_length(status_reason) <= 500),
  add column status_changed_at timestamptz not null default now(),
  -- OpenAlex's open-access copies, saved when the paper is added (filled from Task 4).
  add column oa_locations jsonb not null default '[]';

-- A PDF is either uploaded (kept in storage) or a free copy we read but don't keep.
alter table public.paper_files
  alter column storage_path drop not null,
  add column source_url text,
  add column origin text not null default 'upload' check (origin in ('upload', 'open_access')),
  add constraint paper_files_location check (
    (origin = 'upload' and storage_path is not null)
    or (origin = 'open_access' and source_url is not null)
  );

-- What the worker read from a PDF, stored once per file (by its fingerprint).
create table public.paper_texts (
  sha256 text primary key check (sha256 ~ '^[0-9a-f]{64}$'),
  page_count integer not null check (page_count > 0),
  -- Per page: its text, width and height.
  pages jsonb not null,
  -- Per line: page, position on the page and where its text is in the page's text.
  lines jsonb not null,
  -- Headings found: name, page and position. Empty when unsure.
  sections jsonb not null default '[]',
  parser_version text not null,
  created_at timestamptz not null default now()
);

-- The worker writes here every 30 seconds, so the website can say whether it is on.
create table public.worker_heartbeat (
  id smallint primary key default 1 check (id = 1),
  last_seen timestamptz not null
);

alter table public.paper_texts enable row level security;
alter table public.worker_heartbeat enable row level security;
revoke all on public.paper_texts, public.worker_heartbeat from anon, authenticated;
