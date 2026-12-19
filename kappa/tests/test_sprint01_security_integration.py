"""Full-repository integration tests. Run in an isolated checkout with synthetic data only."""
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from kappa.config import config
from kappa.main import app
from kappa.utils.security import JWTManager, SecurityManager


@pytest.mark.parametrize("method,path", [
    ("GET", "/api/kappa/audit-log"), ("GET", "/api/kappa/health"),
    ("POST", "/api/kappa/memory/save"), ("POST", "/api/kappa/query"),
    ("GET", "/docs"), ("GET", "/openapi.json"),
])
def test_real_asgi_app_is_quarantined(monkeypatch, method, path):
    monkeypatch.setattr(config, "environment", "production")
    with TestClient(app) as client:
        response = client.request(method, path)
        assert response.status_code == 503
        assert response.json() == {"error": "Kappa unavailable in production"}
        assert client.get("/healthz").json() == {"status": "ok"}


def test_token_subject_is_bound_to_claimed_user():
    manager = SecurityManager()
    token = manager.jwt_manager.create_token("operator_a")
    assert manager.validate_request(token, "operator_a", "/query", "test")[0]
    assert not manager.validate_request(token, "operator_b", "/query", "test")[0]


@pytest.mark.parametrize("change", ["missing_exp", "wrong_type", "expired"])
def test_token_claims_fail_closed(change):
    manager = JWTManager(secret="unit-test-only-not-a-real-secret")
    now = datetime.now(timezone.utc)
    payload = {"user_id": "operator", "iat": now, "exp": now + timedelta(minutes=5), "type": "access"}
    if change == "missing_exp":
        del payload["exp"]
    elif change == "wrong_type":
        payload["type"] = "refresh"
    else:
        payload["exp"] = now - timedelta(minutes=1)
    token = jwt.encode(payload, manager.secret, algorithm="HS256")
    assert manager.verify_token(token) == (False, None)
