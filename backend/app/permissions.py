"""Role-based access rules.

Access to a participant's records comes from being on their care team, being the
participant themselves, or being an admin. These functions do no I/O so they are
easy to test; every route checks them before reading or changing data.
"""

from dataclasses import dataclass, field
from typing import Literal

Role = Literal["PENDING", "ADMIN", "COORDINATOR", "THERAPIST", "SUPPORT_WORKER", "PARTICIPANT", "CARER"]
CareTeamRole = Literal["COORDINATOR", "THERAPIST", "SUPPORT_WORKER", "CARER"]
NoteStatus = Literal["DRAFT", "FINAL"]

PROVIDER_ROLES: tuple[Role, ...] = ("THERAPIST", "SUPPORT_WORKER")


@dataclass(frozen=True)
class Membership:
    participant_id: str
    role: CareTeamRole


@dataclass(frozen=True)
class Viewer:
    id: str
    role: Role
    participant_id: str | None = None
    care_team: tuple[Membership, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class SessionRef:
    participant_id: str
    provider_id: str


@dataclass(frozen=True)
class NoteRef:
    author_id: str
    status: NoteStatus


def _on_team(viewer: Viewer, participant_id: str, roles: tuple[CareTeamRole, ...] | None = None) -> bool:
    return any(m.participant_id == participant_id and (roles is None or m.role in roles) for m in viewer.care_team)


def visible_participant_ids(viewer: Viewer) -> list[str] | None:
    """Participants whose roster the viewer can see. None means all (admin)."""
    if viewer.role == "ADMIN":
        return None
    ids = {m.participant_id for m in viewer.care_team}
    if viewer.participant_id:
        ids.add(viewer.participant_id)
    return sorted(ids)


def schedulable_participant_ids(viewer: Viewer) -> list[str] | None:
    """Participants the viewer can schedule sessions for. None means all (admin)."""
    if viewer.role == "ADMIN":
        return None
    if viewer.role == "COORDINATOR":
        return sorted({m.participant_id for m in viewer.care_team if m.role == "COORDINATOR"})
    if viewer.role in PROVIDER_ROLES:
        return sorted({m.participant_id for m in viewer.care_team if m.role in PROVIDER_ROLES})
    return []


def can_view_session(viewer: Viewer, s: SessionRef) -> bool:
    if viewer.role == "ADMIN" or s.provider_id == viewer.id:
        return True
    if viewer.participant_id == s.participant_id:
        return True
    return _on_team(viewer, s.participant_id)


def can_create_session(viewer: Viewer, s: SessionRef) -> bool:
    if viewer.role == "ADMIN":
        return True
    if viewer.role == "COORDINATOR":
        return _on_team(viewer, s.participant_id, ("COORDINATOR",))
    if viewer.role in PROVIDER_ROLES:
        # Providers only roster themselves, for participants they already support.
        return s.provider_id == viewer.id and _on_team(viewer, s.participant_id, ("THERAPIST", "SUPPORT_WORKER"))
    return False


def can_manage_session(viewer: Viewer, s: SessionRef) -> bool:
    """Reschedule, cancel or mark complete."""
    if viewer.role == "ADMIN" or s.provider_id == viewer.id:
        return True
    return viewer.role == "COORDINATOR" and _on_team(viewer, s.participant_id, ("COORDINATOR",))


def can_write_note(viewer: Viewer, s: SessionRef) -> bool:
    if s.provider_id == viewer.id:
        return True
    return viewer.role == "COORDINATOR" and _on_team(viewer, s.participant_id, ("COORDINATOR",))


def can_edit_note(viewer: Viewer, note: NoteRef) -> bool:
    return note.author_id == viewer.id


def can_view_note(viewer: Viewer, s: SessionRef, note: NoteRef) -> bool:
    """Drafts: author, session provider and coordinator. Final notes: the whole care team,
    the participant and their carers."""
    if viewer.role == "ADMIN" or note.author_id == viewer.id or s.provider_id == viewer.id:
        return True
    if _on_team(viewer, s.participant_id, ("COORDINATOR",)):
        return True
    if note.status != "FINAL":
        return False
    return can_view_session(viewer, s)
