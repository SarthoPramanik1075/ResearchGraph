-- Phase 6: one project can be the public demo, readable without an account through the
-- API's /demo routes (read-only). Set by hand by the developer, never through the API:
--   update projects set is_demo = true where id = '...';
alter table projects add column is_demo boolean not null default false;

-- At most one demo project.
create unique index projects_one_demo on projects (is_demo) where is_demo;
