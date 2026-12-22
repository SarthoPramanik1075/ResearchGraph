-- Task 8: PDF files.

-- The same PDF in two projects of one user is stored once, so several papers may
-- point to the same file in storage.
alter table public.paper_files drop constraint paper_files_storage_path_key;
create index paper_files_storage_path on public.paper_files (storage_path);

-- A private bucket for PDFs: no public links, and nothing without the secret key,
-- because storage.objects has no policies for anon or authenticated users.
-- Storage itself also refuses files over 20 MB and files that aren't PDFs.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('papers', 'papers', false, 20971520, array['application/pdf'])
on conflict (id) do nothing;
