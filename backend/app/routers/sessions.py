from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, status
from psycopg import Connection

from ..ai_notes import DraftResult, draft_note
from ..auth import DbDep, ViewerDep, audit
from ..permissions import (
    PROVIDER_ROLES,
    NoteRef,
    SessionRef,
    Viewer,
    can_create_session,
    can_edit_note,
    can_manage_session,
    can_view_note,
    can_view_session,
    can_write_note,
    visible_participant_ids,
)
from ..schemas import DraftRequest, NoteBody, SessionCreate, StatusUpdate

router = APIRouter(prefix="/api", tags=["sessions"])

SESSION_COLUMNS = """
    s.id::text, s.participant_id::text, s.provider_id::text, s.kind::text, s.title,
    s.starts_at, s.ends_at, s.location, s.status::text, s.reminder_minutes_before, s.series_id::text,
    pa.full_name as participant_name, pr.full_name as provider_name, pr.role::text as provider_role,
    (select count(*) from public.session_notes n where n.session_id = s.id) as note_count
"""
SESSION_FROM = """
    from public.sessions s
    join public.participants pa on pa.id = s.participant_id
    join public.profiles pr on pr.id = s.provider_id
"""
NOTE_COLUMNS = """
    n.id::text, n.session_id::text, n.author_id::text, a.full_name as author_name, n.transcript,
    n.summary, n.goals, n.activities, n.observations, n.next_steps, n.ai_generated, n.ai_model,
    n.status::text, n.created_at, n.updated_at
"""


def _not_found() -> HTTPException:
    # Same answer for "doesn't exist" and "not yours", so ids can't be probed.
    return HTTPException(status.HTTP_404_NOT_FOUND, "Session not found.")


def _scope(viewer: Viewer) -> tuple[str, list]:
    ids = visible_participant_ids(viewer)
    if ids is None:
        return "true", []
    return "(s.provider_id = %s or s.participant_id = any(%s::uuid[]))", [viewer.id, ids]


def _load_session(db: Connection, viewer: Viewer, session_id: str) -> dict:
    row = db.execute(f"select {SESSION_COLUMNS} {SESSION_FROM} where s.id = %s::uuid", (session_id,)).fetchone()
    if row is None or not can_view_session(viewer, SessionRef(row["participant_id"], row["provider_id"])):
        raise _not_found()
    return row


def _ref(row: dict) -> SessionRef:
    return SessionRef(row["participant_id"], row["provider_id"])


@router.get("/sessions")
def list_sessions(
    viewer: ViewerDep,
    db: DbDep,
    start: datetime,
    end: datetime,
    participant_id: str | None = None,
    provider_id: str | None = None,
):
    if end <= start or end - start > timedelta(days=62):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose a range of up to 62 days.")
    where, params = _scope(viewer)
    sql = f"select {SESSION_COLUMNS} {SESSION_FROM} where {where} and s.starts_at >= %s and s.starts_at < %s"
    params += [start, end]
    if participant_id:
        sql += " and s.participant_id = %s::uuid"
        params.append(participant_id)
    if provider_id:
        sql += " and s.provider_id = %s::uuid"
        params.append(provider_id)
    return db.execute(sql + " order by s.starts_at", params).fetchall()


@router.get("/sessions/needing-notes")
def sessions_needing_notes(viewer: ViewerDep, db: DbDep):
    """Your sessions from the last 30 days that have no note yet."""
    return db.execute(
        f"""select {SESSION_COLUMNS} {SESSION_FROM}
            where s.provider_id = %s and s.starts_at < now() and s.starts_at > now() - interval '30 days'
              and s.status in ('SCHEDULED', 'COMPLETED')
              and not exists (select 1 from public.session_notes n where n.session_id = s.id)
            order by s.starts_at desc limit 10""",
        (viewer.id,),
    ).fetchall()


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
def create_session(body: SessionCreate, viewer: ViewerDep, db: DbDep):
    if not can_create_session(viewer, SessionRef(body.participant_id, body.provider_id)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can't schedule sessions for this participant.")
    participant = db.execute(
        "select id::text from public.participants where id = %s::uuid", (body.participant_id,)
    ).fetchone()
    provider = db.execute(
        "select id::text, full_name, role::text from public.profiles where id = %s::uuid", (body.provider_id,)
    ).fetchone()
    if participant is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "That participant no longer exists.")
    if provider is None or provider["role"] not in PROVIDER_ROLES:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Sessions must be run by a therapist or support worker."
        )

    # Weekly repeats keep the same local wall-clock time, even across daylight saving.
    tz = ZoneInfo(body.time_zone)
    local_start = body.starts_at.astimezone(tz)
    duration = timedelta(minutes=body.duration_minutes)
    occurrences = []
    for week in range(body.repeat_weeks):
        start = (local_start.replace(tzinfo=None) + timedelta(weeks=week)).replace(tzinfo=tz)
        occurrences.append((start, start + duration))

    for start, end in occurrences:
        clash = db.execute(
            """select title, starts_at from public.sessions
               where provider_id = %s::uuid and status <> 'CANCELLED' and starts_at < %s and ends_at > %s
               limit 1""",
            (provider["id"], end, start),
        ).fetchone()
        if clash:
            when = clash["starts_at"].astimezone(tz).strftime("%a %d %b, %I:%M %p").replace(" 0", " ")
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f'{provider["full_name"]} already has "{clash["title"]}" booked at {when}.',
            )

    # Assigning a provider adds them to the participant's care team.
    team_role = "THERAPIST" if provider["role"] == "THERAPIST" else "SUPPORT_WORKER"
    db.execute(
        """insert into public.care_team_members (participant_id, user_id, role) values (%s::uuid, %s::uuid, %s)
           on conflict do nothing""",
        (body.participant_id, provider["id"], team_role),
    )
    series_id = db.execute("select gen_random_uuid()::text as id").fetchone()["id"] if body.repeat_weeks > 1 else None
    ids = []
    for start, end in occurrences:
        row = db.execute(
            """insert into public.sessions (participant_id, provider_id, created_by, kind, title, starts_at, ends_at,
                                            location, reminder_minutes_before, series_id)
               values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning id::text""",
            (
                body.participant_id,
                provider["id"],
                viewer.id,
                body.kind,
                body.title,
                start,
                end,
                body.location or None,
                body.reminder_minutes_before,
                series_id,
            ),
        ).fetchone()
        ids.append(row["id"])
        audit(db, viewer, "session.create", "session", row["id"])
    return {"ids": ids}


@router.get("/sessions/{session_id}")
def get_session(session_id: str, viewer: ViewerDep, db: DbDep):
    session = _load_session(db, viewer, session_id)
    notes = db.execute(
        f"""select {NOTE_COLUMNS} from public.session_notes n join public.profiles a on a.id = n.author_id
            where n.session_id = %s::uuid order by n.created_at desc""",
        (session_id,),
    ).fetchall()
    ref = _ref(session)
    visible = [n for n in notes if can_view_note(viewer, ref, NoteRef(n["author_id"], n["status"]))]
    for n in visible:
        n["can_edit"] = can_edit_note(viewer, NoteRef(n["author_id"], n["status"]))
    if visible:
        audit(db, viewer, "notes.view", "session", session_id)
    return {
        **session,
        "notes": visible,
        "can_manage": can_manage_session(viewer, ref),
        "can_write_note": can_write_note(viewer, ref),
    }


@router.patch("/sessions/{session_id}/status")
def update_status(session_id: str, body: StatusUpdate, viewer: ViewerDep, db: DbDep):
    session = _load_session(db, viewer, session_id)
    if not can_manage_session(viewer, _ref(session)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can't change this session.")
    db.execute("update public.sessions set status = %s where id = %s::uuid", (body.status, session_id))
    audit(db, viewer, f"session.status.{body.status.lower()}", "session", session_id)
    return {"ok": True}


@router.post("/sessions/{session_id}/notes/draft", response_model=DraftResult)
def draft(session_id: str, body: DraftRequest, viewer: ViewerDep, db: DbDep):
    """Draft note sections from a transcript with Claude. Nothing is saved."""
    session = _load_session(db, viewer, session_id)
    if not can_write_note(viewer, _ref(session)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the session's provider or coordinator can add notes.")
    return draft_note(body.transcript, session["kind"], session["title"])


def _after_final(db: Connection, session: dict, body: NoteBody) -> None:
    # Sharing a final note for a past session marks the session complete.
    if body.status == "FINAL" and session["status"] == "SCHEDULED":
        db.execute(
            "update public.sessions set status = 'COMPLETED' where id = %s::uuid and starts_at < now()",
            (session["id"],),
        )


@router.post("/sessions/{session_id}/notes", status_code=status.HTTP_201_CREATED)
def create_note(session_id: str, body: NoteBody, viewer: ViewerDep, db: DbDep):
    session = _load_session(db, viewer, session_id)
    if not can_write_note(viewer, _ref(session)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the session's provider or coordinator can add notes.")
    if not body.has_content():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Add something to the note before saving.")
    row = db.execute(
        """insert into public.session_notes (session_id, author_id, transcript, summary, goals, activities,
                                             observations, next_steps, ai_generated, ai_model, status)
           values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning id::text""",
        (
            session_id,
            viewer.id,
            body.transcript,
            body.summary,
            body.goals,
            body.activities,
            body.observations,
            body.next_steps,
            body.ai_generated,
            body.ai_model,
            body.status,
        ),
    ).fetchone()
    audit(db, viewer, "note.create", "session_note", row["id"])
    _after_final(db, session, body)
    return {"id": row["id"]}


def _load_own_note(db: Connection, viewer: Viewer, note_id: str) -> dict:
    note = db.execute(
        f"""select {NOTE_COLUMNS} from public.session_notes n join public.profiles a on a.id = n.author_id
            where n.id = %s::uuid""",
        (note_id,),
    ).fetchone()
    if note is None or not can_edit_note(viewer, NoteRef(note["author_id"], note["status"])):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Note not found.")
    return note


@router.get("/notes/{note_id}")
def get_note(note_id: str, viewer: ViewerDep, db: DbDep):
    """A note for editing. Only its author can open it here."""
    return _load_own_note(db, viewer, note_id)


@router.put("/notes/{note_id}")
def update_note(note_id: str, body: NoteBody, viewer: ViewerDep, db: DbDep):
    note = _load_own_note(db, viewer, note_id)
    if not body.has_content():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Add something to the note before saving.")
    db.execute(
        """update public.session_notes set transcript = %s, summary = %s, goals = %s, activities = %s,
               observations = %s, next_steps = %s, ai_generated = %s, ai_model = %s, status = %s
           where id = %s::uuid""",
        (
            body.transcript,
            body.summary,
            body.goals,
            body.activities,
            body.observations,
            body.next_steps,
            body.ai_generated,
            body.ai_model,
            body.status,
            note_id,
        ),
    )
    audit(db, viewer, "note.update", "session_note", note_id)
    session = _load_session(db, viewer, note["session_id"])
    _after_final(db, session, body)
    return {"id": note_id}
