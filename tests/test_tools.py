"""The tools enforce the rules the model must not be trusted with."""

from pathlib import Path

import pytest

from jobhunt.agent import Workspace, build_tools
from jobhunt.sources import discover

EXAMPLES = Path(__file__).parent.parent / "examples"


@pytest.fixture
def tools(tmp_path):
    ws = Workspace(
        cv_text=(EXAMPLES / "cv.md").read_text(),
        sources=discover([str(EXAMPLES / "jobs")]),
        out_dir=tmp_path,
    )
    return ws, {t.name: t for t in build_tools(ws)}


def assess(t, job_id, rec, score):
    return t["save_assessment"].call(
        {
            "job_id": job_id,
            "company": "Nimbus Labs",
            "title": "Junior AI Engineer",
            "fit_score": score,
            "recommendation": rec,
            "matched_skills": ["Python"],
            "gaps": ["AWS"],
            "reasoning": "Strong overlap.",
        }
    )


def test_list_and_read_jobs(tools):
    _, t = tools
    listing = t["list_jobs"].call({})
    assert "ai-engineer-nimbus" in listing and "pending" in listing
    assert "Nimbus Labs" in t["read_job"].call({"job_id": "ai-engineer-nimbus"})
    assert t["read_job"].call({"job_id": "nope"}).startswith("ERROR")


def test_keyword_tool_returns_baseline(tools):
    _, t = tools
    result = t["keyword_match"].call({"job_id": "ai-engineer-nimbus"})
    assert "python" in str(result)


def test_invalid_assessment_is_returned_to_model_as_error(tools):
    ws, t = tools
    assert assess(t, "ai-engineer-nimbus", "definitely", 80).startswith("ERROR")
    assert not ws.tracker.rows


def test_letter_requires_an_apply_or_stretch_assessment(tools):
    ws, t = tools
    job = "ml-research-scientist-deepcore"
    letter = {"job_id": job, "letter": "Dear team, ..."}
    assert "save_assessment" in t["write_cover_letter"].call(letter)
    assess(t, job, "skip", 10)
    assert "skip" in t["write_cover_letter"].call(letter)
    assert not (ws.out_dir / "letters").exists()


def test_letter_is_saved_and_linked(tools):
    ws, t = tools
    assess(t, "ai-engineer-nimbus", "apply", 85)
    t["write_cover_letter"].call({"job_id": "ai-engineer-nimbus", "letter": "Dear Nimbus..."})
    assert (ws.out_dir / "letters" / "ai-engineer-nimbus.md").read_text().startswith("Dear")
    assert ws.tracker.rows["ai-engineer-nimbus"].cover_letter == "letters/ai-engineer-nimbus.md"
