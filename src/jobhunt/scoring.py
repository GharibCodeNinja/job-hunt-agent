"""Deterministic keyword baseline.

The LLM makes the final call, but a transparent, reproducible baseline is useful
in two ways: the agent sees it as one signal among others, and it lets us check
whether the model's scores are drifting far from the evidence in the text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Canonical skill -> aliases (lowercase). Kept small and readable on purpose;
# extend it for your own field.
SKILLS: dict[str, tuple[str, ...]] = {
    "python": ("python",),
    "javascript": ("javascript", "js"),
    "typescript": ("typescript", "ts"),
    "java": ("java",),
    "c++": ("c++", "cpp"),
    "sql": ("sql", "mysql", "postgres", "postgresql"),
    "mongodb": ("mongodb", "mongo"),
    "react": ("react", "react.js", "reactjs"),
    "next.js": ("next.js", "nextjs"),
    "node.js": ("node.js", "nodejs", "node"),
    "fastapi": ("fastapi",),
    "flask": ("flask",),
    "docker": ("docker", "containers"),
    "kubernetes": ("kubernetes", "k8s"),
    "aws": ("aws", "amazon web services"),
    "gcp": ("gcp", "google cloud"),
    "azure": ("azure",),
    "oci": ("oci", "oracle cloud"),
    "git": ("git", "github", "gitlab"),
    "ci/cd": ("ci/cd", "github actions", "ci pipelines"),
    "rest apis": ("rest", "rest api", "rest apis", "restful"),
    "llms": ("llm", "llms", "large language models", "gpt", "claude"),
    "rag": ("rag", "retrieval-augmented generation", "retrieval augmented generation"),
    "langchain": ("langchain",),
    "llamaindex": ("llamaindex", "llama index"),
    "vector databases": (
        "vector database",
        "vector databases",
        "pinecone",
        "chroma",
        "pgvector",
        "weaviate",
        "qdrant",
    ),
    "prompt engineering": ("prompt engineering", "prompting"),
    "ai agents": ("agent", "agents", "agentic", "tool use", "function calling"),
    "mcp": ("mcp", "model context protocol"),
    "machine learning": ("machine learning", "ml"),
    "deep learning": ("deep learning", "neural networks"),
    "tensorflow": ("tensorflow", "tflite", "tensorflow lite"),
    "pytorch": ("pytorch",),
    "nlp": ("nlp", "natural language processing"),
    "n8n": ("n8n",),
    "zapier": ("zapier",),
    "make": ("make.com",),
    "rpa": ("rpa", "uipath", "robotic process automation"),
    "web scraping": ("web scraping", "scraping", "playwright", "selenium", "beautifulsoup"),
    "workflow automation": ("workflow automation", "automation", "automations", "automate"),
    "apis integration": ("api integration", "integrations", "webhooks", "webhook"),
    "flutter": ("flutter", "dart"),
    "evaluation": ("evals", "evaluation", "llm evaluation"),
}

_PATTERNS: dict[str, re.Pattern[str]] = {
    skill: re.compile(
        r"(?<![\w+#.])(?:"
        + "|".join(re.escape(a) for a in sorted(aliases, key=len, reverse=True))
        + r")(?![\w+#])",
        re.IGNORECASE,
    )
    for skill, aliases in SKILLS.items()
}


def extract_skills(text: str) -> set[str]:
    """Return the canonical skills mentioned in ``text``."""
    return {skill for skill, pattern in _PATTERNS.items() if pattern.search(text)}


@dataclass
class KeywordMatch:
    score: int  # 0-100: share of the job's skills that the CV covers
    matched: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"score": self.score, "matched": self.matched, "missing": self.missing}


def keyword_match(cv_text: str, job_text: str) -> KeywordMatch:
    """Compare the skills a job asks for with the skills a CV shows."""
    cv_skills = extract_skills(cv_text)
    job_skills = extract_skills(job_text)
    if not job_skills:
        return KeywordMatch(score=0)
    matched = sorted(job_skills & cv_skills)
    missing = sorted(job_skills - cv_skills)
    return KeywordMatch(
        score=round(100 * len(matched) / len(job_skills)), matched=matched, missing=missing
    )
