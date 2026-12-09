"""Load job postings from local files or URLs."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import httpx
from bs4 import BeautifulSoup

MAX_CHARS = 60_000  # postings are short; anything longer is a page full of noise
USER_AGENT = "jobhunt-agent/0.1 (+https://github.com)"


@dataclass(frozen=True)
class JobSource:
    job_id: str
    location: str  # file path or URL

    @property
    def is_url(self) -> bool:
        return self.location.startswith(("http://", "https://"))


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:60] or "job"


def discover(inputs: list[str]) -> list[JobSource]:
    """Turn CLI inputs (files, folders, URLs) into uniquely named job sources."""
    found: list[str] = []
    for item in inputs:
        if item.startswith(("http://", "https://")):
            found.append(item)
            continue
        path = Path(item)
        if path.is_dir():
            found.extend(
                str(p)
                for p in sorted(path.iterdir())
                if p.suffix.lower() in {".md", ".txt", ".html"}
            )
        elif path.is_file():
            found.append(str(path))
        else:
            raise FileNotFoundError(f"No such file, folder or URL: {item}")

    sources: list[JobSource] = []
    seen: set[str] = set()
    for loc in found:
        base = slugify(Path(loc).stem if not loc.startswith("http") else loc.split("://", 1)[1])
        job_id, n = base, 2
        while job_id in seen:
            job_id, n = f"{base}-{n}", n + 1
        seen.add(job_id)
        sources.append(JobSource(job_id=job_id, location=loc))
    return sources


def html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "header", "footer", "nav"]):
        tag.decompose()
    text = soup.get_text("\n")
    lines = (line.strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def load_text(source: JobSource, client: httpx.Client | None = None) -> str:
    """Return the posting's plain text. Long pages are cut, and say so."""
    if source.is_url:
        own = client is None
        client = client or httpx.Client(
            timeout=20, follow_redirects=True, headers={"User-Agent": USER_AGENT}
        )
        try:
            resp = client.get(source.location)
            resp.raise_for_status()
            text = html_to_text(resp.text)
        finally:
            if own:
                client.close()
    else:
        raw = Path(source.location).read_text(encoding="utf-8")
        text = html_to_text(raw) if source.location.endswith(".html") else raw
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS] + f"\n\n[truncated: page had {len(text):,} characters]"
    return text
