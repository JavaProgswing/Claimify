from functools import lru_cache

from fastapi import Depends, FastAPI, HTTPException
from starlette.concurrency import run_in_threadpool

from app.config import Settings, get_settings
from app.schemas import HealthResponse, RetrieveRequest, RetrieveResponse
from app.services.firecrawl_gateway import FirecrawlGateway, FirecrawlGatewayError
from app.services.retrieval_pipeline import RetrievalPipeline

app = FastAPI(
    title="Claimify API",
    version="0.1.0",
    description="Retrieves and ranks evidence for claims; it does not produce truth verdicts yet.",
)


@lru_cache
def build_pipeline() -> RetrievalPipeline:
    settings = get_settings()
    api_key = settings.firecrawl_api_key.get_secret_value() if settings.firecrawl_api_key else ""
    if not api_key:
        raise RuntimeError("FIRECRAWL_API_KEY is not configured")
    return RetrievalPipeline(gateway=FirecrawlGateway(api_key=api_key), settings=settings)


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {"name": "Claimify", "docs": "/docs", "retrieval_endpoint": "/retrieve"}


@app.get("/health", response_model=HealthResponse)
def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    return HealthResponse(status="ok", firecrawl_configured=settings.firecrawl_api_key is not None)


@app.post("/retrieve", response_model=RetrieveResponse)
async def retrieve(request: RetrieveRequest) -> RetrieveResponse:
    try:
        return await run_in_threadpool(build_pipeline().retrieve, request.claim)
    except FirecrawlGatewayError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
