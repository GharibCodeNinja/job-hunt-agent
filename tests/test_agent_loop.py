"""End-to-end run of the agent loop against a scripted fake API (no network, no key)."""

import json
from pathlib import Path

import anthropic
import httpx2 as httpx

from jobhunt.agent import Workspace, run_agent
from jobhunt.sources import discover

EXAMPLES = Path(__file__).parent.parent / "examples"
JOB = "ai-engineer-nimbus"


def _msg(content, stop_reason):
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-5",
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 10},
    }


def _tool(i, name, args):
    return {"type": "tool_use", "id": f"toolu_{i}", "name": name, "input": args}


SCRIPT = [
    _msg([_tool(1, "read_job", {"job_id": JOB})], "tool_use"),
    _msg(
        [
            _tool(
                2,
                "save_assessment",
                {
                    "job_id": JOB,
                    "company": "Nimbus Labs",
                    "title": "Junior AI Engineer",
                    "fit_score": 82,
                    "recommendation": "apply",
                    "matched_skills": ["Python", "RAG"],
                    "gaps": ["AWS"],
                    "reasoning": "Meets the must-haves.",
                },
            )
        ],
        "tool_use",
    ),
    _msg(
        [_tool(3, "write_cover_letter", {"job_id": JOB, "letter": "Dear Nimbus Labs, ..."})],
        "tool_use",
    ),
    _msg([{"type": "text", "text": "One strong match: Nimbus Labs."}], "end_turn"),
]


def test_agent_loop_runs_tools_and_writes_outputs(tmp_path):
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        requests.append(body)
        return httpx.Response(200, json=SCRIPT[len(requests) - 1])

    client = anthropic.Anthropic(
        api_key="test", http_client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    ws = Workspace(
        cv_text=(EXAMPLES / "cv.md").read_text(),
        sources=[s for s in discover([str(EXAMPLES / "jobs")]) if s.job_id == JOB],
        out_dir=tmp_path,
    )

    summary = run_agent(ws, client=client, on_step=lambda _: None)

    assert summary == "One strong match: Nimbus Labs."
    assert ws.tracker.rows[JOB].fit_score == 82
    assert (tmp_path / "letters" / f"{JOB}.md").exists()
    # The CV goes in the system prompt and every request asks for adaptive thinking.
    assert "Sam Example" in requests[0]["system"]
    assert all(r["thinking"] == {"type": "adaptive"} for r in requests)
    # Tool results are fed back to the model on the next turn.
    last_turn = requests[-1]["messages"][-1]["content"]
    assert last_turn[0]["type"] == "tool_result"
