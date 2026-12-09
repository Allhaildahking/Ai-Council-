from app.providers import _visible_text


def test_visible_text_accepts_plain_string():
    assert _visible_text("  Council answer  ") == "Council answer"


def test_visible_text_accepts_openai_text_blocks():
    assert _visible_text([
        {"type": "text", "text": "First paragraph"},
        {"type": "text", "text": "Second paragraph"},
    ]) == "First paragraph\nSecond paragraph"


def test_visible_text_ignores_non_text_blocks():
    assert _visible_text([
        {"type": "image_url", "image_url": {"url": "https://example.com/image.png"}},
        {"type": "text", "text": "Visible answer"},
    ]) == "Visible answer"


def test_visible_text_handles_empty_content():
    assert _visible_text(None) == ""
