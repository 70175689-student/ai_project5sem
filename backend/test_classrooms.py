import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from auth import get_db
from database import Base
from main import app


@pytest.fixture()
def client() -> TestClient:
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


def _register_and_login(client: TestClient, email: str, role: str) -> str:
    client.post(
        "/auth/register",
        json={"email": email, "full_name": email.split("@")[0], "password": "secret", "role": role},
    )
    res = client.post("/auth/login", json={"email": email, "password": "secret"})
    return res.json()["access_token"]


def test_teacher_creates_classroom_and_student_joins(client: TestClient) -> None:
    teacher_token = _register_and_login(client, "t1@example.com", "teacher")
    student_token = _register_and_login(client, "s1@example.com", "student")

    create_res = client.post(
        "/classrooms",
        json={"name": "Biology 101", "subject": "Biology"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert create_res.status_code == 201
    classroom = create_res.json()
    assert len(classroom["join_code"]) == 8

    join_res = client.post(
        "/classrooms/join",
        json={"join_code": classroom["join_code"]},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert join_res.status_code == 201
    assert join_res.json()["classroom_id"] == classroom["id"]

    get_res = client.get(
        f"/classrooms/{classroom['id']}",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert get_res.status_code == 200


def test_block_access_to_other_classrooms(client: TestClient) -> None:
    t1_token = _register_and_login(client, "t1@example.com", "teacher")
    t2_token = _register_and_login(client, "t2@example.com", "teacher")
    outsider_token = _register_and_login(client, "outsider@example.com", "student")

    create_res = client.post(
        "/classrooms",
        json={"name": "Chemistry 101"},
        headers={"Authorization": f"Bearer {t1_token}"},
    )
    classroom_id = create_res.json()["id"]

    assert (
        client.get(f"/classrooms/{classroom_id}", headers={"Authorization": f"Bearer {outsider_token}"}).status_code
        == 403
    )
    assert (
        client.get(f"/classrooms/{classroom_id}", headers={"Authorization": f"Bearer {t2_token}"}).status_code
        == 403
    )
    assert (
        client.post("/classrooms", json={"name": "Hack"}, headers={"Authorization": f"Bearer {outsider_token}"}).status_code
        == 403
    )
