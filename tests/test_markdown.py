from hub.markdown import render_markdown


def test_renders_basic_markdown():
    html = render_markdown("# Title\n\nSome **bold** text.")
    assert "<h1>Title</h1>" in html
    assert "<strong>bold</strong>" in html


def test_fenced_code_keeps_language_class():
    html = render_markdown("```python\nprint('hi')\n```\n")
    assert '<code class="language-python">' in html
    assert "print(&#x27;hi&#x27;)" in html or "print('hi')" in html


def test_strips_script_and_event_handlers():
    html = render_markdown('<script>alert(1)</script>\n\n<p onclick="x()">hi</p>')
    assert "<script" not in html
    assert "alert(1)" not in html
    assert "onclick" not in html


def test_strips_javascript_links():
    html = render_markdown("[click](javascript:alert(1))")
    assert "javascript:" not in html


def test_links_get_safe_rel():
    html = render_markdown("[docs](https://example.com)")
    assert 'href="https://example.com"' in html
    assert "noopener" in html


def test_empty_input():
    assert render_markdown("") == ""
    assert render_markdown(None) == ""
