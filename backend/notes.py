import json
import os
import time
from pathlib import Path
from typing import Literal

import httpx
from pydantic import BaseModel

from models import TranscriptSegment


def _load_env_key(key: str) -> str | None:
    if val := os.getenv(key):
        return val
    env_path = Path(__file__).resolve().parent / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if k.strip() == key:
                    return v.strip().strip('"').strip("'")
    return None


class NotePoint(BaseModel):
    text: str
    segment_id: int
    uncertain: bool = False


class NoteSection(BaseModel):
    heading: str
    subheading: str | None = None
    points: list[NotePoint] = []


class DefinitionItem(BaseModel):
    term: str
    definition: str
    segment_id: int
    uncertain: bool = False


class ExampleItem(BaseModel):
    title: str
    description: str
    segment_id: int
    uncertain: bool = False


class Announcement(BaseModel):
    type: Literal["exam", "quiz", "assignment", "deadline", "grading"]
    text: str
    date: str | None = None
    segment_id: int
    uncertain: bool = False


class GeneratedNotes(BaseModel):
    title: str = ""
    main_topic: str = ""
    introduction: str = ""
    sections: list[NoteSection] = []
    definitions: list[DefinitionItem] = []
    examples: list[ExampleItem] = []
    important_points: list[NotePoint] = []
    formulas: list[NotePoint] = []
    summary: str = ""
    revision_points: list[NotePoint] = []
    notes: list[NotePoint] = []
    announcements: list[Announcement] = []


def validate_citations(generated: GeneratedNotes, valid_segment_ids: set[int]) -> None:
    """Reject any note, structured item, or announcement that cites a non-existent segment_id."""
    for point in generated.notes:
        if point.segment_id not in valid_segment_ids:
            raise ValueError(f"Invalid segment citation in note: {point.segment_id}")
    for sec in generated.sections:
        for point in sec.points:
            if point.segment_id not in valid_segment_ids:
                raise ValueError(f"Invalid segment citation in section '{sec.heading}': {point.segment_id}")
    for d in generated.definitions:
        if d.segment_id not in valid_segment_ids:
            raise ValueError(f"Invalid segment citation in definition: {d.segment_id}")
    for ex in generated.examples:
        if ex.segment_id not in valid_segment_ids:
            raise ValueError(f"Invalid segment citation in example: {ex.segment_id}")
    for point in [*generated.important_points, *generated.formulas, *generated.revision_points]:
        if point.segment_id not in valid_segment_ids:
            raise ValueError(f"Invalid segment citation: {point.segment_id}")
    for ann in generated.announcements:
        if ann.segment_id not in valid_segment_ids:
            raise ValueError(f"Invalid segment citation in announcement: {ann.segment_id}")


def call_llm_for_notes(segments: list[TranscriptSegment], output_language: str) -> GeneratedNotes:
    """Generate structured notes and announcements strictly from transcript segments using Gemini."""
    api_key = _load_env_key("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set in backend/.env")

    transcript_lines = "\n".join(
        f"[{seg.id}] ({seg.start_time:.1f}s-{seg.end_time:.1f}s): {seg.text}" for seg in segments
    )
    prompt = (
        f"You are a teaching assistant. Using ONLY the transcript segments below, "
        f"generate structured study notes in language '{output_language}'. "
        f"Do NOT add outside knowledge. Do NOT use em-dash (—) characters. Leave out any part the teacher did not cover. "
        f"Mark unclear items with uncertain=true. Every item MUST cite a valid integer segment_id. "
        f"Return JSON with keys: title, main_topic, introduction, "
        f"sections (list of {{heading, subheading, points: [{{text, segment_id, uncertain}}]}}), "
        f"definitions (list of {{term, definition, segment_id, uncertain}}), "
        f"examples (list of {{title, description, segment_id, uncertain}}), "
        f"important_points (list of {{text, segment_id, uncertain}}), "
        f"formulas (list of {{text, segment_id, uncertain}}, only if said), "
        f"summary, revision_points (list of {{text, segment_id, uncertain}}), "
        f"announcements (list of {{type: exam|quiz|assignment|deadline|grading, text, date (only if stated), segment_id, uncertain}}).\n\n"
        f"Transcript:\n{transcript_lines}"
    )

    return GeneratedNotes.model_validate(_call_gemini_json(prompt))


class ChatAnswer(BaseModel):
    answer: str
    citations: list[int]


class MCQ(BaseModel):
    question: str
    options: list[str]
    correct_index: int
    segment_id: int


class Flashcard(BaseModel):
    front: str
    back: str
    segment_id: int


class RevisionQuestion(BaseModel):
    question: str
    answer: str
    segment_id: int


class StudyPack(BaseModel):
    mcqs: list[MCQ]
    flashcards: list[Flashcard]
    revision_questions: list[RevisionQuestion]


class AIServiceBusyError(RuntimeError):
    pass


def _get_gemini_models() -> list[str]:
    raw = _load_env_key("GEMINI_MODELS") or "gemini-3.5-flash-lite,gemini-3.8-flash"
    models = [m.strip() for m in raw.split(",") if m.strip()]
    primary = _load_env_key("classmateAI")
    if primary and primary not in models:
        models.insert(0, primary)
    return models


def _call_gemini_json(prompt: str) -> dict:
    api_key = _load_env_key("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set in backend/.env")

    models = _get_gemini_models()
    waits = (1, 2, 4, 8)
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for attempt in range(4):
            try:
                res = httpx.post(
                    url,
                    params={"key": api_key},
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"responseMimeType": "application/json"},
                    },
                    timeout=60.0,
                )
                if res.status_code in (429, 503):
                    if attempt < 3:
                        time.sleep(waits[attempt])
                        continue
                    break
                res.raise_for_status()
                raw = res.json()["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(raw)
            except httpx.TimeoutException:
                if attempt < 3:
                    time.sleep(waits[attempt])
                    continue
                break
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code in (429, 503):
                    break
                raise
    raise AIServiceBusyError("AI service busy, try again in a minute")


def call_llm_for_chat(
    segments: list[TranscriptSegment], question: str, output_language: str
) -> ChatAnswer:
    transcript_lines = "\n".join(
        f"[{seg.id}] ({seg.start_time:.1f}s-{seg.end_time:.1f}s): {seg.text}" for seg in segments
    )
    prompt = (
        f"Answer the student's question using ONLY the transcript segments below, in language '{output_language}'. "
        f"If the answer is not in the transcript, say so clearly and return empty citations. "
        f"Return JSON with keys 'answer' (string) and 'citations' (list of integer segment_ids).\n\n"
        f"Question: {question}\n\nTranscript:\n{transcript_lines}"
    )
    return ChatAnswer.model_validate(_call_gemini_json(prompt))


def translate_transcript_to_urdu(
    segments: list[TranscriptSegment], keep_technical_english: bool = False
) -> str:
    """Translate transcript to Urdu script without altering original; keeps numbers/dates/formulas exact."""
    transcript_lines = "\n".join(
        f"[{seg.id}] ({seg.start_time:.1f}s-{seg.end_time:.1f}s): {seg.text}" for seg in segments
    )
    tech_rule = (
        "Keep technical terms in English."
        if keep_technical_english
        else "Translate English words into Urdu too, putting the English term in brackets on first use, e.g. اردو لفظ (English)."
    )
    prompt = (
        "Translate the following lecture transcript fully into Urdu script. "
        f"{tech_rule} Keep numbers, dates, and formulas exact. "
        "Do NOT add anything the teacher didn't say. "
        "Return JSON with key 'urdu_text' (string).\n\nTranscript:\n" + transcript_lines
    )
    return str(_call_gemini_json(prompt).get("urdu_text", ""))


def call_llm_for_study_pack(segments: list[TranscriptSegment], output_language: str) -> StudyPack:
    transcript_lines = "\n".join(
        f"[{seg.id}] ({seg.start_time:.1f}s-{seg.end_time:.1f}s): {seg.text}" for seg in segments
    )
    prompt = (
        f"Using ONLY the transcript segments below, generate in language '{output_language}': "
        f"3 MCQs (keys: question, options (4 strings), correct_index (0-3), segment_id), "
        f"3 flashcards (keys: front, back, segment_id), and "
        f"3 revision_questions (keys: question, answer, segment_id). "
        f"Every item MUST cite a valid integer segment_id from the transcript. "
        f"Return JSON with keys 'mcqs', 'flashcards', 'revision_questions'.\n\nTranscript:\n{transcript_lines}"
    )
    return StudyPack.model_validate(_call_gemini_json(prompt))
