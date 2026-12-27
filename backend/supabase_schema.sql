-- ApplyPilot AI — Supabase PostgreSQL Schema & Private Storage Setup
-- Run this in Supabase SQL Editor when switching from local SQLite to Supabase.

create extension if not exists "pgcrypto";

create table if not exists resumes (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references auth.users(id) on delete cascade,
    filename text not null,
    file_ext text not null,
    file_size integer not null,
    sha256 text not null,
    storage_path text not null,
    version_label text not null default 'v1',
    is_active boolean not null default false,
    raw_text text,
    extraction_status text not null default 'uploaded',
    extraction_json jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists idx_resumes_user_active on resumes (user_id, is_active);

create table if not exists profiles (
    id uuid primary key default gen_random_uuid(),
    user_id uuid unique references auth.users(id) on delete cascade,
    active_resume_id uuid references resumes(id) on delete set null,
    is_verified boolean not null default false,
    verified_at timestamptz,
    profile_json jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists custom_answers (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references auth.users(id) on delete cascade,
    question_key text not null,
    question_text text not null,
    answer_text text not null,
    category text not null default 'custom',
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (user_id, question_key)
);

create table if not exists applications (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references auth.users(id) on delete cascade,
    resume_id uuid references resumes(id) on delete set null,
    job_title text,
    company text,
    job_url text not null,
    platform text not null default 'generic',
    status text not null default 'draft_autofilled',
    fields_total integer not null default 0,
    fields_filled integer not null default 0,
    fields_missing integer not null default 0,
    answers_json jsonb not null default '{}'::jsonb,
    notes text,
    applied_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

-- Enable Row Level Security (RLS)
alter table resumes enable row level security;
alter table profiles enable row level security;
alter table custom_answers enable row level security;
alter table applications enable row level security;

create policy "Users manage own resumes" on resumes
    for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "Users manage own profile" on profiles
    for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "Users manage own custom answers" on custom_answers
    for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "Users manage own applications" on applications
    for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

-- Private Storage bucket for resume files
insert into storage.buckets (id, name, public)
values ('resumes', 'resumes', false)
on conflict (id) do nothing;

create policy "Users upload own resume files" on storage.objects
    for insert to authenticated
    with check (bucket_id = 'resumes' and (storage.foldername(name))[1] = auth.uid()::text);

create policy "Users read own resume files" on storage.objects
    for select to authenticated
    using (bucket_id = 'resumes' and (storage.foldername(name))[1] = auth.uid()::text);
