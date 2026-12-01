# Support Mate

Rostering and session notes for NDIS care teams: support coordinators, therapists, support workers, participants and carers.

This first slice covers:

- **Roster.** Schedule therapy and support sessions (one-off or weekly), view them by week, and filter by participant or provider. Double-booking a provider is blocked. Sessions can be marked completed, no-show or cancelled.
- **Session notes with AI.** Dictate or type what happened, and Claude drafts a structured note (summary, goals, activities, observations, next steps). The author reviews and edits every section, then saves it as a draft or shares it with the care team. Without an Anthropic API key, the transcript is kept as the note so the app still works.
- **Role-based access.** Everyone sees only the participants they support. Drafts stay with the author, the session's provider and the coordinator. Shared notes are also visible to the participant and their carers. Note creation, edits and views go to an audit log.

Modelled in the database but not built yet: session reminders (`sessions.reminder_minutes_before`, `reminder_preferences`, `reminders`, default 30 minutes) and NDIS plan details (`ndis_plans`).

## How it fits together

```
frontend/   React + TypeScript (Vite, Tailwind). Signs in with Supabase Auth, calls the API.
backend/    FastAPI (Python). Verifies the Supabase token, checks access, reads and writes Postgres, calls Claude.
supabase/   Database schema (migrations) and demo seed data.
```

Supabase provides sign-in and the Postgres database. The browser never reads participant data from Supabase directly: Row Level Security is on for every table with no policies, so only the FastAPI backend (using the database connection string) can reach the data, and it applies the care-team rules in `backend/app/permissions.py`.

## Run it locally

You need Node 22+, Python 3.12+ with [uv](https://docs.astral.sh/uv/), Docker, and the [Supabase CLI](https://supabase.com/docs/guides/local-development) (`npx supabase` works).

```bash
# 1. Database and auth (applies the migration and loads demo data)
npx supabase start
npx supabase db reset

# 2. API on http://127.0.0.1:8000
cd backend
cp .env.example .env        # add ANTHROPIC_API_KEY to turn on AI drafting
uv sync
uv run uvicorn app.main:app --reload

# 3. Web app on http://127.0.0.1:5173
cd ../frontend
cp .env.example .env        # paste the publishable (anon) key that `supabase start` printed
npm install
npm run dev
```

Demo accounts all use the password `password123`:

| Email | Role |
| --- | --- |
| coordinator@example.com | Support coordinator for Sam and Jordan |
| therapist@example.com | Occupational therapist for Sam |
| speech@example.com | Speech pathologist for Jordan |
| worker@example.com | Support worker for Sam and Jordan |
| participant@example.com | Sam, an NDIS participant |
| carer@example.com | Sam's carer |
| admin@example.com | Admin (sees everything) |

New sign-ups get a `PENDING` role with no access until an admin sets their role in `profiles` (an admin screen is a later step).

## Using a hosted Supabase project

1. Create a project (choose the Sydney region for Australian data).
2. Push the schema: `npx supabase link --project-ref <ref>` then `npx supabase db push`. Don't run `seed.sql` against a real project.
3. Backend `.env`: `DATABASE_URL` from Project settings > Database, `SUPABASE_URL` from Project settings > API.
4. Frontend `.env`: `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY`, and `VITE_API_URL` pointing at the deployed API. Add the frontend's URL to the API's `CORS_ORIGINS`.

## Tests

```bash
cd backend && uv run pytest        # needs an empty Postgres database, see below
cd frontend && npm test
```

Backend tests run the real migration and seed against a throwaway database (they stub Supabase's `auth` schema). By default they use `postgresql://postgres:postgres@127.0.0.1:5432/support_mate_test`; set `TEST_DATABASE_URL` to change it. The database is wiped on each run. CI runs both suites on every push.

## Privacy notes

This app handles health and disability information.

- Access is granted through a participant's care team and checked on the server for every request. Records you can't access return "not found".
- Only the transcript and the session type and title go to Claude. Participant names and NDIS numbers are not sent, and the prompt tells Claude not to invent details.
- Browser dictation uses the browser's own speech service (in Chrome this sends audio to Google). For production, consider a speech-to-text service covered by your data agreements.
- Before real use you'll want: invitations and an admin screen for roles, MFA, hosting in Australia, and a review against the NDIS Practice Standards and the Privacy Act.
