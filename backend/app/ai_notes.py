"""Turn a session transcript into a structured, editable note with Claude.

Works without an API key: the transcript is kept as the note summary instead.
"""

import logging
from typing import Literal

import anthropic
from pydantic import BaseModel, Field

from .config import get_settings

log = logging.getLogger(__name__)

MAX_TRANSCRIPT_CHARS = 50_000

SYSTEM_PROMPT = """You turn a disability support or therapy session transcript into a clear, professional session note for an NDIS care team.

Rules:
- Use only what the transcript says. Never invent details, measurements, diagnoses or quotes. If a section has nothing in the transcript, write "Not discussed."
- Write in plain, respectful, person-first language suitable for the participant and their carers to read.
- Refer to the participant as "the participant" rather than by name.
- Keep it concise. Use "- " bullet lines for goals, activities and next steps.
- Flag any safety concern or incident mentioned in the transcript at the start of observations, prefixed with "Safety: "."""


class StructuredNote(BaseModel):
    summary: str = Field(description="Two to four sentence overview of the session.")
    goals: str = Field(description="Goals or focus areas worked on, as short bullet lines.")
    activities: str = Field(description="What was done during the session, as short bullet lines.")
    observations: str = Field(description="Observations about engagement, progress, mood or concerns.")
    next_steps: str = Field(description="Follow-ups, homework or plans for the next session.")


class DraftResult(BaseModel):
    ai_generated: bool
    model: str | None = None
    message: str
    note: StructuredNote


def fallback_note(transcript: str) -> StructuredNote:
    return StructuredNote(summary=transcript.strip(), goals="", activities="", observations="", next_steps="")


def ai_configured() -> bool:
    return bool(get_settings().anthropic_api_key)


def _kept(reason: str, transcript: str) -> DraftResult:
    return DraftResult(
        ai_generated=False, message=f"{reason} Your transcript was kept as the summary.", note=fallback_note(transcript)
    )


def draft_note(
    transcript: str,
    kind: Literal["THERAPY", "SUPPORT"],
    title: str,
    client: anthropic.Anthropic | None = None,
) -> DraftResult:
    text = transcript.strip()[:MAX_TRANSCRIPT_CHARS]
    if not text:
        return DraftResult(ai_generated=False, message="Add a transcript first.", note=fallback_note(""))

    settings = get_settings()
    if client is None:
        if not settings.anthropic_api_key:
            return _kept("AI drafting is off because no Anthropic API key is set.", text)
        client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    # Only the transcript and session type/title are sent; never names or NDIS numbers.
    session_type = "therapy" if kind == "THERAPY" else "support"
    try:
        response = client.beta.messages.parse(
            model=settings.anthropic_model,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "medium"},
            output_format=StructuredNote,
            system=SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": f"Session type: {session_type}\nSession title: {title}\n\n<transcript>\n{text}\n</transcript>",
                }
            ],
        )
    except anthropic.AuthenticationError:
        return _kept("The Anthropic API key was rejected.", text)
    except anthropic.RateLimitError:
        return _kept("The AI service is busy. Try again in a minute.", text)
    except anthropic.APIStatusError as e:
        log.error("AI note drafting failed with status %s", e.status_code)
        return _kept("The AI service is unavailable right now.", text)
    except anthropic.APIConnectionError:
        log.error("AI note drafting could not reach the API")
        return _kept("The AI service is unavailable right now.", text)

    if response.stop_reason == "refusal" or response.parsed_output is None:
        return _kept("The AI couldn't draft this note.", text)
    return DraftResult(
        ai_generated=True,
        model=response.model,
        message="Draft ready. Check every section and edit anything that isn't right before saving.",
        note=response.parsed_output,
    )
