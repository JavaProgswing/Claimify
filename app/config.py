from functools import lru_cache

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    firecrawl_api_key: SecretStr | None = None
    search_result_limit: int = Field(default=10, ge=1, le=100)
    scrape_top_k: int = Field(default=3, ge=1, le=10)
    evidence_chunks_per_page: int = Field(default=1, ge=1, le=10)
    search_location: str = Field(default="India", min_length=2, max_length=100)
    chunk_size: int = Field(default=1200, ge=300, le=5000)
    chunk_overlap: int = Field(default=180, ge=0, le=1000)
    nli_model_name: str = "cross-encoder/nli-deberta-v3-small"
    nli_device: str = "auto"
    nli_max_length: int = Field(default=512, ge=128, le=512)
    verdict_min_score: float = Field(default=0.12, ge=0.0, le=1.0)
    verdict_dispute_ratio: float = Field(default=0.70, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_related_limits(self) -> "Settings":
        if self.scrape_top_k > self.search_result_limit:
            raise ValueError("SCRAPE_TOP_K cannot exceed SEARCH_RESULT_LIMIT")
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
        if self.nli_device not in {"auto", "cpu", "cuda"}:
            raise ValueError("NLI_DEVICE must be auto, cpu, or cuda")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
