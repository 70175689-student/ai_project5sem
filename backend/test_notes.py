import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import notes as notes_service
from auth import get_db
from database import Base
from main import app
from models import Classroom, Lecture, TranscriptSegment, User


@pytest.fixture()
def setup_lecture():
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

    db = TestingSession()
    teacher = User(email="t@example.com", full_name="Teacher", hashed_password="", role="teacher")
    db.add(teacher)
    db.commit()
    classroom = Classroom(name="CS101", join_code="CS101ABC", teacher_id=teacher.id)
    db.add(classroom)
    db.commit()
    lecture = Lecture(classroom_id=classroom.id, title="Intro", language="ur-en", status="completed")
    db.add(lecture)
    db.commit()
    seg = TranscriptSegment(
        lecture_id=lecture.id,
        start_time=0.0,
        end_time=4.0,
        text="Kal quiz hoga aur Friday ko assignment deadline hai.",
    )
    db.add(seg)
    db.commit()
    seg_id = seg.id
    classroom_id = classroom.id
    lecture_id = lecture.id
    teacher_id = teacher.id
    db.close()

    from auth import create_access_token

    token = create_access_token(teacher_id, "teacher")
    with TestClient(app) as client:
        yield client, token, classroom_id, lecture_id, seg_id
    app.dependency_overrides.clear()


def test_generate_notes_with_valid_citations(setup_lecture, monkeypatch: pytest.MonkeyPatch) -> None:
    client, token, classroom_id, lecture_id, seg_id = setup_lecture

    def fake_llm(segments, output_language):
        assert output_language == "ur-Latn"
        return notes_service.GeneratedNotes(
            notes=[notes_service.NotePoint(text="Quiz kal hoga.", segment_id=seg_id)],
            announcements=[
                notes_service.Announcement(type="quiz", text="Kal quiz hai", segment_id=seg_id),
                notes_service.Announcement(type="deadline", text="Friday assignment deadline", segment_id=seg_id),
            ],
        )

    monkeypatch.setattr(notes_service, "call_llm_for_notes", fake_llm)
    res = client.post(
        f"/classrooms/{classroom_id}/lectures/{lecture_id}/notes",
        json={"language": "ur-Latn"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 201
    body = res.json()
    assert len(body["notes"]) == 1
    assert body["announcements"][0]["type"] == "quiz"


def test_reject_invalid_citation(setup_lecture, monkeypatch: pytest.MonkeyPatch) -> None:
    client, token, classroom_id, lecture_id, _ = setup_lecture

    def fake_llm_bad(segments, output_language):
        return notes_service.GeneratedNotes(
            notes=[notes_service.NotePoint(text="Hallucinated", segment_id=99999)],
            announcements=[],
        )

    monkeypatch.setattr(notes_service, "call_llm_for_notes", fake_llm_bad)
    res = client.post(
        f"/classrooms/{classroom_id}/lectures/{lecture_id}/notes",
        json={"language": "en"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 422
