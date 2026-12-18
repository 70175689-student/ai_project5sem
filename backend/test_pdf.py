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
from notes import Announcement, DefinitionItem, ExampleItem, GeneratedNotes, NotePoint, NoteSection
from pdf_export import build_notes_pdf


def test_build_english_and_urdu_pdfs() -> None:
    en_notes = GeneratedNotes(
        title="Spoken English",
        main_topic="Importance of Spoken English",
        introduction="Overview of why spoken English matters.",
        sections=[NoteSection(heading="Key Ideas", subheading="Global Use", points=[NotePoint(text="Spoken worldwide", segment_id=1)])],
        definitions=[DefinitionItem(term="Fluency", definition="Speaking smoothly", segment_id=1)],
        examples=[ExampleItem(title="Daily Practice", description="Speak 10 mins daily", segment_id=1)],
        summary="Practice daily.",
        revision_points=[NotePoint(text="Review vocabulary", segment_id=1)],
        announcements=[Announcement(type="quiz", text="Quiz on Friday", date="Friday", segment_id=1)],
    )
    en_bytes, en_pages = build_notes_pdf(en_notes, "English 101", "Spoken English", "2026-12-16", "en")
    assert en_bytes.startswith(b"%PDF")
    assert en_pages >= 2

    ur_notes = GeneratedNotes(
        title="اردو لیکچر",
        main_topic="اہم نکات",
        sections=[NoteSection(heading="خلاصہ", points=[NotePoint(text="آج ہم نے انگریزی بول چال سیکھی۔", segment_id=1)])],
    )
    ur_bytes, ur_pages = build_notes_pdf(ur_notes, "Urdu 101", "اردو لیکچر", "2026-12-16", "ur")
    assert ur_bytes.startswith(b"%PDF")
    assert ur_pages >= 1

    from i18n import get_labels

    assert get_labels("ur")["important_announcements"] == "اہم اعلانات"
    assert get_labels("ur-Latn")["summary"] == "Khulasa"


def test_pdf_endpoint_access_control() -> None:
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine)
    app.dependency_overrides[get_db] = lambda: TestingSession()

    db = TestingSession()
    teacher = User(email="t@example.com", full_name="T", hashed_password="", role="teacher")
    student = User(email="s@example.com", full_name="S", hashed_password="", role="student")
    db.add_all([teacher, student])
    db.commit()
    c = Classroom(name="C1", join_code="C1CODE", teacher_id=teacher.id)
    db.add(c)
    db.commit()
    db.add(Membership(user_id=student.id, classroom_id=c.id, role="student"))
    lec = Lecture(classroom_id=c.id, title="L1", language="en", status="completed", is_published=False, transcript_text="SECRET_TRANSCRIPT")
    db.add(lec)
    db.commit()
    seg = TranscriptSegment(lecture_id=lec.id, start_time=0.0, end_time=1.0, text="SECRET_TRANSCRIPT")
    db.add(seg)
    db.commit()
    db.add(LectureNote(lecture_id=lec.id, language="en", content_json=json.dumps({"title": "L1", "notes": [{"text": "Point", "segment_id": seg.id}]})))
    db.commit()
    t_tok = create_access_token(teacher.id, "teacher")
    s_tok = create_access_token(student.id, "student")
    cid, lid = c.id, lec.id
    db.close()

    with TestClient(app) as client:
        assert client.get(f"/classrooms/{cid}/lectures/{lid}/notes/pdf", headers={"Authorization": f"Bearer {s_tok}"}).status_code == 403
        res = client.get(f"/classrooms/{cid}/lectures/{lid}/notes/pdf", headers={"Authorization": f"Bearer {t_tok}"})
        assert res.status_code == 200
        assert res.headers["content-type"] == "application/pdf"
    app.dependency_overrides.clear()
