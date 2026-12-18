import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from auth import create_access_token, get_db
from database import Base
from main import app
from models import Classroom, Lecture, LectureNote, Membership, TranscriptSegment, User


@pytest.fixture()
def publish_env():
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
    student = User(email="s@example.com", full_name="Student", hashed_password="", role="student")
    db.add_all([teacher, student])
    db.commit()

    classroom = Classroom(name="Math 101", join_code="MATH1010", teacher_id=teacher.id)
    db.add(classroom)
    db.commit()

    db.add(Membership(user_id=student.id, classroom_id=classroom.id, role="student"))
    lecture = Lecture(classroom_id=classroom.id, title="Algebra", language="en", status="completed")
    db.add(lecture)
    db.commit()

    seg = TranscriptSegment(lecture_id=lecture.id, start_time=0.0, end_time=3.0, text="Exam next week.")
    db.add(seg)
    db.commit()

    note = LectureNote(
        lecture_id=lecture.id,
        language="en",
        content_json=json.dumps({"notes": [{"text": "Draft", "segment_id": seg.id}], "announcements": []}),
    )
    db.add(note)
    db.commit()

    ids = (classroom.id, lecture.id, note.id, seg.id)
    t_token = create_access_token(teacher.id, "teacher")
    s_token = create_access_token(student.id, "student")
    db.close()

    with TestClient(app) as client:
        yield client, t_token, s_token, *ids
    app.dependency_overrides.clear()


def test_edit_approve_publish_and_student_visibility(publish_env) -> None:
    client, t_token, s_token, classroom_id, lecture_id, note_id, seg_id = publish_env

    # Unpublished: student sees empty list and 403 on detail
    assert client.get(f"/classrooms/{classroom_id}/lectures", headers={"Authorization": f"Bearer {s_token}"}).json() == []
    assert (
        client.get(
            f"/classrooms/{classroom_id}/lectures/{lecture_id}",
            headers={"Authorization": f"Bearer {s_token}"},
        ).status_code
        == 403
    )

    # Teacher edits notes
    edit_res = client.patch(
        f"/classrooms/{classroom_id}/lectures/{lecture_id}/notes/{note_id}",
        json={
            "notes": [{"text": "Approved note", "segment_id": seg_id}],
            "announcements": [{"type": "exam", "text": "Exam next week", "segment_id": seg_id}],
        },
        headers={"Authorization": f"Bearer {t_token}"},
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["notes"][0]["text"] == "Approved note"

    # Teacher approves & publishes
    pub_res = client.post(
        f"/classrooms/{classroom_id}/lectures/{lecture_id}/publish",
        headers={"Authorization": f"Bearer {t_token}"},
    )
    assert pub_res.status_code == 200
    assert pub_res.json()["is_published"] is True

    # Student now sees published lecture
    list_res = client.get(f"/classrooms/{classroom_id}/lectures", headers={"Authorization": f"Bearer {s_token}"})
    assert len(list_res.json()) == 1
    assert (
        client.get(
            f"/classrooms/{classroom_id}/lectures/{lecture_id}",
            headers={"Authorization": f"Bearer {s_token}"},
        ).status_code
        == 200
    )
