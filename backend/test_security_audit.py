from fastapi.testclient import TestClient

import main
from auth import JWT_SECRET_KEY


def test_jwt_secret_length() -> None:
    assert len(JWT_SECRET_KEY.encode("utf-8")) >= 32


def test_cors_headers() -> None:
    with TestClient(main.app) as client:
        res = client.options(
            "/health",
            headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
        )
        assert res.status_code == 200
        assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_rate_limit(monkeypatch) -> None:
    monkeypatch.setattr(main, "RATE_LIMIT_PER_MINUTE", 2)
    main._RATE_BUCKETS.clear()
    with TestClient(main.app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/health").status_code == 200
        assert client.get("/health").status_code == 429
    main._RATE_BUCKETS.clear()
