"""The agent: Claude with a small set of tools, driven by the SDK's tool runner.

Claude decides the order of work (read a posting, check the keyword baseline,
judge the fit, save it, write a letter only when it is worth it). The tools hold
the rules that must never be left to the model: scores are validated, letters
are only written for jobs that were assessed as worth applying to, and every
result lands in the tracker on disk.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import anthropic
from anthropic import beta_tool

from .scoring import keyword_match
from .sources import JobSource, load_text
from .tracker import Assessment, Tracker

MODEL = "claude-opus-5-5"

SYSTEM_PROMPT = """\
You are a careful career assistant helping one candidate decide which jobs to apply for.

For every job in the queue:
1. Read the posting with read_job.
2. Get the keyword baseline with keyword_match. It is a rough signal, not the answer:
   it misses synonyms and cannot judge seniority, domain or years of experience.
3. Judge the real fit from the candidate's CV below. Be honest; a candidate is better
   served by a clear "skip" than by false hope. Use:
   - apply: meets most must-haves; fit_score 70-100
   - stretch: meets some must-haves and the gaps are learnable; fit_score 45-69
   - skip: missing core requirements, wrong seniority or wrong field; fit_score 0-44
4. Save the result with save_assessment.
5. For "apply" and "stretch" jobs only, write a cover letter with write_cover_letter:
   under 300 words, specific to the posting, built only on facts that appear in the CV.
   Never invent experience, employers, numbers or credentials.

Work through every job, then finish with a two-sentence summary of what you found.

<candidate_cv>
{cv}
</candidate_cv>
"""


@dataclass
class Workspace:
    cv_text: str
    sources: list[JobSource]
    out_dir: Path
    tracker: Tracker = field(init=False)
    _texts: dict[str, str] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.tracker = Tracker(self.out_dir / "tracker.csv")

    def source(self, job_id: str) -> JobSource:
        for s in self.sources:
            if s.job_id == job_id:
                return s
        raise KeyError(f"Unknown job_id {job_id!r}. Call list_jobs to see the valid ids.")

    def text(self, job_id: str) -> str:
        if job_id not in self._texts:
            self._texts[job_id] = load_text(self.source(job_id))
        return self._texts[job_id]


def build_tools(ws: Workspace) -> list:
    """Create the agent's tools, bound to one workspace."""

    @beta_tool
    def list_jobs() -> str:
        """List the job postings waiting to be assessed, with their ids and sources."""
        done = set(ws.tracker.rows)
        return "\n".join(
            f"{s.job_id}\t{s.location}\t{'assessed' if s.job_id in done else 'pending'}"
            for s in ws.sources
        )

    @beta_tool
    def read_job(job_id: str) -> str:
        """Return the full text of one job posting.

        Args:
            job_id: An id from list_jobs.
        """
        try:
            return ws.text(job_id)
        except Exception as exc:  # surfaced to the model as a tool error message
            return f"ERROR: could not load {job_id}: {exc}"

    @beta_tool
    def keyword_match_tool(job_id: str) -> dict:
        """Deterministic baseline: which skills the posting names that the CV also shows.

        Args:
            job_id: An id from list_jobs.
        """
        return keyword_match(ws.cv_text, ws.text(job_id)).as_dict()

    keyword_match_tool.name = "keyword_match"

    @beta_tool
    def save_assessment(
        job_id: str,
        company: str,
        title: str,
        fit_score: int,
        recommendation: str,
        matched_skills: list[str],
        gaps: list[str],
        reasoning: str,
    ) -> str:
        """Record your verdict on one job in the tracker.

        Args:
            job_id: An id from list_jobs.
            company: Hiring company, or "Unknown".
            title: Job title as written in the posting.
            fit_score: 0-100, following the bands in your instructions.
            recommendation: One of "apply", "stretch" or "skip".
            matched_skills: Requirements the candidate clearly meets.
            gaps: Requirements the candidate does not show yet.
            reasoning: Two to four sentences explaining the verdict.
        """
        src = ws.source(job_id)
        try:
            ws.tracker.upsert(
                Assessment(
                    job_id=job_id,
                    company=company,
                    title=title,
                    fit_score=fit_score,
                    keyword_score=keyword_match(ws.cv_text, ws.text(job_id)).score,
                    recommendation=recommendation.strip().lower(),
                    matched_skills="; ".join(matched_skills),
                    gaps="; ".join(gaps),
                    reasoning=reasoning,
                    source=src.location,
                )
            )
        except ValueError as exc:
            return f"ERROR: {exc}. Fix the value and call save_assessment again."
        return f"Saved {job_id}: {recommendation} ({fit_score}/100)."

    @beta_tool
    def write_cover_letter(job_id: str, letter: str) -> str:
        """Save a tailored cover letter for a job already assessed as apply or stretch.

        Args:
            job_id: An id from list_jobs.
            letter: The full letter in Markdown.
        """
        row = ws.tracker.rows.get(job_id)
        if row is None:
            return "ERROR: save_assessment for this job first."
        if row.recommendation == "skip":
            return "ERROR: this job was assessed as skip; no letter is needed."
        rel = f"letters/{job_id}.md"
        path = ws.out_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(letter.strip() + "\n", encoding="utf-8")
        ws.tracker.attach_letter(job_id, rel)
        return f"Saved letter to {rel} ({len(letter.split())} words)."

    return [list_jobs, read_job, keyword_match_tool, save_assessment, write_cover_letter]


def run_agent(
    ws: Workspace,
    *,
    effort: str = "medium",
    max_iterations: int = 60,
    client: anthropic.Anthropic | None = None,
    on_step=print,
) -> str:
    """Run the agent until every job is handled. Returns Claude's closing summary."""
    client = client or anthropic.Anthropic()
    runner = client.beta.messages.tool_runner(
        model=MODEL,
        max_tokens=16000,
        max_iterations=max_iterations,
        system=SYSTEM_PROMPT.format(cv=ws.cv_text),
        thinking={"type": "adaptive"},
        output_config={"effort": effort},
        cache_control={"type": "ephemeral"},  # the CV and tools are re-sent every turn
        # If a request is declined by a safety classifier, retry it on a fallback model.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        tools=build_tools(ws),
        messages=[
            {"role": "user", "content": "Assess every job in the queue. Start with list_jobs."}
        ],
    )
    final = None
    for message in runner:
        final = message
        for block in message.content:
            if block.type == "tool_use":
                on_step(f"  -> {block.name}({_short(block.input)})")
    if final is None:
        return ""
    if final.stop_reason == "refusal":
        raise RuntimeError("The request was declined. No summary was produced.")
    return "".join(b.text for b in final.content if b.type == "text").strip()


def _short(args: dict) -> str:
    parts = []
    for k, v in args.items():
        s = str(v).replace("\n", " ")
        parts.append(f"{k}={s[:40] + '...' if len(s) > 40 else s}")
    return ", ".join(parts)
