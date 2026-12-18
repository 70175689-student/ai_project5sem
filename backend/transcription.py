import logging
import os
from pathlib import Path

import av
import numpy as np
from sqlalchemy.orm import sessionmaker

from database import SessionLocal
from models import Lecture, TranscriptSegment

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".mp3", ".wav", ".m4a", ".webm"}
SUPPORTED_LANGUAGES = {"en", "ur", "ur-Latn", "ur-en"}
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "uploads"))
WHISPER_MODEL_SIZE = os.getenv("WHISPER_MODEL_SIZE", "small")
TRANSCRIBER = os.getenv("TRANSCRIBER", "whisper")

_model = None


def _get_model():
    global _model
    if _model is None:
        from faster_whisper import WhisperModel

        _model = WhisperModel(WHISPER_MODEL_SIZE, device="cpu", compute_type="int8")
    return _model


def _decode_audio_16k_mono(audio_path: str) -> np.ndarray:
    """Decode audio via PyAV without metadata_errors kwarg, resampled to 16kHz mono float32."""
    resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
    chunks: list[np.ndarray] = []
    with av.open(audio_path, mode="r") as container:
        stream = next((s for s in container.streams if s.type == "audio"), None)
        if stream is None:
            raise ValueError(f"No audio stream found in {audio_path}")
        for frame in container.decode(stream):
            for resampled in resampler.resample(frame):
                chunks.append(resampled.to_ndarray().reshape(-1))
        for resampled in resampler.resample(None):
            chunks.append(resampled.to_ndarray().reshape(-1))
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    pcm = np.concatenate(chunks)
    return pcm.astype(np.float32) / 32768.0


def transcribe_with_gemini(
    audio_path: str,
    language: str,
    subject: str | None = None,
    classroom_name: str | None = None,
) -> tuple[str, list[dict]]:
    """Transcribe audio with gemini-3.5-transcribe, chunking long audio with overlap."""
    import base64
    import io
    import json
    import wave
    import httpx
    from notes import _load_env_key

    api_key = _load_env_key("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set in backend/.env")

    model = os.getenv("GEMINI_TRANSCRIBE_MODEL", "gemini-3.5-transcribe")
    vocab = ", ".join(x for x in [subject, classroom_name] if x)
    vocab_hint = f" Custom vocabulary: {vocab}." if vocab else ""
    prompt = (
        f"Transcribe this lecture audio accurately in its original spoken language ({language}). "
        f"Do NOT translate. Never invent words; mark unclear parts as [unclear].{vocab_hint} "
        "Return JSON with key 'segments': list of {start: float, end: float, text: string} (a few sentences each, no word-level timestamps)."
    )

    audio = _decode_audio_16k_mono(audio_path)
    sr = 16000
    chunk_len = 300 * sr
    overlap = 5 * sr
    chunks: list[tuple[float, np.ndarray]] = []
    if len(audio) <= chunk_len:
        chunks.append((0.0, audio))
    else:
        pos = 0
        while pos < len(audio):
            chunks.append((pos / sr, audio[pos : pos + chunk_len]))
            pos += chunk_len - overlap

    merged: list[dict] = []
    for offset_sec, chunk in chunks:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes((np.clip(chunk, -1.0, 1.0) * 32767).astype(np.int16).tobytes())
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        res = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            params={"key": api_key},
            json={
                "contents": [{"parts": [{"text": prompt}, {"inlineData": {"mimeType": "audio/wav", "data": b64}}]}],
                "generationConfig": {"responseMimeType": "application/json"},
            },
            timeout=120.0,
        )
        res.raise_for_status()
        data = json.loads(res.json()["candidates"][0]["content"]["parts"][0]["text"])
        for s in data.get("segments", []):
            txt = str(s.get("text", "")).strip()
            if not txt:
                continue
            start = float(s.get("start", 0.0)) + offset_sec
            end = float(s.get("end", 0.0)) + offset_sec
            if merged and start < merged[-1]["end"] - 1.0 and txt == merged[-1]["text"]:
                continue
            merged.append({"start": start, "end": end, "text": txt})
    return " ".join(s["text"] for s in merged), merged


def transcribe_audio_file(
    audio_path: str,
    language: str,
    on_progress=None,
    subject: str | None = None,
    classroom_name: str | None = None,
) -> tuple[str, list[dict]]:
    """Transcribe audio with Gemini for ur/ur-en/ur-Latn (when TRANSCRIBER=gemini) with Whisper fallback."""
    if TRANSCRIBER == "gemini" and language in {"ur", "ur-en", "ur-Latn"}:
        try:
            return transcribe_with_gemini(audio_path, language, subject=subject, classroom_name=classroom_name)
        except Exception:
            logger.exception("Gemini transcription failed; falling back to Whisper")
    model = _get_model()
    audio = _decode_audio_16k_mono(audio_path)
    whisper_lang = "en" if language == "en" else None
    initial_prompt = (
        "Lecture in Urdu and English mixed speech."
        if language in {"ur-en", "ur-Latn"}
        else None
    )
    raw_segments, info = model.transcribe(
        audio,
        language=whisper_lang,
        task="transcribe",
        initial_prompt=initial_prompt,
        vad_filter=True,
    )
    duration = getattr(info, "duration", 0.0) or 0.0
    segments: list[dict] = []
    for seg in raw_segments:
        text = seg.text.strip()
        if text:
            segments.append({"start": float(seg.start), "end": float(seg.end), "text": text})
        if on_progress and duration > 0:
            pct = min(99, max(1, int((seg.end / duration) * 100)))
            on_progress(pct)
    full_text = " ".join(seg["text"] for seg in segments)
    return full_text, segments


def recover_stuck_jobs(session_factory: sessionmaker = SessionLocal) -> int:
    """Recover lectures stuck in pending/processing after a restart."""
    db = session_factory()
    try:
        stuck = (
            db.query(Lecture)
            .filter(Lecture.status.in_(["pending", "processing"]))
            .all()
        )
        for lec in stuck:
            if lec.transcript_text or lec.segments:
                lec.status = "completed"
                lec.progress_percent = 100
                lec.error_message = None
            else:
                lec.status = "failed"
                lec.error_message = "Interrupted by server restart; please retry."
        if stuck:
            db.commit()
        return len(stuck)
    finally:
        db.close()


def run_transcription_job(lecture_id: int, session_factory: sessionmaker = SessionLocal) -> None:
    """Background task to transcribe a lecture without modifying original audio."""
    db = session_factory()
    try:
        lecture = db.get(Lecture, lecture_id)
        if not lecture or not lecture.audio_path:
            return
        lecture.status = "processing"
        lecture.progress_percent = 0
        lecture.error_message = None
        db.commit()

        def _update_progress(pct: int) -> None:
            if pct > lecture.progress_percent:
                lecture.progress_percent = pct
                db.commit()

        full_text, segments = transcribe_audio_file(
            lecture.audio_path, lecture.language, on_progress=_update_progress
        )
        lecture.transcript_text = full_text
        for seg in segments:
            db.add(
                TranscriptSegment(
                    lecture_id=lecture.id,
                    start_time=seg["start"],
                    end_time=seg["end"],
                    text=seg["text"],
                )
            )
        lecture.progress_percent = 100
        lecture.status = "completed"
        db.commit()
    except Exception as exc:
        logger.exception("Transcription failed for lecture_id=%s", lecture_id)
        db.rollback()
        lecture = db.get(Lecture, lecture_id)
        if lecture:
            lecture.status = "failed"
            lecture.error_message = str(exc)
            db.commit()
    finally:
        db.close()
