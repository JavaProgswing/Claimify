from dataclasses import dataclass

from app.services.firecrawl_gateway import SearchHit
from app.services.text_relevance import lexical_relevance
from app.source_policy import get_source_policy


@dataclass(frozen=True, slots=True)
class RankedCandidate:
    title: str
    url: str
    description: str
    search_position: int
    source_tier: int
    authority_score: float
    primary_source: bool
    relevance_score: float
    candidate_score: float


def rank_candidates(claim: str, hits: list[SearchHit]) -> list[RankedCandidate]:
    result_count = max(len(hits), 1)
    ranked: list[RankedCandidate] = []

    for hit in hits:
        policy = get_source_policy(hit.url)
        relevance = lexical_relevance(claim, f"{hit.title} {hit.description}")
        position_score = 1.0 - ((hit.position - 1) / max(result_count - 1, 1))
        primary_bonus = 1.0 if policy.primary else 0.0
        score = (
            0.45 * policy.authority
            + 0.30 * relevance
            + 0.15 * position_score
            + 0.10 * primary_bonus
        )
        ranked.append(
            RankedCandidate(
                title=hit.title,
                url=hit.url,
                description=hit.description,
                search_position=hit.position,
                source_tier=policy.tier,
                authority_score=policy.authority,
                primary_source=policy.primary,
                relevance_score=relevance,
                candidate_score=round(score, 4),
            )
        )

    return sorted(ranked, key=lambda candidate: candidate.candidate_score, reverse=True)
