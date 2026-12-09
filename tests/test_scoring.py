from jobhunt.scoring import extract_skills, keyword_match


def test_aliases_map_to_canonical_skills():
    text = "Experience with Postgres, ReactJS and retrieval augmented generation."
    assert {"sql", "react", "rag"} <= extract_skills(text)


def test_word_boundaries_avoid_false_hits():
    # "java" must not match inside "javascript"; "c++" must not come from "c"
    assert "java" not in extract_skills("We use JavaScript daily")
    assert "c++" not in extract_skills("C is fine")
    assert "c++" in extract_skills("Modern C++ required")


def test_keyword_match_scores_share_of_job_skills():
    cv = "Python, Docker, LLMs"
    job = "Python, Docker, Kubernetes, LLMs"
    m = keyword_match(cv, job)
    assert m.score == 75
    assert m.matched == ["docker", "llms", "python"]
    assert m.missing == ["kubernetes"]


def test_job_without_known_skills_scores_zero():
    assert keyword_match("Python", "Friendly team, great coffee").score == 0
