from datetime import UTC, datetime, timedelta

from .conftest import JORDAN, SAM, USERS, auth, token


def week_range():
    now = datetime.now(UTC)
    return {"start": (now - timedelta(days=10)).isoformat(), "end": (now + timedelta(days=20)).isoformat()}


def sessions_for(client, user, **params):
    r = client.get("/api/sessions", params={**week_range(), **params}, headers=auth(user))
    assert r.status_code == 200, r.text
    return r.json()


def test_requires_sign_in(client):
    assert client.get("/api/me").status_code == 401
    bad = {"Authorization": f"Bearer {token('coordinator', secret='wrong-secret-wrong-secret-wrong-secret')}"}
    assert client.get("/api/me", headers=bad).status_code == 401
    expired = {"Authorization": f"Bearer {token('coordinator', expires_in=-10)}"}
    assert client.get("/api/me", headers=expired).status_code == 401


def test_me(client):
    me = client.get("/api/me", headers=auth("participant")).json()
    assert me["role"] == "PARTICIPANT" and me["participant_id"] == SAM and me["can_schedule"] is False
    assert client.get("/api/me", headers=auth("coordinator")).json()["can_schedule"] is True


def test_roster_is_scoped_by_care_team(client):
    participants = {s["participant_id"] for s in sessions_for(client, "participant")}
    assert participants == {SAM}
    assert {s["participant_id"] for s in sessions_for(client, "carer")} == {SAM}
    assert {s["participant_id"] for s in sessions_for(client, "speech")} == {JORDAN}
    assert {s["participant_id"] for s in sessions_for(client, "coordinator")} == {SAM, JORDAN}


def test_cannot_open_other_participants_session(client):
    jordan_session = sessions_for(client, "speech")[0]["id"]
    assert client.get(f"/api/sessions/{jordan_session}", headers=auth("carer")).status_code == 404
    assert client.get("/api/sessions/not-a-uuid", headers=auth("carer")).status_code == 404


def new_session(client, user, **overrides):
    start = (datetime.now(UTC) + timedelta(days=30)).replace(hour=0, minute=0, second=0, microsecond=0)
    body = {
        "participant_id": JORDAN,
        "provider_id": USERS["therapist"],
        "kind": "THERAPY",
        "title": "Physio assessment",
        "starts_at": start.isoformat(),
        "duration_minutes": 60,
        "time_zone": "Australia/Sydney",
        **overrides,
    }
    return client.post("/api/sessions", json=body, headers=auth(user))


def test_coordinator_schedules_weekly_series_and_clash_is_blocked(client):
    r = new_session(client, "coordinator", repeat_weeks=3)
    assert r.status_code == 201, r.text
    assert len(r.json()["ids"]) == 3
    clash = new_session(client, "coordinator", title="Clash")
    assert clash.status_code == 409
    assert "already has" in clash.json()["detail"]
    # The new therapist joined Jordan's care team and can now see the session.
    assert client.get(f"/api/sessions/{r.json()['ids'][0]}", headers=auth("therapist")).status_code == 200


def test_carer_and_other_providers_cannot_schedule(client):
    assert new_session(client, "carer", participant_id=SAM).status_code == 403
    assert new_session(client, "worker", participant_id=SAM).status_code == 403  # rostering someone else


def test_note_lifecycle_and_visibility(client):
    session = next(
        s
        for s in sessions_for(client, "therapist", provider_id=USERS["therapist"])
        if s["participant_id"] == SAM and s["note_count"] == 0
    )
    sid = session["id"]

    draft = client.post(
        f"/api/sessions/{sid}/notes/draft", json={"transcript": "Tied shoelaces."}, headers=auth("therapist")
    )
    assert draft.status_code == 200
    assert draft.json()["ai_generated"] is False  # no API key in tests
    assert draft.json()["note"]["summary"] == "Tied shoelaces."

    body = {"transcript": "Tied shoelaces.", "summary": "Tied shoelaces.", "status": "DRAFT"}
    assert client.post(f"/api/sessions/{sid}/notes", json=body, headers=auth("carer")).status_code == 403
    created = client.post(f"/api/sessions/{sid}/notes", json=body, headers=auth("therapist"))
    assert created.status_code == 201
    note_id = created.json()["id"]

    def visible(user):
        return [n["id"] for n in client.get(f"/api/sessions/{sid}", headers=auth(user)).json()["notes"]]

    assert note_id in visible("coordinator")
    assert note_id not in visible("carer")
    assert note_id not in visible("participant")

    # Only the author can edit; sharing makes it visible to the carer.
    assert (
        client.put(f"/api/notes/{note_id}", json={**body, "status": "FINAL"}, headers=auth("coordinator")).status_code
        == 404
    )
    assert (
        client.put(f"/api/notes/{note_id}", json={**body, "status": "FINAL"}, headers=auth("therapist")).status_code
        == 200
    )
    assert note_id in visible("carer")
    assert note_id in visible("participant")


def test_empty_note_rejected(client):
    session = sessions_for(client, "therapist", provider_id=USERS["therapist"])[0]
    r = client.post(f"/api/sessions/{session['id']}/notes", json={"status": "DRAFT"}, headers=auth("therapist"))
    assert r.status_code == 422


def test_status_changes(client):
    session = next(s for s in sessions_for(client, "worker", provider_id=USERS["worker"]) if s["participant_id"] == SAM)
    sid = session["id"]
    assert (
        client.patch(f"/api/sessions/{sid}/status", json={"status": "CANCELLED"}, headers=auth("carer")).status_code
        == 403
    )
    assert (
        client.patch(f"/api/sessions/{sid}/status", json={"status": "CANCELLED"}, headers=auth("worker")).status_code
        == 200
    )
    assert client.get(f"/api/sessions/{sid}", headers=auth("worker")).json()["status"] == "CANCELLED"


def test_pending_user_has_no_access(client):
    import psycopg

    from .conftest import TEST_DB

    uid = "00000000-0000-4000-8000-0000000000ff"
    with psycopg.connect(TEST_DB, autocommit=True) as conn:
        conn.execute(
            "insert into auth.users (id, email, raw_user_meta_data) values (%s, 'new@example.com', '{\"full_name\":\"New\"}')",
            (uid,),
        )
    USERS["pending"] = uid
    assert client.get("/api/me", headers=auth("pending")).status_code == 403
