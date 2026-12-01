export type Role = "ADMIN" | "COORDINATOR" | "THERAPIST" | "SUPPORT_WORKER" | "PARTICIPANT" | "CARER";
export type SessionKind = "THERAPY" | "SUPPORT";
export type SessionStatus = "SCHEDULED" | "COMPLETED" | "CANCELLED" | "NO_SHOW";
export type NoteStatus = "DRAFT" | "FINAL";

export type Me = {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  participant_id: string | null;
  can_schedule: boolean;
  ai_enabled: boolean;
};

export type Person = { id: string; full_name: string; role?: Role };

export type Session = {
  id: string;
  participant_id: string;
  provider_id: string;
  kind: SessionKind;
  title: string;
  starts_at: string;
  ends_at: string;
  location: string | null;
  status: SessionStatus;
  reminder_minutes_before: number;
  series_id: string | null;
  participant_name: string;
  provider_name: string;
  provider_role: Role;
  note_count: number;
};

export type NoteSections = {
  summary: string;
  goals: string;
  activities: string;
  observations: string;
  next_steps: string;
};

export type Note = NoteSections & {
  id: string;
  session_id: string;
  author_id: string;
  author_name: string;
  transcript: string;
  ai_generated: boolean;
  ai_model: string | null;
  status: NoteStatus;
  created_at: string;
  updated_at: string;
  can_edit?: boolean;
};

export type SessionDetail = Session & { notes: Note[]; can_manage: boolean; can_write_note: boolean };

export type DraftResult = { ai_generated: boolean; model: string | null; message: string; note: NoteSections };

export const ROLE_LABELS: Record<Role, string> = {
  ADMIN: "Admin",
  COORDINATOR: "Support coordinator",
  THERAPIST: "Therapist",
  SUPPORT_WORKER: "Support worker",
  PARTICIPANT: "Participant",
  CARER: "Carer",
};
