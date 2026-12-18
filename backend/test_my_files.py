import io
from pathlib import Path

import docx
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import main
from auth import create_access_token, get_db
from database import Base
from models import User


@pytest.fixture()
def my_files_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(main, "STUDY_UPLOAD_DIR", tmp_path)
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine)
    main.app.dependency_overrides[get_db] = lambda: TestingSession()

    db = TestingSession()
    u1 = User(email="u1@example.com", full_name="U1", hashed_password="", role="student")
    u2 = User(email="u2@example.com", full_name="U2", hashed_password="", role="student")
    db.add_all([u1, u2])
    db.commit()
    t1 = create_access_token(u1.id, "student")
    t2 = create_access_token(u2.id, "student")
    db.close()

    with TestClient(main.app) as client:
        yield client, t1, t2
    main.app.dependency_overrides.clear()


def test_my_files_upload_types_bad_files_and_permissions(my_files_env) -> None:
    client, t1, t2 = my_files_env

    # TXT
    r_txt = client.post(
        "/my-files/upload",
        data={"action": "notes", "language": "en"},
        files={"file": ("doc.txt", b"Hello Classmate AI", "text/plain")},
        headers={"Authorization": f"Bearer {t1}"},
    )
    assert r_txt.status_code == 201
    assert r_txt.json()["original_text"] == "Hello Classmate AI"
    fid = r_txt.json()["id"]

    # DOCX
    doc = docx.Document()
    doc.add_paragraph("DOCX paragraph")
    buf_docx = io.BytesIO()
    doc.save(buf_docx)
    r_docx = client.post(
        "/my-files/upload",
        data={"action": "notes", "language": "en"},
        files={"file": ("doc.docx", buf_docx.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        headers={"Authorization": f"Bearer {t1}"},
    )
    assert r_docx.status_code == 201
    assert "DOCX paragraph" in r_docx.json()["original_text"]

    # PDF
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf_pdf = io.BytesIO()
    writer.write(buf_pdf)
    r_pdf = client.post(
        "/my-files/upload",
        data={"action": "notes", "language": "en"},
        files={"file": ("doc.pdf", buf_pdf.getvalue(), "application/pdf")},
        headers={"Authorization": f"Bearer {t1}"},
    )
    assert r_pdf.status_code == 201

    # Bad extension & fake PDF
    assert client.post("/my-files/upload", files={"file": ("bad.exe", b"mz", "application/octet-stream")}, headers={"Authorization": f"Bearer {t1}"}).status_code == 400
    assert client.post("/my-files/upload", files={"file": ("fake.pdf", b"not-a-pdf", "application/pdf")}, headers={"Authorization": f"Bearer {t1}"}).status_code == 400

    # Owner-only permissions
    assert client.get(f"/study-files/{fid}", headers={"Authorization": f"Bearer {t2}"}).status_code == 403
    assert client.delete(f"/study-files/{fid}", headers={"Authorization": f"Bearer {t2}"}).status_code == 403
    assert client.delete(f"/study-files/{fid}", headers={"Authorization": f"Bearer {t1}"}).status_code == 204
