import pytest

from jobhunt.tracker import Assessment, Tracker


def make(job_id="j1", rec="apply", score=80, **kw):
    return Assessment(
        job_id=job_id,
        company="Acme",
        title="AI Engineer",
        fit_score=score,
        keyword_score=70,
        recommendation=rec,
        matched_skills="python",
        gaps="aws",
        reasoning="Good fit.",
        source="jobs/j1.md",
        **kw,
    )


def test_validation_rejects_bad_values():
    with pytest.raises(ValueError):
        make(rec="maybe")
    with pytest.raises(ValueError):
        make(score=140)


def test_round_trip_and_ranking(tmp_path):
    t = Tracker(tmp_path / "tracker.csv")
    t.upsert(make("skip-me", rec="skip", score=20))
    t.upsert(make("stretch", rec="stretch", score=60))
    t.upsert(make("best", rec="apply", score=90))
    reloaded = Tracker(tmp_path / "tracker.csv")
    assert [a.job_id for a in reloaded.ranked()] == ["best", "stretch", "skip-me"]


def test_reassessing_keeps_existing_letter(tmp_path):
    t = Tracker(tmp_path / "tracker.csv")
    t.upsert(make())
    t.attach_letter("j1", "letters/j1.md")
    t.upsert(make(score=85))
    assert t.rows["j1"].cover_letter == "letters/j1.md"
    assert "[letter](letters/j1.md)" in t.report()
