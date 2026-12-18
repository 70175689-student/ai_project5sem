from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import transcription
from auth import get_db
from database import Base
from main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(transcription, "UPLOAD_DIR", tmp_path)
    import main

    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path)

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _teacher_and_classroom(client: TestClient) -> tuple[str, int]:
    client.post(
        "/auth/register",
        json={"email": "t@example.com", "full_name": "Teacher", "password": "secret", "role": "teacher"},
    )
    token = client.post("/auth/login", json={"email": "t@example.com", "password": "secret"}).json()["access_token"]
    c_res = client.post(
        "/classrooms",
        json={"name": "Urdu-English CS"},
        headers={"Authorization": f"Bearer {token}"},
    )
    return token, c_res.json()["id"]


def test_upload_audio_and_background_transcription(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_transcribe(audio_path: str, language: str, on_progress=None):
        assert Path(audio_path).exists()
        assert language == "ur-en"
        if on_progress:
            on_progress(50)
        return (
            "Aaj hum algorithms parhenge.",
            [{"start": 0.0, "end": 2.5, "text": "Aaj hum algorithms parhenge."}],
        )

    monkeypatch.setattr(transcription, "transcribe_audio_file", fake_transcribe)
    token, classroom_id = _teacher_and_classroom(client)

    res = client.post(
        f"/classrooms/{classroom_id}/lectures/upload",
        data={"title": "Lecture 1", "language": "ur-en"},
        files={"file": ("lecture.mp3", b"fake-mp3-bytes", "audio/mpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 202
    lecture_id = res.json()["id"]

    detail = client.get(
        f"/classrooms/{classroom_id}/lectures/{lecture_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert detail.status_code == 200
    body = detail.json()
    assert body["status"] == "completed"
    assert body["transcript_text"] == "Aaj hum algorithms parhenge."
    assert len(body["segments"]) == 1
    assert body["segments"][0]["end_time"] == 2.5


def test_reject_invalid_format_and_language(client: TestClient) -> None:
    token, classroom_id = _teacher_and_classroom(client)

    bad_ext = client.post(
        f"/classrooms/{classroom_id}/lectures/upload",
        data={"title": "Bad", "language": "ur"},
        files={"file": ("notes.txt", b"hello", "text/plain")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert bad_ext.status_code == 400

    bad_lang = client.post(
        f"/classrooms/{classroom_id}/lectures/upload",
        data={"title": "Bad Lang", "language": "fr"},
        files={"file": ("audio.webm", b"webm-bytes", "audio/webm")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert bad_lang.status_code == 400
