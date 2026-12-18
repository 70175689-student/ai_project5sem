import json
from pathlib import Path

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
def delete_env(tmp_path: Path):
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine)
    app.dependency_overrides[get_db] = lambda: TestingSession()

    db = TestingSession()
    t1 = User(email="t1@example.com", full_name="T1", hashed_password="", role="teacher")
    t2 = User(email="t2@example.com", full_name="T2", hashed_password="", role="teacher")
    s1 = User(email="s1@example.com", full_name="S1", hashed_password="", role="student")
    db.add_all([t1, t2, s1])
    db.commit()

    c = Classroom(name="Physics", join_code="PHYS1234", teacher_id=t1.id)
    db.add(c)
    db.commit()
    db.add(Membership(user_id=s1.id, classroom_id=c.id, role="student"))

    audio = tmp_path / "lec.webm"
    audio.write_bytes(b"audio-bytes")
    lec = Lecture(classroom_id=c.id, title="Optics", language="en", status="completed", audio_path=str(audio))
    db.add(lec)
    db.commit()
    seg = TranscriptSegment(lecture_id=lec.id, start_time=0.0, end_time=2.0, text="Light travels fast.")
    db.add(seg)
    db.commit()
    note = LectureNote(
        lecture_id=lec.id,
        language="en",
        content_json=json.dumps({"title": "Optics", "notes": [{"text": "Draft", "segment_id": seg.id}]}),
    )
    db.add(note)
    db.commit()

    ids = (c.id, lec.id, note.id, seg.id, s1.id)
    tokens = (
        create_access_token(t1.id, "teacher"),
        create_access_token(t2.id, "teacher"),
        create_access_token(s1.id, "student"),
    )
    db.close()

    with TestClient(app) as client:
        yield client, *tokens, *ids, audio
    app.dependency_overrides.clear()


def test_delete_permissions_and_file_cleanup(delete_env) -> None:
    client, t1_tok, t2_tok, s1_tok, cid, lid, nid, sid, s1_id, audio = delete_env

    # Student and other teacher blocked
    assert client.delete(f"/classrooms/{cid}/lectures/{lid}", headers={"Authorization": f"Bearer {s1_tok}"}).status_code == 403
    assert client.delete(f"/classrooms/{cid}/lectures/{lid}", headers={"Authorization": f"Bearer {t2_tok}"}).status_code == 403
    assert client.delete(f"/classrooms/{cid}", headers={"Authorization": f"Bearer {s1_tok}"}).status_code == 403
    assert client.delete(f"/classrooms/{cid}", headers={"Authorization": f"Bearer {t2_tok}"}).status_code == 403

    # Teacher edits structured note
    edit_res = client.patch(
        f"/classrooms/{cid}/lectures/{lid}/notes/{nid}",
        json={"title": "Edited Optics", "notes": [{"text": "Edited by teacher", "segment_id": sid}]},
        headers={"Authorization": f"Bearer {t1_tok}"},
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["title"] == "Edited Optics"

    # Owning teacher deletes lecture -> audio file removed from disk
    assert audio.exists()
    assert client.delete(f"/classrooms/{cid}/lectures/{lid}", headers={"Authorization": f"Bearer {t1_tok}"}).status_code == 204
    assert not audio.exists()

    # Student leaves classroom, then teacher deletes classroom
    assert client.post(f"/classrooms/{cid}/leave", headers={"Authorization": f"Bearer {s1_tok}"}).status_code == 204
    assert client.delete(f"/classrooms/{cid}", headers={"Authorization": f"Bearer {t1_tok}"}).status_code == 204
