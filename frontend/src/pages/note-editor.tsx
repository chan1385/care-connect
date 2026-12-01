import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { useMe } from "../auth";
import { Loading } from "../components/badges";
import { api } from "../lib/api";
import { formatDateTime } from "../lib/dates";
import { getRecognitionCtor, type Recognition } from "../lib/speech";
import type { DraftResult, Note, NoteSections, NoteStatus, SessionDetail } from "../lib/types";
import { useApi } from "../lib/use-api";

const SECTIONS: { key: keyof NoteSections; label: string; rows: number }[] = [
  { key: "summary", label: "Summary", rows: 4 },
  { key: "goals", label: "Goals worked on", rows: 3 },
  { key: "activities", label: "Activities", rows: 4 },
  { key: "observations", label: "Observations", rows: 4 },
  { key: "next_steps", label: "Next steps", rows: 3 },
];

const EMPTY: NoteSections = { summary: "", goals: "", activities: "", observations: "", next_steps: "" };

/** New note (no :noteId) or edit an existing one. */
export function NoteEditorPage() {
  const { id: sessionId, noteId } = useParams();
  const session = useApi<SessionDetail>(`/api/sessions/${sessionId}`);
  const note = useApi<Note>(noteId ? `/api/notes/${noteId}` : null);

  if (session.error || note.error) return <p className="text-sm text-slate-600">{session.error ?? note.error}</p>;
  if (!session.data || (noteId && !note.data)) return <Loading />;
  const s = session.data;

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div>
        <Link to={`/sessions/${s.id}`} className="text-sm text-brand-700 hover:underline">← Back to session</Link>
        <h1 className="mt-2 text-2xl font-semibold">{noteId ? "Edit note" : "New note"}</h1>
        <p className="text-sm text-slate-600">
          {s.title} with {s.participant_name} · {formatDateTime(new Date(s.starts_at))}
        </p>
      </div>
      <NoteEditor sessionId={s.id} note={note.data} />
    </div>
  );
}

function NoteEditor({ sessionId, note }: { sessionId: string; note: Note | null }) {
  const me = useMe();
  const navigate = useNavigate();
  const [transcript, setTranscript] = useState(note?.transcript ?? "");
  const [interim, setInterim] = useState("");
  const [sections, setSections] = useState<NoteSections>(note ?? EMPTY);
  const [ai, setAi] = useState({ generated: note?.ai_generated ?? false, model: note?.ai_model ?? null });
  const [message, setMessage] = useState<{ tone: "info" | "warn"; text: string } | null>(null);
  const [listening, setListening] = useState(false);
  const [busy, setBusy] = useState<"drafting" | "saving" | null>(null);
  const recognitionRef = useRef<Recognition | null>(null);
  const [speechSupported] = useState(() => getRecognitionCtor() !== null);

  useEffect(() => () => recognitionRef.current?.stop(), []);

  function toggleDictation() {
    if (listening) return recognitionRef.current?.stop();
    const Ctor = getRecognitionCtor();
    if (!Ctor) return;
    const rec = new Ctor();
    rec.continuous = true;
    rec.interimResults = true;
    rec.lang = "en-AU";
    rec.onresult = (e) => {
      let finalText = "";
      let interimText = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const r = e.results[i];
        if (r.isFinal) finalText += r[0].transcript;
        else interimText += r[0].transcript;
      }
      if (finalText) setTranscript((t) => (t ? `${t.trimEnd()} ${finalText.trim()}` : finalText.trim()));
      setInterim(interimText);
    };
    rec.onerror = (e) => {
      if (e.error === "not-allowed") setMessage({ tone: "warn", text: "Microphone access was blocked. Allow it in your browser to dictate." });
    };
    rec.onend = () => {
      setListening(false);
      setInterim("");
    };
    recognitionRef.current = rec;
    rec.start();
    setListening(true);
    setMessage(null);
  }

  async function draft() {
    recognitionRef.current?.stop();
    setBusy("drafting");
    try {
      const r = await api<DraftResult>(`/api/sessions/${sessionId}/notes/draft`, { method: "POST", body: { transcript } });
      setSections(r.note);
      setAi({ generated: r.ai_generated, model: r.model });
      setMessage({ tone: r.ai_generated ? "info" : "warn", text: r.message });
    } catch (e) {
      setMessage({ tone: "warn", text: (e as Error).message });
    } finally {
      setBusy(null);
    }
  }

  async function save(status: NoteStatus) {
    setBusy("saving");
    const body = { transcript, ...sections, ai_generated: ai.generated, ai_model: ai.model, status };
    try {
      if (note) await api(`/api/notes/${note.id}`, { method: "PUT", body });
      else await api(`/api/sessions/${sessionId}/notes`, { method: "POST", body });
      navigate(`/sessions/${sessionId}`);
    } catch (e) {
      setMessage({ tone: "warn", text: (e as Error).message });
      setBusy(null);
    }
  }

  return (
    <div className="space-y-6">
      <section className="card space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="font-semibold">1. Capture what happened</h2>
          <div className="ml-auto flex gap-2">
            {speechSupported && (
              <button type="button" onClick={toggleDictation} disabled={!!busy} className={listening ? "btn-danger" : "btn-secondary"}>
                {listening ? "■ Stop dictating" : "🎙 Dictate"}
              </button>
            )}
            <button type="button" onClick={draft} disabled={!!busy || !transcript.trim()} className="btn-primary">
              {busy === "drafting" ? "Drafting…" : me.ai_enabled ? "✨ Draft note with AI" : "Use as note"}
            </button>
          </div>
        </div>
        <p className="text-xs text-slate-500">
          Speak or type a plain account of the session.{" "}
          {speechSupported
            ? "Dictation uses your browser's speech service, which may process audio online."
            : "Dictation isn't available in this browser; try Chrome, Edge or Safari, or type instead."}
        </p>
        <textarea
          aria-label="Session transcript"
          value={transcript + (interim ? ` ${interim}` : "")}
          onChange={(e) => setTranscript(e.target.value)}
          readOnly={listening}
          rows={8}
          placeholder="e.g. Worked with Sam on morning routine. Sam brushed teeth independently today..."
          className="input font-mono"
        />
        {!me.ai_enabled && (
          <p className="text-xs text-amber-700">AI drafting is off (no API key set on the server). Your transcript will be copied into the summary for you to edit.</p>
        )}
      </section>

      {message && (
        <p role="status" className={`rounded-md p-3 text-sm ${message.tone === "warn" ? "bg-amber-50 text-amber-900" : "bg-violet-50 text-violet-900"}`}>
          {message.text}
        </p>
      )}

      <section className="card space-y-4">
        <h2 className="font-semibold">2. Review and edit the note</h2>
        {SECTIONS.map(({ key, label, rows }) => (
          <div key={key}>
            <label htmlFor={key} className="label">{label}</label>
            <textarea id={key} value={sections[key]} rows={rows} className="input"
              onChange={(e) => setSections((s) => ({ ...s, [key]: e.target.value }))} />
          </div>
        ))}
        <div className="flex flex-wrap gap-2 pt-2">
          <button type="button" onClick={() => save("FINAL")} disabled={!!busy} className="btn-primary">
            {busy === "saving" ? "Saving…" : "Save and share with care team"}
          </button>
          <button type="button" onClick={() => save("DRAFT")} disabled={!!busy} className="btn-secondary">Save as draft</button>
        </div>
        <p className="text-xs text-slate-500">
          Drafts are visible only to you, the session provider and the support coordinator. Shared notes are also visible to the participant and their carers.
        </p>
      </section>
    </div>
  );
}
