# Job-hunt agent

[![CI](https://github.com/GharibCodeNinja/job-hunt-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/GharibCodeNinja/job-hunt-agent/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

An AI agent that reads job postings, scores each one against your CV, and drafts a tailored
cover letter for the jobs worth applying to. Every verdict lands in a CSV tracker and a ranked
Markdown report.

Built with Python and Claude (Anthropic SDK tool runner).

## Why it's built this way

Most "AI job tools" are a single prompt. This project is an **agent with guardrails**:

- **The model plans, the tools enforce.** Claude decides what to read and in which order, but
  the tools validate every score, refuse to write a letter for a job marked `skip`, and persist
  results to disk. Rules that must always hold live in code, not in the prompt.
- **A deterministic baseline next to the LLM.** A transparent keyword matcher gives a
  reproducible score for every posting. The agent sees it as one signal, and you can compare it
  with the model's verdict to spot over- or under-confident scores.
- **No invented experience.** The system prompt restricts cover letters to facts in your CV, and
  tells the model that an honest "skip" beats false hope.
- **Cheap to run repeatedly.** The CV and tool definitions are prompt-cached across turns, and
  `--effort` lets you trade depth for cost.

## How it works

```mermaid
flowchart LR
    A[Job files / URLs] --> B[list_jobs]
    B --> C[read_job]
    C --> D[keyword_match<br/>deterministic baseline]
    D --> E{Claude judges fit<br/>against the CV}
    E --> F[save_assessment<br/>validated, written to CSV]
    F -->|apply / stretch| G[write_cover_letter]
    F -->|skip| H[next job]
    G --> H
    H --> B
    F --> R[report.md]
```

| Tool | What it guarantees |
|------|--------------------|
| `list_jobs` | Shows which postings are still pending, so reruns pick up where they left off |
| `read_job` | Loads a local file or fetches a URL and strips scripts and navigation |
| `keyword_match` | Same input, same score: a baseline the model can't fudge |
| `save_assessment` | Rejects scores outside 0-100 and verdicts other than apply / stretch / skip |
| `write_cover_letter` | Only for jobs already assessed as apply or stretch |

## Quick start

```bash
git clone https://github.com/GharibCodeNinja/job-hunt-agent.git
cd job-hunt-agent
pip install -e ".[dev]"

# Try the offline keyword baseline (no API key needed)
jobhunt match --cv examples/cv.md examples/jobs/

# Run the full agent
ant auth login            # or: export ANTHROPIC_API_KEY=...
jobhunt run --cv examples/cv.md examples/jobs/ https://example.com/some-job-posting
```

Results go to `output/`:

```
output/
├── tracker.csv        # one row per job, ranked
├── report.md          # summary table + reasoning for every verdict
└── letters/
    └── ai-engineer-nimbus.md
```

Swap `examples/cv.md` for your own CV (Markdown or plain text) and point it at real postings.

### Example: the keyword baseline

```
$ jobhunt match --cv examples/cv.md examples/jobs/
 81/100  ai-engineer-nimbus
         matched: ai agents, ci/cd, docker, fastapi, git, langchain, llms, prompt engineering, ...
         missing: aws, evaluation, llamaindex
 78/100  automation-specialist-flowly
         matched: apis integration, javascript, llms, n8n, rest apis, sql, workflow automation
         missing: make, rpa
  0/100  ml-research-scientist-deepcore
         matched: -
         missing: deep learning, kubernetes, machine learning, nlp, pytorch
```

Notice the Flowly role scores 78 on keywords, yet it asks for "2+ years" of automation
experience. Keyword overlap can't see that; the agent can, which is exactly why both signals are
kept side by side.

## Project layout

```
src/jobhunt/
├── agent.py     # system prompt, tools and the tool-runner loop
├── scoring.py   # deterministic skill extraction and keyword baseline
├── sources.py   # load postings from files, folders or URLs
├── tracker.py   # CSV tracker and Markdown report
└── cli.py       # `jobhunt run | match | report`
tests/           # 20 tests, incl. a full agent run against a scripted fake API
```

## Development

```bash
pytest -q
ruff check . && ruff format --check .
```

CI runs both on Python 3.10, 3.12 and 3.13.

## Roadmap

- [ ] Google Sheets export alongside the CSV
- [ ] Small eval set: hand-labelled postings to measure verdict accuracy across effort levels
- [ ] Scheduled run that watches saved job-board searches and emails a daily shortlist

## License

MIT
