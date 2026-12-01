from types import SimpleNamespace
from unittest.mock import MagicMock

import anthropic
import httpx

from app.ai_notes import StructuredNote, draft_note


def fake_client(result=None, error=None):
    client = MagicMock()
    if error:
        client.beta.messages.parse.side_effect = error
    else:
        client.beta.messages.parse.return_value = result
    return client


def test_no_key_keeps_transcript():
    r = draft_note("  Practised buttoning.  ", "THERAPY", "OT")
    assert not r.ai_generated
    assert r.note.summary == "Practised buttoning."


def test_returns_structured_sections():
    note = StructuredNote(summary="S", goals="- G", activities="- A", observations="O", next_steps="- N")
    client = fake_client(SimpleNamespace(stop_reason="end_turn", parsed_output=note, model="claude-opus-5-5"))
    r = draft_note("Practised buttoning.", "THERAPY", "OT", client=client)
    assert r.ai_generated and r.model == "claude-opus-5-5" and r.note == note
    kwargs = client.beta.messages.parse.call_args.kwargs
    assert "Practised buttoning." in kwargs["messages"][0]["content"]
    assert kwargs["output_format"] is StructuredNote


def test_refusal_falls_back():
    client = fake_client(SimpleNamespace(stop_reason="refusal", parsed_output=None, model="x"))
    r = draft_note("Some text", "SUPPORT", "Community access", client=client)
    assert not r.ai_generated and r.note.summary == "Some text"


def test_api_error_falls_back():
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    client = fake_client(error=anthropic.APIConnectionError(request=request))
    r = draft_note("Some text", "SUPPORT", "Community access", client=client)
    assert not r.ai_generated and r.note.summary == "Some text"


def test_empty_transcript_skips_api():
    client = fake_client()
    r = draft_note("   ", "THERAPY", "OT", client=client)
    assert not r.ai_generated
    client.beta.messages.parse.assert_not_called()
