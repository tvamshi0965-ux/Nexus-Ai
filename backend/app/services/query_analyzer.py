import re

CURRENT_PATTERNS = [
    r"\blatest\b", r"\bcurrent(?:ly)?\b", r"\btoday\b", r"\btonight\b", r"\bnow\b",
    r"\bnews\b", r"\brecent\b", r"\bbreaking\b", r"\bupdate[sd]?\b", r"\brelease[sd]?\b",
    r"\bannounc", r"\bprice[sd]?\b", r"\bcost\b", r"\bweather\b", r"\bforecast\b",
    r"\bscore\b", r"\bmatch\b", r"\bwon\b", r"\bwinner\b", r"\belection\b",
    r"\bjob[s]?\b", r"\binternship[s]?\b", r"\bhiring\b", r"\bopening[s]?\b",
    r"\bfunding\b", r"\blayoff[s]?\b", r"\bceo\b", r"\bpresident\b",
    r"\byesterday\b", r"\btomorrow\b", r"\bthis week\b", r"\bthis month\b",
    r"\b202[4-9]\b",
]

COMPLEX_PATTERNS = [r"\bcompare\b", r"\bvs\b", r"\bversus\b", r"\band\b", r"\bmultiple\b", r"\bdifferent\b", r"\bpros and cons\b"]


def _matches_any(text: str, patterns: list[str]) -> bool:
    return any(re.search(pattern, text, re.IGNORECASE) for pattern in patterns)


def analyze(message: str, mode: str = "web") -> dict:
    text = (message or "").strip()
    lower = text.lower()
    has_current = _matches_any(lower, CURRENT_PATTERNS)
    is_complex = _matches_any(lower, COMPLEX_PATTERNS)

    if mode == "normal":
        needs_search = has_current and any(k in lower for k in ["latest", "current", "today", "news", "weather", "score", "won", "price", "jobs", "internship", "hiring"])
    else:
        needs_search = True

    if not needs_search:
        intent = "general"
        reason = "Question can be answered without live web data."
        queries = []
        return {"needs_search": False, "intent": intent, "reason": reason, "queries": queries}

    if _matches_any(lower, [r"\bcompare\b", r"\bvs\b", r"\bversus\b"]):
        intent = "comparison"
        reason = "Comparison questions benefit from multiple current sources."
    elif _matches_any(lower, [r"\bhow\b", r"\bwhat\b", r"\bwhen\b", r"\bwhere\b", r"\bwho\b"]):
        intent = "current_information"
        reason = "Question appears to require current or time-sensitive information."
    else:
        intent = "research"
        reason = "Question appears to require web research."

    queries = [text]
    if mode == "deep" or is_complex:
        variations = [f"{text} latest", f"{text} overview"]
        if "compare" in lower or " vs " in lower or " versus " in lower:
            parts = re.split(r"\b(?:compare|vs|versus)\b|\band\b", text, maxsplit=2)
            variations.extend([part.strip() for part in parts if part.strip()][:2])
        seen = set()
        queries = []
        for query in [text, *variations]:
            clean = " ".join(query.split())
            if clean and clean.lower() not in seen:
                seen.add(clean.lower())
                queries.append(clean)
            if len(queries) >= 4:
                break

    return {"needs_search": True, "intent": intent, "reason": reason, "queries": queries}
