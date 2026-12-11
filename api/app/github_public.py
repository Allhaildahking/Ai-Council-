"""Public-repository GitHub read adapter.

This first adapter deliberately supports public repositories only. It never accepts
credentials or arbitrary API/base URLs. Private repository access requires a future
per-user OAuth flow and durable encrypted token storage.
"""
from __future__ import annotations

import base64
import binascii
import re
from urllib.parse import quote

import httpx

API_ROOT = "https://api.github.com"
TIMEOUT_SECONDS = 8.0
MAX_FILE_BYTES = 64 * 1024
OWNER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")


class GitHubPublicError(Exception):
    """Safe, user-displayable GitHub read error."""


def _validate_repo(owner: str, repository: str) -> None:
    if not isinstance(owner, str) or not OWNER_RE.fullmatch(owner):
        raise GitHubPublicError("Invalid GitHub owner.")
    if not isinstance(repository, str) or not REPO_RE.fullmatch(repository) or repository in {".", ".."}:
        raise GitHubPublicError("Invalid GitHub repository name.")


def _request(path: str) -> dict:
    try:
        response = httpx.get(
            f"{API_ROOT}{path}",
            headers={
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "AI-Council-readonly-integration",
            },
            timeout=TIMEOUT_SECONDS,
            follow_redirects=False,
        )
    except httpx.TimeoutException as exc:
        raise GitHubPublicError("GitHub request timed out. Try again shortly.") from exc
    except httpx.RequestError as exc:
        raise GitHubPublicError("GitHub could not be reached.") from exc

    if response.status_code == 404:
        raise GitHubPublicError("Repository or file not found, or it is not public.")
    if response.status_code == 403:
        raise GitHubPublicError("GitHub rate limit or access restriction reached.")
    if response.status_code == 429:
        raise GitHubPublicError("GitHub rate limit reached. Try again later.")
    if response.status_code >= 500:
        raise GitHubPublicError("GitHub is temporarily unavailable.")
    if response.status_code != 200:
        raise GitHubPublicError(f"GitHub returned HTTP {response.status_code}.")
    try:
        payload = response.json()
    except ValueError as exc:
        raise GitHubPublicError("GitHub returned an invalid response.") from exc
    if not isinstance(payload, dict):
        raise GitHubPublicError("GitHub returned an unexpected response.")
    return payload


def get_public_repository(owner: str, repository: str) -> dict:
    """Return a minimal metadata view of a public repository."""
    _validate_repo(owner, repository)
    payload = _request(f"/repos/{quote(owner, safe='')}/{quote(repository, safe='')}")
    if payload.get("private") is True:
        raise GitHubPublicError("Private repositories are not supported by this connection.")
    return {
        "full_name": payload.get("full_name"),
        "description": payload.get("description"),
        "default_branch": payload.get("default_branch"),
        "html_url": payload.get("html_url"),
        "language": payload.get("language"),
        "stargazers_count": payload.get("stargazers_count"),
        "forks_count": payload.get("forks_count"),
        "open_issues_count": payload.get("open_issues_count"),
        "updated_at": payload.get("updated_at"),
        "visibility": payload.get("visibility", "public"),
    }


def read_public_file(owner: str, repository: str, path: str, ref: str | None = None) -> dict:
    """Read one bounded UTF-8 text file from a public repository."""
    _validate_repo(owner, repository)
    if not isinstance(path, str) or not path.strip() or len(path) > 500:
        raise GitHubPublicError("A repository-relative file path is required.")
    normalized = path.strip().replace("\\", "/")
    segments = normalized.split("/")
    if normalized.startswith("/") or any(part in {"", ".", ".."} for part in segments):
        raise GitHubPublicError("Invalid repository-relative file path.")
    if ref is not None and (not isinstance(ref, str) or not ref.strip() or len(ref) > 200):
        raise GitHubPublicError("Invalid Git ref.")
    encoded_path = "/".join(quote(part, safe="") for part in segments)
    query = f"?ref={quote(ref, safe='')}" if ref else ""
    payload = _request(
        f"/repos/{quote(owner, safe='')}/{quote(repository, safe='')}/contents/{encoded_path}{query}"
    )
    if payload.get("type") != "file" or payload.get("encoding") != "base64":
        raise GitHubPublicError("The selected path is not a supported text file.")
    encoded = payload.get("content")
    if not isinstance(encoded, str):
        raise GitHubPublicError("GitHub did not return file content.")
    try:
        raw = base64.b64decode(encoded, validate=False)
    except (ValueError, binascii.Error) as exc:
        raise GitHubPublicError("GitHub returned invalid file content.") from exc
    if len(raw) > MAX_FILE_BYTES:
        raise GitHubPublicError("File is larger than the 64 KiB read limit.")
    try:
        content = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise GitHubPublicError("Binary or non-UTF-8 files are not supported.") from exc
    return {
        "repository": f"{owner}/{repository}",
        "path": payload.get("path", path),
        "ref": ref,
        "size": len(raw),
        "content": content,
        "html_url": payload.get("html_url"),
    }
