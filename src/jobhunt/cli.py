"""Command-line entry point: `jobhunt run`, `jobhunt match`, `jobhunt report`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .scoring import keyword_match
from .sources import discover, load_text
from .tracker import Tracker


def _cmd_run(args: argparse.Namespace) -> int:
    from .agent import Workspace, run_agent  # imports the SDK only when needed

    ws = Workspace(
        cv_text=Path(args.cv).read_text(encoding="utf-8"),
        sources=discover(args.jobs),
        out_dir=Path(args.out),
    )
    print(f"Assessing {len(ws.sources)} job(s) with Claude...")
    summary = run_agent(ws, effort=args.effort)
    report = ws.out_dir / "report.md"
    report.write_text(ws.tracker.report(), encoding="utf-8")
    print(f"\n{summary}\n\nReport: {report}\nTracker: {ws.tracker.path}")
    return 0


def _cmd_match(args: argparse.Namespace) -> int:
    cv = Path(args.cv).read_text(encoding="utf-8")
    for src in discover(args.jobs):
        m = keyword_match(cv, load_text(src))
        print(f"{m.score:>3}/100  {src.job_id}")
        print(f"         matched: {', '.join(m.matched) or '-'}")
        print(f"         missing: {', '.join(m.missing) or '-'}")
    return 0


def _cmd_report(args: argparse.Namespace) -> int:
    tracker = Tracker(Path(args.out) / "tracker.csv")
    if not tracker.rows:
        print("No assessments yet. Run `jobhunt run` first.", file=sys.stderr)
        return 1
    print(tracker.report())
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="jobhunt", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="assess jobs with the AI agent and draft cover letters")
    run.add_argument("--cv", required=True, help="your CV as Markdown or plain text")
    run.add_argument("jobs", nargs="+", help="job posting files, folders or URLs")
    run.add_argument("--out", default="output", help="where to write the tracker and letters")
    run.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh"])
    run.set_defaults(func=_cmd_run)

    match = sub.add_parser("match", help="keyword baseline only (offline, no API key)")
    match.add_argument("--cv", required=True)
    match.add_argument("jobs", nargs="+")
    match.set_defaults(func=_cmd_match)

    rep = sub.add_parser("report", help="print the report from an earlier run")
    rep.add_argument("--out", default="output")
    rep.set_defaults(func=_cmd_report)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
