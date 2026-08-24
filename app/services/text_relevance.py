import math
import re
from collections import Counter

TOKEN_RE = re.compile(r"[a-zA-Z0-9]+(?:[.-][a-zA-Z0-9]+)*")
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
    "has", "in", "is", "it", "of", "on", "or", "that", "the", "this",
    "to", "was", "were", "will", "with",
}
BOILERPLATE_HEADING_RE = re.compile(
    r"(?im)^#{1,6}\s+(?:external links|references|see also|"
    r"social media(?: and blogs)?|how to reach me|more hyperlinks)\s*$"
)


def tokenize(text: str) -> list[str]:
    return [
        token.lower()
        for token in TOKEN_RE.findall(text)
        if token.lower() not in STOPWORDS and len(token) > 1
    ]


def lexical_relevance(left: str, right: str) -> float:
    """Return cosine similarity between local term-frequency vectors."""
    left_counts = Counter(tokenize(left))
    right_counts = Counter(tokenize(right))
    if not left_counts or not right_counts:
        return 0.0

    dot = sum(count * right_counts.get(token, 0) for token, count in left_counts.items())
    left_norm = math.sqrt(sum(count * count for count in left_counts.values()))
    right_norm = math.sqrt(sum(count * count for count in right_counts.values()))
    if not left_norm or not right_norm:
        return 0.0
    return round(dot / (left_norm * right_norm), 4)


def evidence_relevance(claim: str, evidence: str) -> float:
    """Score direct claim coverage and penalize boilerplate-like sections."""
    base_score = lexical_relevance(claim, evidence)
    claim_terms = set(tokenize(claim))
    evidence_terms = set(tokenize(evidence))
    if not claim_terms:
        return 0.0

    coverage = len(claim_terms & evidence_terms) / len(claim_terms)
    score = 0.65 * base_score + 0.35 * coverage

    if BOILERPLATE_HEADING_RE.search(evidence[:250]):
        score *= 0.25

    return round(score, 4)
