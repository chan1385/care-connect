-- Demo data for local development (`supabase db reset`). Every account's password is "password123".
-- Do not run this against a production project.

create extension if not exists pgcrypto with schema extensions;

do $$
declare
  admin_id uuid := '00000000-0000-4000-8000-000000000001';
  coord_id uuid := '00000000-0000-4000-8000-000000000002';
  ther_id uuid := '00000000-0000-4000-8000-000000000003';
  speech_id uuid := '00000000-0000-4000-8000-000000000004';
  worker_id uuid := '00000000-0000-4000-8000-000000000005';
  sam_user uuid := '00000000-0000-4000-8000-000000000006';
  carer_id uuid := '00000000-0000-4000-8000-000000000007';
  sam uuid := '10000000-0000-4000-8000-000000000001';
  jordan uuid := '10000000-0000-4000-8000-000000000002';
  monday timestamptz := date_trunc('week', now() at time zone 'Australia/Sydney') at time zone 'Australia/Sydney';
  first_session uuid;
  u record;
begin
  for u in
    select * from (values
      (admin_id, 'admin@example.com', 'Alex Admin', 'ADMIN'),
      (coord_id, 'coordinator@example.com', 'Priya Coordinator', 'COORDINATOR'),
      (ther_id, 'therapist@example.com', 'Tom Therapist', 'THERAPIST'),
      (speech_id, 'speech@example.com', 'Mei Speech Pathologist', 'THERAPIST'),
      (worker_id, 'worker@example.com', 'Wes Support Worker', 'SUPPORT_WORKER'),
      (sam_user, 'participant@example.com', 'Sam Participant', 'PARTICIPANT'),
      (carer_id, 'carer@example.com', 'Chris Carer', 'CARER')
    ) as t(id, email, name, role)
  loop
    insert into auth.users (
      instance_id, id, aud, role, email, encrypted_password, email_confirmed_at,
      raw_app_meta_data, raw_user_meta_data, created_at, updated_at,
      confirmation_token, recovery_token, email_change, email_change_token_new
    ) values (
      '00000000-0000-0000-0000-000000000000', u.id, 'authenticated', 'authenticated', u.email,
      extensions.crypt('password123', extensions.gen_salt('bf')), now(),
      '{"provider":"email","providers":["email"]}', jsonb_build_object('full_name', u.name), now(), now(),
      '', '', '', ''
    );
    insert into auth.identities (id, user_id, provider_id, identity_data, provider, last_sign_in_at, created_at, updated_at)
    values (gen_random_uuid(), u.id, u.id::text, jsonb_build_object('sub', u.id::text, 'email', u.email), 'email', now(), now(), now());
    -- The sign-up trigger created a PENDING profile; give it the demo role.
    update public.profiles set role = u.role::public.user_role, full_name = u.name where id = u.id;
  end loop;

  insert into public.participants (id, full_name, ndis_number, account_id) values
    (sam, 'Sam Participant', '430000001', sam_user),
    (jordan, 'Jordan Lee', '430000002', null);

  insert into public.care_team_members (participant_id, user_id, role) values
    (sam, coord_id, 'COORDINATOR'), (sam, ther_id, 'THERAPIST'), (sam, worker_id, 'SUPPORT_WORKER'), (sam, carer_id, 'CARER'),
    (jordan, coord_id, 'COORDINATOR'), (jordan, speech_id, 'THERAPIST'), (jordan, worker_id, 'SUPPORT_WORKER');

  insert into public.sessions (id, participant_id, provider_id, created_by, kind, title, starts_at, ends_at, location, status)
  values (gen_random_uuid(), sam, ther_id, coord_id, 'THERAPY', 'Occupational therapy',
          monday - interval '7 days' + interval '10 hours', monday - interval '7 days' + interval '11 hours', 'Clinic', 'COMPLETED')
  returning id into first_session;

  insert into public.sessions (participant_id, provider_id, created_by, kind, title, starts_at, ends_at, location) values
    (sam, worker_id, coord_id, 'SUPPORT', 'Community access', monday - interval '3 days' + interval '9 hours', monday - interval '3 days' + interval '12 hours', 'Home'),
    (sam, ther_id, coord_id, 'THERAPY', 'Occupational therapy', monday + interval '10 hours', monday + interval '11 hours', 'Clinic'),
    (jordan, speech_id, coord_id, 'THERAPY', 'Speech therapy', monday + interval '1 day 14 hours', monday + interval '1 day 14 hours 45 minutes', 'Clinic'),
    (sam, worker_id, coord_id, 'SUPPORT', 'Community access', monday + interval '2 days 9 hours', monday + interval '2 days 12 hours', 'Home'),
    (jordan, worker_id, coord_id, 'SUPPORT', 'Shopping and meal prep', monday + interval '3 days 13 hours', monday + interval '3 days 15 hours', 'Home'),
    (sam, ther_id, coord_id, 'THERAPY', 'Occupational therapy', monday + interval '7 days 10 hours', monday + interval '7 days 11 hours', 'Clinic'),
    (jordan, speech_id, coord_id, 'THERAPY', 'Speech therapy', monday + interval '8 days 14 hours', monday + interval '8 days 14 hours 45 minutes', 'Clinic');

  insert into public.session_notes (session_id, author_id, transcript, summary, goals, activities, observations, next_steps, ai_generated, ai_model, status)
  values (first_session, ther_id,
    'Worked on morning routine and fine motor tasks. Sam buttoned shirt with minimal prompting.',
    'Focused on the morning routine and fine motor skills. The participant was engaged and made good progress with dressing.',
    E'- Independence with morning routine\n- Fine motor control',
    E'- Practised buttoning a shirt\n- Pegboard activity',
    'Buttoned a shirt with minimal prompting for the first time.',
    '- Practise shoelaces at home with carer support',
    true, 'claude-opus-5-5', 'FINAL');

  insert into public.reminder_preferences (user_id)
    select id from public.profiles where role <> 'ADMIN';

  insert into public.ndis_plans (participant_id, plan_number, start_date, end_date, management_type, support_budgets, goals)
  values (sam, 'PLAN-0001', (now() - interval '90 days')::date, (now() + interval '275 days')::date, 'PLAN',
    '[{"category":"Core supports","budget":42000,"spent":9800},{"category":"Capacity building","budget":18000,"spent":4200}]',
    'Build independence with daily living tasks.');
end $$;
