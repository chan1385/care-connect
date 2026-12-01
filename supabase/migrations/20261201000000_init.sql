-- Support Mate schema.
--
-- The React app uses Supabase only for sign-in. All data access goes through the
-- FastAPI backend, which enforces care-team access rules. Row Level Security is
-- enabled on every table with no policies, so the public Supabase API (anon and
-- authenticated keys) can't read or write any of this data directly.

create type public.user_role as enum (
  'PENDING', 'ADMIN', 'COORDINATOR', 'THERAPIST', 'SUPPORT_WORKER', 'PARTICIPANT', 'CARER'
);
create type public.care_team_role as enum ('COORDINATOR', 'THERAPIST', 'SUPPORT_WORKER', 'CARER');
create type public.session_kind as enum ('THERAPY', 'SUPPORT');
create type public.session_status as enum ('SCHEDULED', 'COMPLETED', 'CANCELLED', 'NO_SHOW');
create type public.note_status as enum ('DRAFT', 'FINAL');

-- One profile per Supabase auth user. New sign-ups start as PENDING with no access
-- until an admin assigns a role; the role is never taken from sign-up metadata.
create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  email text not null,
  full_name text not null default '',
  role public.user_role not null default 'PENDING',
  phone text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.participants (
  id uuid primary key default gen_random_uuid(),
  full_name text not null,
  ndis_number text unique,
  date_of_birth date,
  notes text,
  -- Set when the participant has their own login.
  account_id uuid unique references public.profiles (id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- Access to a participant's sessions, notes and (later) NDIS plan comes from here.
create table public.care_team_members (
  id uuid primary key default gen_random_uuid(),
  participant_id uuid not null references public.participants (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  role public.care_team_role not null,
  created_at timestamptz not null default now(),
  unique (participant_id, user_id, role)
);
create index on public.care_team_members (user_id);

-- A rostered session between a participant and a therapist or support worker.
create table public.sessions (
  id uuid primary key default gen_random_uuid(),
  participant_id uuid not null references public.participants (id) on delete cascade,
  provider_id uuid not null references public.profiles (id),
  created_by uuid not null references public.profiles (id),
  kind public.session_kind not null,
  title text not null check (char_length(title) between 1 and 120),
  starts_at timestamptz not null,
  ends_at timestamptz not null,
  location text,
  status public.session_status not null default 'SCHEDULED',
  -- Minutes before starts_at to send reminders (used by the reminders feature later).
  reminder_minutes_before integer not null default 30 check (reminder_minutes_before >= 0),
  -- Shared by all sessions created together as a weekly series.
  series_id uuid,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  check (ends_at > starts_at)
);
create index on public.sessions (participant_id, starts_at);
create index on public.sessions (provider_id, starts_at);

create table public.session_notes (
  id uuid primary key default gen_random_uuid(),
  session_id uuid not null references public.sessions (id) on delete cascade,
  author_id uuid not null references public.profiles (id),
  transcript text not null default '',
  summary text not null default '',
  goals text not null default '',
  activities text not null default '',
  observations text not null default '',
  next_steps text not null default '',
  ai_generated boolean not null default false,
  ai_model text,
  status public.note_status not null default 'DRAFT',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index on public.session_notes (session_id);

-- ---- Modelled now, built later -------------------------------------------

-- Per-user default for session reminders.
create table public.reminder_preferences (
  user_id uuid primary key references public.profiles (id) on delete cascade,
  minutes_before integer not null default 30,
  email_enabled boolean not null default true,
  push_enabled boolean not null default false,
  sms_enabled boolean not null default false
);

create table public.reminders (
  id uuid primary key default gen_random_uuid(),
  session_id uuid not null references public.sessions (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  channel text not null check (channel in ('email', 'push', 'sms')),
  send_at timestamptz not null,
  sent_at timestamptz,
  unique (session_id, user_id, channel)
);
create index on public.reminders (send_at) where sent_at is null;

-- NDIS plan details, visible to the participant, their carers and coordinator.
create table public.ndis_plans (
  id uuid primary key default gen_random_uuid(),
  participant_id uuid not null references public.participants (id) on delete cascade,
  plan_number text,
  start_date date not null,
  end_date date not null,
  management_type text check (management_type in ('NDIA', 'PLAN', 'SELF')),
  -- [{ "category": "...", "budget": 0, "spent": 0 }]
  support_budgets jsonb not null default '[]',
  goals text not null default '',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index on public.ndis_plans (participant_id);

-- Who viewed or changed sensitive records.
create table public.audit_logs (
  id bigint generated always as identity primary key,
  user_id uuid references public.profiles (id) on delete set null,
  action text not null,
  entity_type text not null,
  entity_id uuid not null,
  created_at timestamptz not null default now()
);
create index on public.audit_logs (entity_type, entity_id);

-- ---- Triggers ---------------------------------------------------------------

create function public.set_updated_at() returns trigger
language plpgsql as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

create trigger profiles_updated_at before update on public.profiles
  for each row execute function public.set_updated_at();
create trigger participants_updated_at before update on public.participants
  for each row execute function public.set_updated_at();
create trigger sessions_updated_at before update on public.sessions
  for each row execute function public.set_updated_at();
create trigger session_notes_updated_at before update on public.session_notes
  for each row execute function public.set_updated_at();
create trigger ndis_plans_updated_at before update on public.ndis_plans
  for each row execute function public.set_updated_at();

-- Create a PENDING profile whenever someone signs up.
create function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  insert into public.profiles (id, email, full_name)
  values (new.id, coalesce(new.email, ''), coalesce(new.raw_user_meta_data ->> 'full_name', ''));
  return new;
end;
$$;

create trigger on_auth_user_created after insert on auth.users
  for each row execute function public.handle_new_user();

-- ---- Lock down the public API ----------------------------------------------

alter table public.profiles enable row level security;
alter table public.participants enable row level security;
alter table public.care_team_members enable row level security;
alter table public.sessions enable row level security;
alter table public.session_notes enable row level security;
alter table public.reminder_preferences enable row level security;
alter table public.reminders enable row level security;
alter table public.ndis_plans enable row level security;
alter table public.audit_logs enable row level security;
