import { useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router";
import { useMe } from "../auth";
import { ErrorText, Loading } from "../components/badges";
import { api } from "../lib/api";
import { addDays, browserTimeZone, parseDateTimeLocal, toDateParam } from "../lib/dates";
import type { Person } from "../lib/types";
import { useApi } from "../lib/use-api";

const DURATIONS = [30, 45, 60, 90, 120, 180, 240, 480];
const REMINDERS = [0, 15, 30, 60, 120, 1440];
const reminderLabel = (m: number) =>
  m === 0 ? "No reminder" : m < 60 ? `${m} min before` : m === 1440 ? "1 day before" : `${m / 60} hr before`;

export function NewSessionPage() {
  const me = useMe();
  const navigate = useNavigate();
  const participants = useApi<Person[]>("/api/participants?scope=schedulable");
  const providers = useApi<Person[]>("/api/providers");
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [defaultStart] = useState(() => `${toDateParam(addDays(new Date(), 1))}T09:00`);

  if (!me.can_schedule) return <Navigate to="/roster" replace />;
  const isProvider = me.role === "THERAPIST" || me.role === "SUPPORT_WORKER";
  // Therapists and support workers can only roster themselves.
  const providerOptions = isProvider ? [{ id: me.id, full_name: me.full_name, role: me.role }] : (providers.data ?? []);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const startsAt = parseDateTimeLocal(String(f.get("starts_at")));
    if (!startsAt) return setError("Choose a start time.");
    setPending(true);
    setError(null);
    try {
      const repeatWeeks = Number(f.get("repeat_weeks"));
      const { ids } = await api<{ ids: string[] }>("/api/sessions", {
        method: "POST",
        body: {
          title: f.get("title"),
          participant_id: f.get("participant_id"),
          provider_id: f.get("provider_id"),
          kind: f.get("kind"),
          location: f.get("location") || null,
          starts_at: startsAt.toISOString(),
          duration_minutes: Number(f.get("duration_minutes")),
          repeat_weeks: repeatWeeks,
          reminder_minutes_before: Number(f.get("reminder_minutes_before")),
          time_zone: browserTimeZone(),
        },
      });
      navigate(ids.length === 1 ? `/sessions/${ids[0]}` : `/roster?week=${toDateParam(startsAt)}`);
    } catch (err) {
      setError((err as Error).message);
      setPending(false);
    }
  }

  if (!participants.data || (!isProvider && !providers.data)) return <Loading />;

  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="mb-5 text-2xl font-semibold">Schedule a session</h1>
      <form onSubmit={onSubmit} className="card grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <label htmlFor="title" className="label">Title</label>
          <input id="title" name="title" required maxLength={120} placeholder="e.g. Occupational therapy" className="input" />
        </div>
        <div>
          <label htmlFor="participant_id" className="label">Participant</label>
          <select id="participant_id" name="participant_id" required defaultValue="" className="input">
            <option value="" disabled>Choose…</option>
            {participants.data.map((p) => <option key={p.id} value={p.id}>{p.full_name}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="provider_id" className="label">Run by</label>
          <select id="provider_id" name="provider_id" required defaultValue={isProvider ? me.id : ""} className="input">
            <option value="" disabled>Choose…</option>
            {providerOptions.map((p) => (
              <option key={p.id} value={p.id}>
                {p.full_name} ({p.role === "THERAPIST" ? "therapist" : "support worker"})
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="kind" className="label">Type</label>
          <select id="kind" name="kind" defaultValue="THERAPY" className="input">
            <option value="THERAPY">Therapy</option>
            <option value="SUPPORT">Support</option>
          </select>
        </div>
        <div>
          <label htmlFor="location" className="label">Location</label>
          <input id="location" name="location" maxLength={200} placeholder="Home, clinic, telehealth…" className="input" />
        </div>
        <div>
          <label htmlFor="starts_at" className="label">Starts</label>
          <input id="starts_at" name="starts_at" type="datetime-local" required defaultValue={defaultStart} className="input" />
        </div>
        <div>
          <label htmlFor="duration_minutes" className="label">Length</label>
          <select id="duration_minutes" name="duration_minutes" defaultValue="60" className="input">
            {DURATIONS.map((m) => <option key={m} value={m}>{m < 60 ? `${m} min` : `${m / 60} hr`}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="repeat_weeks" className="label">Repeat weekly</label>
          <select id="repeat_weeks" name="repeat_weeks" defaultValue="1" className="input">
            <option value="1">Does not repeat</option>
            {[2, 4, 6, 8, 10, 12].map((n) => <option key={n} value={n}>For {n} weeks</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="reminder_minutes_before" className="label">Reminder</label>
          <select id="reminder_minutes_before" name="reminder_minutes_before" defaultValue="30" className="input">
            {REMINDERS.map((m) => <option key={m} value={m}>{reminderLabel(m)}</option>)}
          </select>
          <p className="mt-1 text-xs text-slate-500">Saved now; reminders will be sent once notifications are added.</p>
        </div>
        <div className="sm:col-span-2"><ErrorText>{error}</ErrorText></div>
        <div className="sm:col-span-2">
          <button type="submit" disabled={pending} className="btn-primary">{pending ? "Saving…" : "Save session"}</button>
        </div>
      </form>
    </div>
  );
}
