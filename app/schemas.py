from enum import Enum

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


class EvidenceStance(str, Enum):
    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    INSUFFICIENT = "INSUFFICIENT"


class Verdict(str, Enum):
    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    DISPUTED = "DISPUTED"
    INSUFFICIENT = "INSUFFICIENT"


class NLIProbabilities(BaseModel):
    supported: float = Field(ge=0.0, le=1.0)
    contradicted: float = Field(ge=0.0, le=1.0)
    insufficient: float = Field(ge=0.0, le=1.0)


class EvidenceAssessment(EvidencePassage):
    reference_text: str
    stance: EvidenceStance
    nli_confidence: float = Field(ge=0.0, le=1.0)
    probabilities: NLIProbabilities
    contribution: float = Field(ge=0.0)
    used_in_verdict: bool


class VerificationScores(BaseModel):
    support: float = Field(ge=0.0)
    contradiction: float = Field(ge=0.0)
    insufficient: float = Field(ge=0.0)


class VerifyResponse(BaseModel):
    claim: str
    verdict: Verdict
    confidence: float = Field(ge=0.0, le=1.0)
    summary: str
    scores: VerificationScores
    model: str
    searched_results: int
    scraped_pages: int
    independent_sources: int
    candidates: list[Candidate]
    evidence: list[EvidenceAssessment]
    warnings: list[str] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    firecrawl_configured: bool
    nli_model: str
    nli_loaded: bool
