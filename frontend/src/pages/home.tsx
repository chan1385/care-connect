import { Link } from "react-router";
import { useMe } from "../auth";
import { ErrorText, KindBadge, Loading } from "../components/badges";
import { addDays, formatDateTime, formatTime } from "../lib/dates";
import type { Session } from "../lib/types";
import { useApi } from "../lib/use-api";
import { useState } from "react";

export function HomePage() {
  const me = useMe();
  // Fixed once per visit so the request URL doesn't change on every render.
  const [range] = useState(() => {
    const now = new Date();
    return new URLSearchParams({ start: now.toISOString(), end: addDays(now, 14).toISOString() }).toString();
  });
  const upcoming = useApi<Session[]>(`/api/sessions?${range}`);
  const needsNotes = useApi<Session[]>("/api/sessions/needing-notes");
  const scheduled = upcoming.data?.filter((s) => s.status === "SCHEDULED") ?? [];

  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Hi {me.full_name.split(" ")[0]}</h1>
        {me.can_schedule && <Link to="/sessions/new" className="btn-primary">Schedule a session</Link>}
      </div>

      {needsNotes.data && needsNotes.data.length > 0 && (
        <section className="card border-amber-200 bg-amber-50/40">
          <h2 className="mb-3 font-semibold">Sessions waiting for a note</h2>
          <ul className="divide-y divide-amber-100">
            {needsNotes.data.map((s) => (
              <li key={s.id} className="flex items-center justify-between py-2 text-sm">
                <span>
                  {formatDateTime(new Date(s.starts_at))} · {s.title} with {s.participant_name}
                </span>
                <Link to={`/sessions/${s.id}/notes/new`} className="btn-secondary py-1">Write note</Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="card">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-semibold">Coming up in the next two weeks</h2>
          <Link to="/roster" className="text-sm text-brand-700 hover:underline">Open roster</Link>
        </div>
        <ErrorText>{upcoming.error}</ErrorText>
        {!upcoming.data && !upcoming.error ? (
          <Loading />
        ) : scheduled.length === 0 ? (
          <p className="text-sm text-slate-600">Nothing scheduled.</p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {scheduled.map((s) => (
              <li key={s.id}>
                <Link to={`/sessions/${s.id}`} className="flex flex-wrap items-center gap-3 py-2 text-sm hover:bg-slate-50">
                  <span className="w-48 shrink-0 text-slate-600">
                    {formatDateTime(new Date(s.starts_at))}–{formatTime(new Date(s.ends_at))}
                  </span>
                  <KindBadge kind={s.kind} />
                  <span className="font-medium">{s.title}</span>
                  <span className="text-slate-600">{s.participant_name} with {s.provider_name}</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
