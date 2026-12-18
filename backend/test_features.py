import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import notes as notes_service
from auth import create_access_token, get_db
from database import Base
from main import app
from models import Classroom, Lecture, LectureNote, Membership, TranscriptSegment, User


@pytest.fixture()
def env():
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
    admin = User(email="admin@example.com", full_name="Admin", hashed_password="", role="admin")
    teacher = User(email="t@example.com", full_name="Teacher", hashed_password="", role="teacher")
    student = User(email="s@example.com", full_name="Student", hashed_password="", role="student")
    db.add_all([admin, teacher, student])
    db.commit()

    classroom = Classroom(name="CS101", join_code="CS101XYZ", teacher_id=teacher.id)
    db.add(classroom)
    db.commit()
    db.add(Membership(user_id=student.id, classroom_id=classroom.id, role="student"))

    lecture = Lecture(
        classroom_id=classroom.id,
        title="Recursion",
        language="en",
        status="completed",
        is_published=True,
        transcript_text="Recursion calls itself. Quiz on Monday.",
    )
    db.add(lecture)
    db.commit()

    seg = TranscriptSegment(
        lecture_id=lecture.id,
        start_time=0.0,
        end_time=5.0,
        text="Recursion calls itself. Quiz on Monday.",
    )
    db.add(seg)
    db.commit()

    db.add(
        LectureNote(
            lecture_id=lecture.id,
            language="en",
            content_json=json.dumps(
                {
                    "notes": [{"text": "Recursion calls itself.", "segment_id": seg.id}],
                    "announcements": [{"type": "quiz", "text": "Quiz on Monday", "segment_id": seg.id}],
                }
            ),
        )
    )
    db.commit()

    ids = (classroom.id, lecture.id, seg.id)
    tokens = (
        create_access_token(admin.id, "admin"),
        create_access_token(student.id, "student"),
    )
    db.close()

    with TestClient(app) as client:
        yield client, *tokens, *ids
    app.dependency_overrides.clear()


def test_search_and_announcements(env) -> None:
    client, _admin_token, s_token, classroom_id, lecture_id, _seg_id = env

    search_res = client.get(
        f"/classrooms/{classroom_id}/search?q=Recursion",
        headers={"Authorization": f"Bearer {s_token}"},
    )
    assert search_res.status_code == 200
    assert search_res.json()[0]["lecture_id"] == lecture_id

    ann_res = client.get(
        f"/classrooms/{classroom_id}/announcements",
        headers={"Authorization": f"Bearer {s_token}"},
    )
    assert ann_res.status_code == 200
    assert ann_res.json()[0]["type"] == "quiz"


def test_chatbot_and_study_pack(env, monkeypatch: pytest.MonkeyPatch) -> None:
    client, _admin_token, s_token, classroom_id, lecture_id, seg_id = env

    monkeypatch.setattr(
        notes_service,
        "call_llm_for_chat",
        lambda segs, q, lang: notes_service.ChatAnswer(answer="It calls itself.", citations=[seg_id]),
    )
    chat_res = client.post(
        f"/classrooms/{classroom_id}/lectures/{lecture_id}/chat",
        json={"question": "What is recursion?", "language": "en"},
        headers={"Authorization": f"Bearer {s_token}"},
    )
    assert chat_res.status_code == 200
    assert chat_res.json()["citations"] == [seg_id]

    monkeypatch.setattr(
        notes_service,
        "call_llm_for_study_pack",
        lambda segs, lang: notes_service.StudyPack(
            mcqs=[notes_service.MCQ(question="Q?", options=["A", "B", "C", "D"], correct_index=0, segment_id=seg_id)],
            flashcards=[notes_service.Flashcard(front="Recursion", back="Calls itself", segment_id=seg_id)],
            revision_questions=[notes_service.RevisionQuestion(question="Define?", answer="Calls itself", segment_id=seg_id)],
        ),
    )
    pack_res = client.post(
        f"/classrooms/{classroom_id}/lectures/{lecture_id}/study-pack",
        json={"language": "en"},
        headers={"Authorization": f"Bearer {s_token}"},
    )
    assert pack_res.status_code == 200
    assert len(pack_res.json()["mcqs"]) == 1
    assert len(pack_res.json()["flashcards"]) == 1
    assert len(pack_res.json()["revision_questions"]) == 1


def test_admin_endpoints(env) -> None:
    client, admin_token, s_token, _classroom_id, _lecture_id, _seg_id = env
    assert client.get("/admin/users", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 200
    assert client.get("/admin/classrooms", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 200
    assert client.get("/admin/users", headers={"Authorization": f"Bearer {s_token}"}).status_code == 403


def test_private_study_files(env, tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    import main

    monkeypatch.setattr(main, "STUDY_UPLOAD_DIR", tmp_path)
    client, admin_token, s_token, _classroom_id, _lecture_id, _seg_id = env

    up = client.post(
        "/study-files",
        files={"file": ("notes.txt", b"my private notes", "text/plain")},
        headers={"Authorization": f"Bearer {s_token}"},
    )
    assert up.status_code == 201
    fid = up.json()["id"]

    assert client.get("/study-files", headers={"Authorization": f"Bearer {s_token}"}).json()[0]["id"] == fid
    assert client.get(f"/study-files/{fid}", headers={"Authorization": f"Bearer {s_token}"}).status_code == 200
    assert client.get(f"/study-files/{fid}", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 403
