from pydantic import BaseModel, Field, HttpUrl


class RetrieveRequest(BaseModel):
    claim: str = Field(min_length=3, max_length=2000)


class Candidate(BaseModel):
    title: str
    url: HttpUrl
    description: str = ""
    search_position: int
    source_tier: int
    authority_score: float
    primary_source: bool
    relevance_score: float
    candidate_score: float
    selected_for_scrape: bool = False


class EvidencePassage(BaseModel):
    source_title: str
    source_url: HttpUrl
    source_tier: int
    authority_score: float
    text: str
    relevance_score: float


class RetrieveResponse(BaseModel):
    claim: str
    searched_results: int
    scraped_pages: int
    candidates: list[Candidate]
    evidence: list[EvidencePassage]
    warnings: list[str] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    firecrawl_configured: bool
