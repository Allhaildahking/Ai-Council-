from fastapi.testclient import TestClient

from app import auth, main


def test_neon_auth_me_requires_bearer_token(monkeypatch):
    monkeypatch.setenv("NEON_AUTH_URL", "https://auth.example.test/project/auth")
    monkeypatch.setenv("NEON_AUTH_JWKS_URL", "https://auth.example.test/project/auth/.well-known/jwks.json")
    response = TestClient(main.app).get("/api/v1/auth/me")
    assert response.status_code == 401


def test_neon_auth_me_fails_closed_when_not_configured(monkeypatch):
    monkeypatch.delenv("NEON_AUTH_URL", raising=False)
    monkeypatch.delenv("NEON_AUTH_JWKS_URL", raising=False)
    response = TestClient(main.app).get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer fake-token"},
    )
    assert response.status_code == 503


def test_neon_auth_me_rejects_malformed_token(monkeypatch):
    monkeypatch.setenv("NEON_AUTH_URL", "https://auth.example.test/project/auth")
    monkeypatch.setenv("NEON_AUTH_JWKS_URL", "https://auth.example.test/project/auth/.well-known/jwks.json")

    async def fake_fetch_jwks(_url):
        return {"keys": []}

    monkeypatch.setattr(auth, "_fetch_jwks", fake_fetch_jwks)
    response = TestClient(main.app).get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not.a.jwt"},
    )
    assert response.status_code == 401


def test_neon_auth_issuer_must_be_https():
    try:
        auth._issuer_from_auth_url("http://auth.example.test/auth")
    except ValueError:
        pass
    else:
        raise AssertionError("HTTP auth URLs must be rejected.")


def test_neon_auth_token_rejects_non_rs256_header():
    import base64
    import json

    def encode(value):
        return base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip("=")

    token = ".".join([
        encode({"alg": "none", "kid": "test"}),
        encode({"sub": "00000000-0000-0000-0000-000000000001"}),
        "AA",
    ])
    try:
        auth.verify_neon_token(token, {"keys": []}, "https://auth.example.test")
    except ValueError:
        pass
    else:
        raise AssertionError("Unsigned JWTs must be rejected.")
