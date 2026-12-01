from app.permissions import (
    Membership,
    NoteRef,
    SessionRef,
    Viewer,
    can_create_session,
    can_edit_note,
    can_manage_session,
    can_view_note,
    can_view_session,
    can_write_note,
    schedulable_participant_ids,
    visible_participant_ids,
)

SAM, JORDAN = "p-sam", "p-jordan"
admin = Viewer("u-admin", "ADMIN")
coordinator = Viewer("u-coord", "COORDINATOR", care_team=(Membership(SAM, "COORDINATOR"),))
therapist = Viewer("u-ther", "THERAPIST", care_team=(Membership(SAM, "THERAPIST"),))
other_therapist = Viewer("u-ther2", "THERAPIST", care_team=(Membership(JORDAN, "THERAPIST"),))
participant = Viewer("u-sam", "PARTICIPANT", participant_id=SAM)
carer = Viewer("u-carer", "CARER", care_team=(Membership(SAM, "CARER"),))

sam_session = SessionRef(SAM, therapist.id)
jordan_session = SessionRef(JORDAN, other_therapist.id)
draft = NoteRef(therapist.id, "DRAFT")
final = NoteRef(therapist.id, "FINAL")


def test_care_team_participant_and_admin_see_session():
    for v in (admin, coordinator, therapist, participant, carer):
        assert can_view_session(v, sam_session)


def test_others_cannot_see_session():
    for v in (coordinator, therapist, participant, carer):
        assert not can_view_session(v, jordan_session)


def test_roster_scope():
    assert visible_participant_ids(admin) is None
    assert visible_participant_ids(participant) == [SAM]
    assert visible_participant_ids(carer) == [SAM]


def test_coordinator_schedules_anyone_for_own_participants():
    assert can_create_session(coordinator, SessionRef(SAM, other_therapist.id))
    assert not can_create_session(coordinator, jordan_session)


def test_providers_roster_only_themselves():
    assert can_create_session(therapist, sam_session)
    assert not can_create_session(therapist, SessionRef(SAM, other_therapist.id))
    assert not can_create_session(therapist, SessionRef(JORDAN, therapist.id))


def test_participants_and_carers_cannot_schedule():
    assert schedulable_participant_ids(participant) == []
    assert schedulable_participant_ids(carer) == []
    assert not can_create_session(carer, sam_session)


def test_manage_session():
    assert can_manage_session(therapist, sam_session)
    assert can_manage_session(coordinator, sam_session)
    assert not can_manage_session(carer, sam_session)


def test_write_and_edit_notes():
    assert can_write_note(therapist, sam_session)
    assert can_write_note(coordinator, sam_session)
    assert not can_write_note(carer, sam_session)
    assert not can_write_note(participant, sam_session)
    assert can_edit_note(therapist, draft)
    assert not can_edit_note(coordinator, draft)


def test_drafts_hidden_from_participant_and_carer():
    assert can_view_note(coordinator, sam_session, draft)
    assert not can_view_note(participant, sam_session, draft)
    assert not can_view_note(carer, sam_session, draft)


def test_final_notes_shared_with_participant_and_carer_only():
    assert can_view_note(participant, sam_session, final)
    assert can_view_note(carer, sam_session, final)
    assert not can_view_note(other_therapist, sam_session, final)
