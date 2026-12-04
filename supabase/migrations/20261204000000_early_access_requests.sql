-- ProspectOS: early access requests captured from the marketing website.
-- Written by the website's server route using the service role key.
-- Row Level Security is enabled with no anon/authenticated policies, so the
-- public browser client cannot read or write this table.

create table if not exists public.early_access_requests (
  id            uuid primary key default gen_random_uuid(),
  created_at    timestamptz not null default now(),
  full_name     text not null check (char_length(full_name) between 1 and 120),
  work_email    text not null unique check (char_length(work_email) between 5 and 254 and work_email = lower(work_email)),
  company       text check (company is null or char_length(company) <= 160),
  website       text check (website is null or char_length(website) <= 300),
  role_title    text check (role_title is null or char_length(role_title) <= 120),
  message       text check (message is null or char_length(message) <= 1000),
  consent       boolean not null check (consent = true),
  source_path   text not null default '/early-access' check (char_length(source_path) <= 200),
  status        text not null default 'new' check (status in ('new', 'contacted', 'invited', 'declined'))
);

alter table public.early_access_requests enable row level security;

comment on table public.early_access_requests is
  'Early access sign-ups from prospect.rayneops.dev. Service role access only.';
