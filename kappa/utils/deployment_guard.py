"""Sprint 01 quarantine: no production Kappa business API until authorization is implemented.

Development mode remains local-only by deployment policy. Never publish a development server.
"""


def production_denial(environment: str, method: str, path: str) -> int | None:
    """Only a minimal GET liveness route is exposed outside local development."""
    if environment == "development":
        return None
    if method == "GET" and path == "/healthz":
        return None
    return 503
