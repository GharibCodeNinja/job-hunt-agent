from pathlib import Path

from jobhunt.cli import main

EXAMPLES = Path(__file__).parent.parent / "examples"


def test_match_command_runs_offline(capsys):
    assert main(["match", "--cv", str(EXAMPLES / "cv.md"), str(EXAMPLES / "jobs")]) == 0
    out = capsys.readouterr().out
    assert "ai-engineer-nimbus" in out and "/100" in out


def test_report_without_runs_fails_cleanly(tmp_path, capsys):
    assert main(["report", "--out", str(tmp_path)]) == 1
