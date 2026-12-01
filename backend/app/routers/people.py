from fastapi import APIRouter

from ..ai_notes import ai_configured
from ..auth import DbDep, ViewerDep
from ..permissions import schedulable_participant_ids, visible_participant_ids

router = APIRouter(prefix="/api", tags=["people"])


@router.get("/me")
def me(viewer: ViewerDep, db: DbDep):
    profile = db.execute(
        "select id::text, email, full_name, role::text from public.profiles where id = %s", (viewer.id,)
    ).fetchone()
    schedulable = schedulable_participant_ids(viewer)
    return {
        **profile,
        "participant_id": viewer.participant_id,
        "can_schedule": schedulable is None or len(schedulable) > 0,
        "ai_enabled": ai_configured(),
    }


@router.get("/participants")
def participants(viewer: ViewerDep, db: DbDep, scope: str = "visible"):
    ids = schedulable_participant_ids(viewer) if scope == "schedulable" else visible_participant_ids(viewer)
    if ids is None:
        rows = db.execute("select id::text, full_name from public.participants order by full_name").fetchall()
    else:
        rows = db.execute(
            "select id::text, full_name from public.participants where id = any(%s::uuid[]) order by full_name",
            (ids,),
        ).fetchall()
    return rows


@router.get("/providers")
def providers(viewer: ViewerDep, db: DbDep):
    """Therapists and support workers. Coordinators and admins see everyone so they can
    assign new providers; others only see providers on their participants' care teams."""
    if viewer.role in ("ADMIN", "COORDINATOR"):
        return db.execute(
            """select id::text, full_name, role::text from public.profiles
               where role in ('THERAPIST', 'SUPPORT_WORKER') order by full_name"""
        ).fetchall()
    ids = visible_participant_ids(viewer) or []
    return db.execute(
        """select distinct p.id::text, p.full_name, p.role::text
           from public.profiles p
           join public.care_team_members m on m.user_id = p.id
           where m.participant_id = any(%s::uuid[]) and p.role in ('THERAPIST', 'SUPPORT_WORKER')
           order by p.full_name""",
        (ids,),
    ).fetchall()
