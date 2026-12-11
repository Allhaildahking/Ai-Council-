import base64

import httpx
import pytest

from app.github_public import GitHubPublicError, get_public_repository, read_public_file


def test_public_repository_returns_only_safe_metadata(monkeypatch):
    def fake_get(url, **kwargs):
        assert url == "https://api.github.com/repos/octocat/Hello-World"
        assert kwargs["follow_redirects"] is False
        return httpx.Response(200, json={
            "full_name": "octocat/Hello-World",
            "description": "Example",
            "default_branch": "main",
            "html_url": "https://github.com/octocat/Hello-World",
            "language": "Python",
            "stargazers_count": 12,
            "forks_count": 3,
            "open_issues_count": 2,
            "updated_at": "2026-12-10T00:00:00Z",
            "visibility": "public",
            "private": False,
            "owner": {"login": "octocat", "token": "must-not-leak"},
        })

    monkeypatch.setattr("app.github_public.httpx.get", fake_get)
    result = get_public_repository("octocat", "Hello-World")
    assert result["full_name"] == "octocat/Hello-World"
    assert "owner" not in result
    assert "token" not in str(result)


def test_file_reader_decodes_utf8_and_encodes_path(monkeypatch):
    def fake_get(url, **kwargs):
        assert url == "https://api.github.com/repos/octocat/repo/contents/docs/hello%20world.md?ref=main"
        return httpx.Response(200, json={
            "type": "file",
            "encoding": "base64",
            "content": base64.b64encode(b"# Hello\n").decode(),
            "path": "docs/hello world.md",
            "html_url": "https://github.com/octocat/repo/blob/main/docs/hello%20world.md",
        })

    monkeypatch.setattr("app.github_public.httpx.get", fake_get)
    result = read_public_file("octocat", "repo", "docs/hello world.md", "main")
    assert result["content"] == "# Hello\n"
    assert result["size"] == 8


@pytest.mark.parametrize("owner,repo", [
    ("../evil", "repo"),
    ("octocat", "../../etc/passwd"),
    ("octocat", "."),
])
def test_repository_inputs_reject_path_traversal(owner, repo):
    with pytest.raises(GitHubPublicError):
        get_public_repository(owner, repo)


@pytest.mark.parametrize("path", ["/etc/passwd", "../secret", "docs/../secret", "docs//secret"])
def test_file_path_rejects_traversal_and_empty_segments(path):
    with pytest.raises(GitHubPublicError):
        read_public_file("octocat", "repo", path)


def test_file_reader_rejects_oversized_file(monkeypatch):
    payload = {
        "type": "file",
        "encoding": "base64",
        "content": base64.b64encode(b"x" * (64 * 1024 + 1)).decode(),
    }
    monkeypatch.setattr("app.github_public.httpx.get", lambda *args, **kwargs: httpx.Response(200, json=payload))
    with pytest.raises(GitHubPublicError, match="64 KiB"):
        read_public_file("octocat", "repo", "large.txt")


def test_file_reader_rejects_binary_content(monkeypatch):
    payload = {"type": "file", "encoding": "base64", "content": base64.b64encode(b"\xff\x00").decode()}
    monkeypatch.setattr("app.github_public.httpx.get", lambda *args, **kwargs: httpx.Response(200, json=payload))
    with pytest.raises(GitHubPublicError, match="UTF-8"):
        read_public_file("octocat", "repo", "image.png")


@pytest.mark.parametrize("status,message", [
    (404, "not found"),
    (403, "rate limit"),
    (429, "rate limit"),
    (503, "temporarily unavailable"),
])
def test_github_errors_are_normalized(monkeypatch, status, message):
    monkeypatch.setattr("app.github_public.httpx.get", lambda *args, **kwargs: httpx.Response(status))
    with pytest.raises(GitHubPublicError, match=message):
        get_public_repository("octocat", "repo")
