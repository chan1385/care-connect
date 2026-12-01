import { useState } from "react";
import { Link, useParams } from "react-router";
import { ErrorText, KindBadge, Loading, StatusBadge } from "../components/badges";
import { api } from "../lib/api";
import { formatDateTime, formatTime } from "../lib/dates";
import { ROLE_LABELS, type SessionDetail, type SessionStatus } from "../lib/types";
import { useApi } from "../lib/use-api";

export function SessionPage() {
  const { id } = useParams();
  const { data: s, error, reload } = useApi<SessionDetail>(`/api/sessions/${id}`);
  const [actionError, setActionError] = useState<string | null>(null);

  if (error) return <p className="text-sm text-slate-600">{error} <Link to="/roster" className="text-brand-700 underline">Back to roster</Link></p>;
  if (!s) return <Loading />;

  async function setStatus(status: SessionStatus) {
    try {
      await api(`/api/sessions/${id}/status`, { method: "PATCH", body: { status } });
      reload();
    } catch (e) {
      setActionError((e as Error).message);
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <Link to="/roster" className="text-sm text-brand-700 hover:underline">← Roster</Link>
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <h1 className="text-2xl font-semibold">{s.title}</h1>
          <KindBadge kind={s.kind} />
          <StatusBadge status={s.status} />
        </div>
      </div>

      <dl className="card grid gap-3 text-sm sm:grid-cols-2">
        <div><dt className="text-slate-500">When</dt><dd>{formatDateTime(new Date(s.starts_at))}–{formatTime(new Date(s.ends_at))}</dd></div>
        <div><dt className="text-slate-500">Participant</dt><dd>{s.participant_name}</dd></div>
        <div><dt className="text-slate-500">Run by</dt><dd>{s.provider_name} ({ROLE_LABELS[s.provider_role]})</dd></div>
        <div><dt className="text-slate-500">Location</dt><dd>{s.location || "Not set"}</dd></div>
        <div><dt className="text-slate-500">Reminder</dt><dd>{s.reminder_minutes_before ? `${s.reminder_minutes_before} min before` : "None"}</dd></div>
      </dl>

      {s.can_manage && (
        <div className="flex flex-wrap gap-2">
          {s.status !== "COMPLETED" && <button onClick={() => setStatus("COMPLETED")} className="btn-secondary">Mark completed</button>}
          {s.status === "SCHEDULED" && <button onClick={() => setStatus("NO_SHOW")} className="btn-secondary">Mark no-show</button>}
          {s.status === "SCHEDULED" && <button onClick={() => setStatus("CANCELLED")} className="btn-danger">Cancel session</button>}
          {s.status !== "SCHEDULED" && <button onClick={() => setStatus("SCHEDULED")} className="btn-secondary">Set back to scheduled</button>}
        </div>
      )}
      <ErrorText>{actionError}</ErrorText>

      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">Session notes</h2>
          {s.can_write_note && s.status !== "CANCELLED" && (
            <Link to={`/sessions/${s.id}/notes/new`} className="btn-primary">Add note</Link>
          )}
        </div>
        {s.notes.length === 0 ? (
          <p className="text-sm text-slate-600">No notes yet.</p>
        ) : (
          s.notes.map((n) => (
            <article key={n.id} className="card space-y-3 text-sm">
              <header className="flex flex-wrap items-center gap-2 text-slate-600">
                <span className="font-medium text-slate-900">{n.author_name}</span>
                <span>· {formatDateTime(new Date(n.updated_at))}</span>
                {n.status === "DRAFT" && <span className="rounded bg-amber-100 px-1.5 text-xs text-amber-800">Draft</span>}
                {n.ai_generated && <span className="rounded bg-violet-50 px-1.5 text-xs text-violet-800">Drafted with AI, reviewed by author</span>}
                {n.can_edit && <Link to={`/sessions/${s.id}/notes/${n.id}`} className="ml-auto text-brand-700 hover:underline">Edit</Link>}
              </header>
              <Section title="Summary" body={n.summary} />
              <Section title="Goals" body={n.goals} />
              <Section title="Activities" body={n.activities} />
              <Section title="Observations" body={n.observations} />
              <Section title="Next steps" body={n.next_steps} />
            </article>
          ))
        )}
      </section>
    </div>
  );
}

function Section({ title, body }: { title: string; body: string }) {
  if (!body.trim()) return null;
  return (
    <div>
      <h3 className="font-medium text-slate-800">{title}</h3>
      <p className="whitespace-pre-wrap text-slate-700">{body}</p>
    </div>
  );
}
