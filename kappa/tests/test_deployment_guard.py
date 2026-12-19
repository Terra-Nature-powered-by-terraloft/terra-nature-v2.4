import pytest
from kappa.utils.deployment_guard import production_denial


@pytest.mark.parametrize("method,path", [
    ("GET", "/"), ("GET", "/docs"), ("GET", "/openapi.json"),
    ("GET", "/api/kappa/health"), ("POST", "/api/kappa/query"),
    ("POST", "/api/kappa/validate"), ("POST", "/api/kappa/memory/save"),
    ("GET", "/api/kappa/memory/example"), ("GET", "/api/kappa/audit-log"),
    ("GET", "/api/kappa/memory-summary"), ("POST", "/api/kappa/listen"),
    ("POST", "/api/kappa/vision"), ("POST", "/api/kappa/speak"),
    ("OPTIONS", "/api/kappa/query"), ("POST", "/healthz"),
    ("GET", "/healthz/"), ("GET", "/unknown"),
])
def test_production_denies_everything_except_liveness(method, path):
    assert production_denial("production", method, path) == 503


def test_minimal_liveness():
    assert production_denial("production", "GET", "/healthz") is None


def test_local_development_remains_available():
    assert production_denial("development", "POST", "/api/kappa/query") is None


def test_unknown_environment_fails_closed():
    assert production_denial("staging", "GET", "/api/kappa/audit-log") == 503
