import pytest

from mailing.sanitize import sanitize_email_html


def test_a_script_is_stripped_with_its_content() -> None:
    assert sanitize_email_html("<p>Hi</p><script>alert(1)</script>") == "<p>Hi</p>"


def test_event_handlers_are_stripped_and_text_kept() -> None:
    assert sanitize_email_html('<p onclick="steal()">Hi</p>') == "<p>Hi</p>"


def test_a_javascript_link_loses_its_href() -> None:
    cleaned = sanitize_email_html('<a href="javascript:steal()">go</a>')

    assert "javascript" not in cleaned
    assert "go" in cleaned


def test_forms_and_iframes_are_removed() -> None:
    cleaned = sanitize_email_html(
        '<form action="https://evil.example"><input name="x"></form><iframe src="https://evil.example"></iframe>ok'
    )

    assert cleaned == "ok"


def test_a_safe_link_gets_a_noopener_rel() -> None:
    cleaned = sanitize_email_html('<a href="https://example.com/x">x</a>')

    assert cleaned == '<a href="https://example.com/x" rel="noopener noreferrer">x</a>'


def test_only_listed_css_properties_survive() -> None:
    cleaned = sanitize_email_html('<p style="color: red; position: fixed; behavior: url(x)">x</p>')

    assert "color:" in cleaned
    assert "position" not in cleaned
    assert "behavior" not in cleaned


@pytest.mark.parametrize("empty", ["", None])
def test_nothing_gives_nothing(empty: str | None) -> None:
    assert sanitize_email_html(empty or "") == ""
