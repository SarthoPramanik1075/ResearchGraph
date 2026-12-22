-- The parts of Supabase that our migrations expect. Only for the test database.
create schema if not exists auth;
create table if not exists auth.users (id uuid primary key, email text);
do $$ begin
  create role anon nologin;
  create role authenticated nologin;
exception when duplicate_object then null;
end $$;
grant usage on schema public to anon, authenticated;
create schema if not exists storage;
create table if not exists storage.buckets (
  id text primary key,
  name text not null,
  public boolean default false,
  file_size_limit bigint,
  allowed_mime_types text[]
);
