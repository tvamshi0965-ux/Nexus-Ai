import re

MODE_LIMITS = {
    "quick": {"steps": 2, "queries": 3, "sources": 5, "pages": 3, "iterations": 1},
    "standard": {"steps": 4, "queries": 6, "sources": 8, "pages": 5, "iterations": 1},
    "deep": {"steps": 6, "queries": 8, "sources": 12, "pages": 6, "iterations": 2},
}


def _clean(text: str) -> str:
    return " ".join((text or "").split()).strip()


def _topic_terms(text: str) -> list[str]:
    lowered = text.lower()
    terms = []
    for pattern in [r"\b(?:in|for|about|of|on)\s+([a-z0-9][a-z0-9 &-]{2,60})", r"\b([a-z0-9][a-z0-9 &-]{2,60})\b"]:
        for match in re.findall(pattern, lowered):
            term = _clean(match)
            if term and term not in terms and len(term) > 2:
                terms.append(term)
            if len(terms) >= 4:
                break
        if terms:
            break
    return terms[:3]


def build_plan(request: str, mode: str = "standard") -> dict:
    limits = MODE_LIMITS.get(mode, MODE_LIMITS["standard"])
    request_clean = _clean(request)
    lower = request_clean.lower()
    terms = _topic_terms(request_clean) or [request_clean]
    topic = terms[0] if terms else request_clean

    steps = []
    if re.search(r"\bcompare|vs\.?|versus\b", lower):
        entities = [part.strip() for part in re.split(r"\b(?:compare|vs\.?|versus)\b|\band\b", request_clean, maxsplit=3) if part.strip()]
        for entity in entities[:3]:
            steps.append({"title": f"Research {entity}", "queries": [f"{entity} latest overview", f"{entity} key facts"]})
        steps.append({"title": "Compare findings and identify trade-offs", "queries": [f"{request_clean} comparison"]})
    elif re.search(r"\binternship|job|hiring|opening|career\b", lower):
        steps = [
            {"title": "Find current openings", "queries": [f"{request_clean}", f"{topic} internships openings"]},
            {"title": "Check eligibility and requirements", "queries": [f"{topic} internship eligibility requirements", f"{topic} application process"]},
            {"title": "Compare companies and roles", "queries": [f"{topic} companies hiring", f"{topic} salary benefits"]},
        ]
    elif re.search(r"\bcompany|interview|preparation|report\b", lower):
        steps = [
            {"title": "Research company overview", "queries": [f"{request_clean}", f"{topic} company overview"]},
            {"title": "Gather recent news and developments", "queries": [f"{topic} latest news", f"{topic} recent developments"]},
            {"title": "Collect interview preparation material", "queries": [f"{topic} interview questions", f"{topic} technical interview preparation"]},
        ]
    else:
        steps = [
            {"title": "Research overview and definitions", "queries": [f"{request_clean}", f"{topic} overview"]},
            {"title": "Find recent developments", "queries": [f"{topic} latest news", f"{topic} recent updates 2026"]},
            {"title": "Compare key options or perspectives", "queries": [f"{topic} comparison", f"{topic} pros cons"]},
            {"title": "Gather authoritative sources", "queries": [f"{topic} official documentation", f"{topic} research report"]},
        ]

    if mode == "quick":
        steps = steps[:2]
    elif mode == "standard":
        steps = steps[:4]
    else:
        steps = steps[:6]

    # Ensure enough steps for deep mode by adding generic research stages.
    generic = [
        {"title": "Analyze trends and statistics", "queries": [f"{topic} trends statistics"]},
        {"title": "Review limitations and conflicting reports", "queries": [f"{topic} challenges limitations", f"{topic} criticism debate"]},
        {"title": "Synthesize recommendations", "queries": [f"{topic} recommendations best practices"]},
    ]
    for extra in generic:
        if len(steps) >= limits["steps"]:
            break
        if all(extra["title"] not in step["title"] for step in steps):
            steps.append(extra)

    queries = []
    for step in steps:
        for query in step.get("queries", []):
            clean = _clean(query)
            if clean and clean.lower() not in {q.lower() for q in queries}:
                queries.append(clean)
            if len(queries) >= limits["queries"]:
                break
        if len(queries) >= limits["queries"]:
            break

    return {
        "objective": f"Research and synthesize reliable current information about: {request_clean}",
        "steps": steps[: limits["steps"]],
        "queries": queries,
        "limits": limits,
    }
