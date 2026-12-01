import { useState } from "react";
import { Link, useSearchParams } from "react-router";
import { useMe } from "../auth";
import { ErrorText, KindBadge, StatusBadge } from "../components/badges";
import { addDays, formatDay, formatTime, parseDateParam, startOfWeek, toDateParam } from "../lib/dates";
import type { Person, Session } from "../lib/types";
import { useApi } from "../lib/use-api";

export function RosterPage() {
  const me = useMe();
  const [params, setParams] = useSearchParams();
  const [now] = useState(() => new Date());
  const weekStart = startOfWeek(parseDateParam(params.get("week")) ?? now);
  const participantId = params.get("participant") ?? "";
  const providerId = params.get("provider") ?? "";

  const query = new URLSearchParams({
    start: weekStart.toISOString(),
    end: addDays(weekStart, 7).toISOString(),
    ...(participantId ? { participant_id: participantId } : {}),
    ...(providerId ? { provider_id: providerId } : {}),
  });
  const sessions = useApi<Session[]>(`/api/sessions?${query}`);
  const participants = useApi<Person[]>("/api/participants");
  const providers = useApi<Person[]>("/api/providers");

  const days = Array.from({ length: 7 }, (_, i) => addDays(weekStart, i));
  const byDay = new Map(days.map((d) => [toDateParam(d), [] as Session[]]));
  for (const s of sessions.data ?? []) byDay.get(toDateParam(new Date(s.starts_at)))?.push(s);
  const today = toDateParam(now);

  const update = (changes: Record<string, string>) => {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(changes)) {
      if (v) next.set(k, v);
      else next.delete(k);
    }
    setParams(next);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold">Roster</h1>
        <div className="flex items-center gap-1">
          <button onClick={() => update({ week: toDateParam(addDays(weekStart, -7)) })} className="btn-secondary px-3 py-1" aria-label="Previous week">←</button>
          <button onClick={() => update({ week: "" })} className="btn-secondary px-3 py-1">This week</button>
          <button onClick={() => update({ week: toDateParam(addDays(weekStart, 7)) })} className="btn-secondary px-3 py-1" aria-label="Next week">→</button>
        </div>
        <span className="text-sm text-slate-600">
          {formatDay(weekStart)} – {formatDay(addDays(weekStart, 6))}
        </span>
        {me.can_schedule && <Link to="/sessions/new" className="btn-primary ml-auto">Schedule a session</Link>}
      </div>

      <div className="flex flex-wrap items-end gap-3">
        <div>
          <label htmlFor="participant" className="label">Participant</label>
          <select id="participant" value={participantId} onChange={(e) => update({ participant: e.target.value })} className="input">
            <option value="">All participants</option>
            {participants.data?.map((p) => <option key={p.id} value={p.id}>{p.full_name}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="provider" className="label">Therapist or support worker</label>
          <select id="provider" value={providerId} onChange={(e) => update({ provider: e.target.value })} className="input">
            <option value="">Everyone</option>
            {providers.data?.map((p) => <option key={p.id} value={p.id}>{p.full_name}</option>)}
          </select>
        </div>
      </div>

      <ErrorText>{sessions.error}</ErrorText>

      <div className="grid gap-3 md:grid-cols-7">
        {days.map((d) => {
          const key = toDateParam(d);
          const list = byDay.get(key) ?? [];
          const isToday = key === today;
          return (
            <section key={key} className={`rounded-lg border bg-white p-2 ${isToday ? "border-brand-600" : "border-slate-200"}`}>
              <h2 className={`mb-2 text-xs font-semibold tracking-wide uppercase ${isToday ? "text-brand-700" : "text-slate-500"}`}>
                {formatDay(d)}
              </h2>
              {list.length === 0 ? (
                <p className="text-xs text-slate-400">{sessions.data ? "No sessions" : "…"}</p>
              ) : (
                <ul className="space-y-2">
                  {list.map((s) => (
                    <li key={s.id}>
                      <Link to={`/sessions/${s.id}`} className="block rounded-md border border-slate-100 p-2 text-xs hover:border-brand-600">
                        <div className="font-medium text-slate-900">
                          {formatTime(new Date(s.starts_at))}–{formatTime(new Date(s.ends_at))}
                        </div>
                        <div className="mt-0.5 text-slate-800">{s.title}</div>
                        <div className="text-slate-600">{s.participant_name}</div>
                        <div className="text-slate-500">{s.provider_name}</div>
                        <div className="mt-1 flex flex-wrap gap-1">
                          <KindBadge kind={s.kind} />
                          <StatusBadge status={s.status} />
                          {s.note_count > 0 && <span className="text-slate-500">📝 {s.note_count}</span>}
                        </div>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          );
        })}
      </div>
    </div>
  );
}
