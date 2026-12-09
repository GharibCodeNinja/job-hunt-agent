"""A CSV application tracker plus a Markdown report."""

from __future__ import annotations

import csv
from dataclasses import asdict, dataclass, fields
from datetime import date
from pathlib import Path

RECOMMENDATIONS = ("apply", "stretch", "skip")


@dataclass
class Assessment:
    job_id: str
    company: str
    title: str
    fit_score: int
    keyword_score: int
    recommendation: str
    matched_skills: str
    gaps: str
    reasoning: str
    source: str
    cover_letter: str = ""
    assessed_on: str = ""

    def __post_init__(self) -> None:
        if self.recommendation not in RECOMMENDATIONS:
            raise ValueError(f"recommendation must be one of {RECOMMENDATIONS}")
        if not 0 <= int(self.fit_score) <= 100:
            raise ValueError("fit_score must be between 0 and 100")
        self.fit_score = int(self.fit_score)
        self.keyword_score = int(self.keyword_score)
        self.assessed_on = self.assessed_on or date.today().isoformat()


FIELDNAMES = [f.name for f in fields(Assessment)]


class Tracker:
    """Rows keyed by job_id; saving an assessment twice replaces the old row."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.rows: dict[str, Assessment] = {}
        if path.exists():
            with path.open(newline="", encoding="utf-8") as fh:
                for row in csv.DictReader(fh):
                    self.rows[row["job_id"]] = Assessment(**row)

    def upsert(self, assessment: Assessment) -> None:
        old = self.rows.get(assessment.job_id)
        if old and old.cover_letter and not assessment.cover_letter:
            assessment.cover_letter = old.cover_letter
        self.rows[assessment.job_id] = assessment
        self.save()

    def attach_letter(self, job_id: str, letter_path: str) -> None:
        self.rows[job_id].cover_letter = letter_path
        self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=FIELDNAMES)
            writer.writeheader()
            for row in self.ranked():
                writer.writerow(asdict(row))

    def ranked(self) -> list[Assessment]:
        order = {r: i for i, r in enumerate(RECOMMENDATIONS)}
        return sorted(
            self.rows.values(), key=lambda a: (order[a.recommendation], -a.fit_score, a.job_id)
        )

    def report(self) -> str:
        lines = [
            "# Job-hunt report",
            "",
            "| # | Role | Company | Fit | Keywords | Verdict | Cover letter |",
            "|---|------|---------|-----|----------|---------|--------------|",
        ]
        for i, a in enumerate(self.ranked(), 1):
            letter = f"[letter]({a.cover_letter})" if a.cover_letter else "-"
            lines.append(
                f"| {i} | {a.title} | {a.company} | {a.fit_score} | {a.keyword_score} "
                f"| {a.recommendation} | {letter} |"
            )
        for a in self.ranked():
            lines += [
                "",
                f"## {a.title} at {a.company}",
                "",
                f"**Verdict:** {a.recommendation} (fit {a.fit_score}/100, "
                f"keyword baseline {a.keyword_score}/100)",
                "",
                f"**Matched:** {a.matched_skills or '-'}",
                "",
                f"**Gaps:** {a.gaps or '-'}",
                "",
                a.reasoning,
            ]
        return "\n".join(lines) + "\n"
