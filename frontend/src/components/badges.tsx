import type { SessionKind, SessionStatus } from "../lib/types";

const STATUS: Record<SessionStatus, [string, string]> = {
  SCHEDULED: ["Scheduled", "bg-sky-50 text-sky-800 ring-sky-200"],
  COMPLETED: ["Completed", "bg-emerald-50 text-emerald-800 ring-emerald-200"],
  CANCELLED: ["Cancelled", "bg-slate-100 text-slate-600 ring-slate-200 line-through"],
  NO_SHOW: ["No show", "bg-amber-50 text-amber-800 ring-amber-200"],
};

export function StatusBadge({ status }: { status: SessionStatus }) {
  const [label, cls] = STATUS[status];
  return <span className={`inline-block rounded px-1.5 py-0.5 text-xs font-medium ring-1 ${cls}`}>{label}</span>;
}

export function KindBadge({ kind }: { kind: SessionKind }) {
  return (
    <span
      className={`inline-block rounded px-1.5 py-0.5 text-xs font-medium ${
        kind === "THERAPY" ? "bg-violet-50 text-violet-800" : "bg-brand-50 text-brand-800"
      }`}
    >
      {kind === "THERAPY" ? "Therapy" : "Support"}
    </span>
  );
}

export function Loading() {
  return <p className="text-sm text-slate-500">Loading…</p>;
}

export function ErrorText({ children }: { children: string | null }) {
  if (!children) return null;
  return (
    <p role="alert" className="text-sm text-red-700">
      {children}
    </p>
  );
}
