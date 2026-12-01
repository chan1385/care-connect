// Calendar helpers in the browser's own time zone.

export const browserTimeZone = () => Intl.DateTimeFormat().resolvedOptions().timeZone;

/** Midnight on the Monday of the week containing `d`. */
export function startOfWeek(d: Date): Date {
  const r = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  r.setDate(r.getDate() - ((r.getDay() + 6) % 7));
  return r;
}

/** Same local time `n` days later (safe across daylight saving). */
export function addDays(d: Date, n: number): Date {
  const r = new Date(d);
  r.setDate(r.getDate() + n);
  return r;
}

const pad = (n: number) => String(n).padStart(2, "0");

/** yyyy-mm-dd in local time. */
export function toDateParam(d: Date): string {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export function parseDateParam(s: string | null): Date | null {
  if (!s || !/^\d{4}-\d{2}-\d{2}$/.test(s)) return null;
  const [y, m, d] = s.split("-").map(Number);
  const r = new Date(y, m - 1, d);
  return r.getMonth() === m - 1 ? r : null;
}

/** Parse an <input type="datetime-local"> value as local time. */
export function parseDateTimeLocal(s: string): Date | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(s);
  if (!m) return null;
  const [, y, mo, d, h, mi] = m.map(Number);
  return new Date(y, mo - 1, d, h, mi);
}

export const formatTime = (d: Date) => d.toLocaleTimeString("en-AU", { hour: "numeric", minute: "2-digit" });
export const formatDay = (d: Date) => d.toLocaleDateString("en-AU", { weekday: "short", day: "numeric", month: "short" });
export const formatDateTime = (d: Date) => `${formatDay(d)}, ${formatTime(d)}`;
