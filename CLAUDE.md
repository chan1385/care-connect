# Support Mate

- `backend/`: FastAPI + psycopg. Run `uv run ruff check . && uv run ruff format --check . && uv run pytest` before committing.
- `frontend/`: React + Vite. Run `npm run lint && npm test && npm run build` before committing.
- Every API route must check access with `backend/app/permissions.py`; add a test for any new rule.
- Schema changes go in a new file under `supabase/migrations/`; keep RLS enabled on new tables.
- Never send participant names or NDIS numbers to the Claude API.
