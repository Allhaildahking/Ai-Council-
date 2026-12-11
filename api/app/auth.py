"""Neon Managed Better Auth JWT verification for FastAPI."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from fastapi import HTTPException, Request

_JWKS_CACHE: dict[str, Any] = {"keys": None, "expires_at": 0.0}
_JWKS_LOCK = asyncio.Lock()
_JWKS_TTL_SECONDS = 300
_SHA256_DIGEST_INFO = bytes.fromhex("3031300d060960864801650304020105000420")


def _b64url_decode(value: str) -> bytes:
    if not value or len(value) > 16_384:
        raise ValueError("Invalid JWT segment.")
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _issuer_from_auth_url(auth_url: str) -> str:
    parsed = urlsplit(auth_url)
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        raise ValueError("NEON_AUTH_URL must be an HTTPS URL.")
    return f"{parsed.scheme}://{parsed.netloc}"


def _verify_rs256(signing_input: bytes, signature: bytes, jwk: dict[str, Any]) -> bool:
    if jwk.get("kty") != "RSA" or jwk.get("use", "sig") != "sig":
        return False
    try:
        modulus = int.from_bytes(_b64url_decode(jwk["n"]), "big")
        exponent = int.from_bytes(_b64url_decode(jwk["e"]), "big")
    except (KeyError, TypeError, ValueError):
        return False
    if modulus.bit_length() < 2048 or exponent < 3 or exponent % 2 == 0:
        return False
    size = (modulus.bit_length() + 7) // 8
    if len(signature) != size:
        return False
    signature_int = int.from_bytes(signature, "big")
    if signature_int >= modulus:
        return False
    encoded = pow(signature_int, exponent, modulus).to_bytes(size, "big")
    digest_info = _SHA256_DIGEST_INFO + hashlib.sha256(signing_input).digest()
    padding_length = size - len(digest_info) - 3
    if padding_length < 8:
        return False
    expected = b"\x00\x01" + (b"\xff" * padding_length) + b"\x00" + digest_info
    return hmac.compare_digest(encoded, expected)


def verify_neon_token(token: str, jwks: dict[str, Any], issuer: str, now: float | None = None) -> dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Malformed bearer token.")
    try:
        header = json.loads(_b64url_decode(parts[0]))
        claims = json.loads(_b64url_decode(parts[1]))
        signature = _b64url_decode(parts[2])
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError("Malformed bearer token.") from exc
    if not isinstance(header, dict) or not isinstance(claims, dict):
        raise ValueError("Malformed bearer token.")
    if header.get("alg") != "RS256" or not isinstance(header.get("kid"), str):
        raise ValueError("Unsupported bearer token.")
    key = next((item for item in jwks.get("keys", []) if item.get("kid") == header["kid"]), None)
    if not key or not _verify_rs256(f"{parts[0]}.{parts[1]}".encode("ascii"), signature, key):
        raise ValueError("Invalid bearer token signature.")
    if claims.get("iss") != issuer or not isinstance(claims.get("sub"), str):
        raise ValueError("Invalid bearer token issuer or subject.")
    try:
        UUID(claims["sub"])
        current = time.time() if now is None else now
        if current >= float(claims["exp"]):
            raise ValueError("Bearer token has expired.")
        if "nbf" in claims and current < float(claims["nbf"]):
            raise ValueError("Bearer token is not active yet.")
        if "iat" in claims and float(claims["iat"]) > current + 60:
            raise ValueError("Bearer token issue time is invalid.")
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Invalid bearer token claims.") from exc
    return claims


async def _fetch_jwks(url: str) -> dict[str, Any]:
    now = time.monotonic()
    if _JWKS_CACHE["keys"] is not None and now < _JWKS_CACHE["expires_at"]:
        return _JWKS_CACHE["keys"]
    async with _JWKS_LOCK:
        now = time.monotonic()
        if _JWKS_CACHE["keys"] is not None and now < _JWKS_CACHE["expires_at"]:
            return _JWKS_CACHE["keys"]
        async with httpx.AsyncClient(timeout=5.0, follow_redirects=False) as client:
            response = await client.get(url, headers={"Accept": "application/json"})
            response.raise_for_status()
            payload = response.json()
        if not isinstance(payload, dict) or not isinstance(payload.get("keys"), list):
            raise RuntimeError("Neon JWKS response has an invalid shape.")
        _JWKS_CACHE["keys"] = payload
        _JWKS_CACHE["expires_at"] = time.monotonic() + _JWKS_TTL_SECONDS
        return payload


async def require_user(request: Request) -> dict[str, Any]:
    auth_url = os.getenv("NEON_AUTH_URL", "").strip()
    jwks_url = os.getenv("NEON_AUTH_JWKS_URL", "").strip()
    if not auth_url or not jwks_url:
        raise HTTPException(status_code=503, detail="Neon authentication is not configured.")
    header = request.headers.get("authorization", "")
    if not header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="A valid Neon session is required.")
    token = header[7:].strip()
    if not token or len(token) > 16_384:
        raise HTTPException(status_code=401, detail="A valid Neon session is required.")
    try:
        issuer = _issuer_from_auth_url(auth_url)
        jwks = await _fetch_jwks(jwks_url)
        return verify_neon_token(token, jwks, issuer)
    except (ValueError, TypeError):
        raise HTTPException(status_code=401, detail="Invalid or expired Neon session.")
    except (httpx.HTTPError, RuntimeError, json.JSONDecodeError):
        raise HTTPException(status_code=503, detail="Unable to verify Neon session right now.")
