from app.config import Settings
from app.schemas import Candidate, EvidencePassage, RetrieveResponse
from app.services.candidate_ranker import RankedCandidate, rank_candidates
from app.services.chunker import chunk_markdown
from app.services.firecrawl_gateway import FirecrawlGateway, FirecrawlGatewayError
from app.services.text_relevance import evidence_relevance


class RetrievalPipeline:
    def __init__(self, gateway: FirecrawlGateway, settings: Settings) -> None:
        self.gateway = gateway
        self.settings = settings

    def retrieve(self, claim: str) -> RetrieveResponse:
        normalized_claim = " ".join(claim.split())
        hits = self.gateway.search(
            query=normalized_claim,
            limit=self.settings.search_result_limit,
            location=self.settings.search_location,
        )
        ranked = rank_candidates(normalized_claim, hits)
        scrape_eligible = [candidate for candidate in ranked if candidate.source_tier < 5]
        selected = scrape_eligible[: self.settings.scrape_top_k]

        evidence: list[EvidencePassage] = []
        warnings: list[str] = []
        scraped_pages = 0

        for candidate in selected:
            try:
                markdown = self.gateway.scrape_markdown(candidate.url)
            except FirecrawlGatewayError as exc:
                warnings.append(str(exc))
                continue
            if not markdown:
                warnings.append(f"Firecrawl returned no markdown for {candidate.url}")
                continue

            scraped_pages += 1
            page_evidence = self._rank_page_chunks(normalized_claim, candidate, markdown)
            evidence.extend(page_evidence[: self.settings.evidence_chunks_per_page])

        evidence.sort(key=lambda passage: passage.relevance_score, reverse=True)
        selected_urls = {candidate.url for candidate in selected}

        return RetrieveResponse(
            claim=normalized_claim,
            searched_results=len(hits),
            scraped_pages=scraped_pages,
            candidates=[
                Candidate(
                    title=candidate.title,
                    url=candidate.url,
                    description=candidate.description,
                    search_position=candidate.search_position,
                    source_tier=candidate.source_tier,
                    authority_score=candidate.authority_score,
                    primary_source=candidate.primary_source,
                    relevance_score=candidate.relevance_score,
                    candidate_score=candidate.candidate_score,
                    selected_for_scrape=candidate.url in selected_urls,
                )
                for candidate in ranked
            ],
            evidence=evidence,
            warnings=warnings,
        )

    def _rank_page_chunks(
        self,
        claim: str,
        candidate: RankedCandidate,
        markdown: str,
    ) -> list[EvidencePassage]:
        chunks = chunk_markdown(
            markdown,
            chunk_size=self.settings.chunk_size,
            overlap=self.settings.chunk_overlap,
        )
        passages = [
            EvidencePassage(
                source_title=candidate.title,
                source_url=candidate.url,
                source_tier=candidate.source_tier,
                authority_score=candidate.authority_score,
                text=chunk,
                relevance_score=evidence_relevance(claim, chunk),
            )
            for chunk in chunks
        ]
        return sorted(passages, key=lambda passage: passage.relevance_score, reverse=True)
