-- Phase 3: evidence-linked extraction. See docs/PLAN.md.

-- A new step between reading and ready.
alter table public.papers drop constraint papers_status_check;
alter table public.papers add constraint papers_status_check
  check (status in ('none', 'queued', 'fetching', 'reading', 'extracting', 'ready', 'failed'));

alter table public.papers
  -- What happened to extraction, shown under the status:
  --   none        not tried yet
  --   private     not a public paper, so it isn't sent to the free AI service
  --   over_quota  the owner's monthly limit is used up
  --   mismatch    the uploaded PDF may not be this paper; waits for the user to confirm
  --   waiting     the AI service is busy or its daily limit is reached; tried again later
  --   done, failed
  add column extraction text not null default 'none'
    check (extraction in
      ('none', 'private', 'over_quota', 'mismatch', 'waiting', 'done', 'failed')),
  add column extraction_reason text check (char_length(extraction_reason) <= 500),
  -- The user said "yes, this PDF is this paper" after a mismatch warning.
  add column pdf_confirmed boolean not null default false;

-- One AI call per file, prompt and model: the cache. A failed call is kept too, because
-- it counts towards the AI service's daily limit.
create table public.extractions (
  id uuid primary key default gen_random_uuid(),
  sha256 text not null check (sha256 ~ '^[0-9a-f]{64}$'),
  prompt_version text not null,
  model text not null,
  -- The AI's answer, unchecked. Null when the call failed.
  answer jsonb,
  error text check (char_length(error) <= 2000),
  input_tokens integer not null default 0 check (input_tokens >= 0),
  output_tokens integer not null default 0 check (output_tokens >= 0),
  created_at timestamptz not null default now()
);
-- Only one successful answer per file, prompt and model.
create unique index extractions_cache on public.extractions (sha256, prompt_version, model)
  where answer is not null;
create index extractions_created on public.extractions (created_at);

-- What is shown for a paper: one row per item of a field.
create table public.extracted_items (
  id uuid primary key default gen_random_uuid(),
  paper_id uuid not null references public.papers (id) on delete cascade,
  field text not null check (field in ('research_problem', 'method', 'models', 'datasets',
                                       'metrics', 'findings', 'limitations', 'future_work')),
  position integer not null default 0,
  value text not null check (char_length(value) between 1 and 1000),
  quote text check (char_length(quote) <= 2000),
  page integer check (page > 0),
  section text check (char_length(section) <= 300),
  -- Our code decides this, never the AI:
  --   verified        the quote is on that page
  --   found_in_table  a name printed on that page, without a full sentence
  --   unverified      not found: shown muted with a warning
  evidence text not null check (evidence in ('verified', 'found_in_table', 'unverified')),
  -- Where the quote is in its page's text (characters), for the highlight.
  quote_start integer check (quote_start >= 0),
  quote_end integer check (quote_end >= quote_start),
  -- 'ai', or 'user' for an item the user added or edited.
  origin text not null check (origin in ('ai', 'user')),
  -- What the AI first said. Kept when the user edits or hides an item, so re-processing
  -- doesn't bring the AI's version back.
  ai_value text check (char_length(ai_value) <= 1000),
  hidden boolean not null default false,
  extraction_id uuid references public.extractions (id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index extracted_items_paper on public.extracted_items (paper_id, field, position);

-- Papers extracted per user and month, for the monthly limit, and tokens used.
create table public.llm_usage (
  user_id uuid not null references auth.users (id) on delete cascade,
  month date not null check (extract(day from month) = 1),
  papers integer not null default 0 check (papers >= 0),
  input_tokens bigint not null default 0 check (input_tokens >= 0),
  output_tokens bigint not null default 0 check (output_tokens >= 0),
  primary key (user_id, month)
);

-- Only our API and worker read and write these; they check ownership themselves.
alter table public.extractions enable row level security;
alter table public.extracted_items enable row level security;
alter table public.llm_usage enable row level security;
revoke all on public.extractions, public.extracted_items, public.llm_usage
  from anon, authenticated;
