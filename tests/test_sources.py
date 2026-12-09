import httpx
import pytest

from jobhunt.sources import JobSource, discover, html_to_text, load_text


def test_discover_folder_and_urls_with_unique_ids(tmp_path):
    (tmp_path / "a.md").write_text("x")
    (tmp_path / "b.txt").write_text("y")
    (tmp_path / "ignore.png").write_bytes(b"")
    found = discover([str(tmp_path), "https://jobs.example.com/a", "https://jobs.example.com/a"])
    ids = [s.job_id for s in found]
    assert ids[:2] == ["a", "b"]
    assert ids[2] != ids[3]
    assert len(set(ids)) == 4


def test_discover_missing_path_raises():
    with pytest.raises(FileNotFoundError):
        discover(["does/not/exist.md"])


def test_html_to_text_drops_scripts_and_nav():
    html = "<nav>Menu</nav><script>x()</script><h1>AI Engineer</h1><p>Python</p>"
    assert html_to_text(html) == "AI Engineer\nPython"


def test_load_text_from_url_with_mock_transport():
    def handler(request):
        return httpx.Response(200, html="<h1>Automation Engineer</h1><p>n8n</p>")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    text = load_text(JobSource("j", "https://jobs.example.com/1"), client=client)
    assert "Automation Engineer" in text and "n8n" in text


def test_long_pages_are_marked_as_truncated(tmp_path):
    f = tmp_path / "long.txt"
    f.write_text("a" * 70_000)
    assert "[truncated" in load_text(JobSource("long", str(f)))
