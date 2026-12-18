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


def test_register_and_login_teacher_and_student(client: TestClient) -> None:
    res = client.post(
        "/auth/register",
        json={"email": "t@example.com", "full_name": "Teacher", "password": "secret", "role": "teacher"},
    )
    assert res.status_code == 201
    assert res.json()["role"] == "teacher"

    res = client.post(
        "/auth/register",
        json={"email": "s@example.com", "full_name": "Student", "password": "secret", "role": "student"},
    )
    assert res.status_code == 201
    assert res.json()["role"] == "student"

    login_res = client.post("/auth/login", json={"email": "t@example.com", "password": "secret"})
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]

    me_res = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "t@example.com"


def test_invalid_role_and_bad_login(client: TestClient) -> None:
    res = client.post(
        "/auth/register",
        json={"email": "x@example.com", "full_name": "Admin", "password": "secret", "role": "admin"},
    )
    assert res.status_code == 422

    res = client.post("/auth/login", json={"email": "missing@example.com", "password": "wrong"})
    assert res.status_code == 401


def test_only_admin_can_create_admin(client: TestClient) -> None:
    client.post(
        "/auth/register",
        json={"email": "s@example.com", "full_name": "Student", "password": "secret", "role": "student"},
    )
    s_token = client.post("/auth/login", json={"email": "s@example.com", "password": "secret"}).json()["access_token"]
    assert (
        client.post(
            "/admin/users",
            json={"email": "a2@example.com", "full_name": "Admin2", "password": "secret", "role": "admin"},
            headers={"Authorization": f"Bearer {s_token}"},
        ).status_code
        == 403
    )
    # Account type update allowed, but sending role/admin in PATCH /auth/me is rejected
    ok_res = client.patch(
        "/auth/me",
        json={"account_type": "University student"},
        headers={"Authorization": f"Bearer {s_token}"},
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["account_type"] == "University student"
    assert ok_res.json()["role"] == "student"

    bad_res = client.patch(
        "/auth/me",
        json={"account_type": "Teacher or lecturer", "role": "admin"},
        headers={"Authorization": f"Bearer {s_token}"},
    )
    assert bad_res.status_code == 422
