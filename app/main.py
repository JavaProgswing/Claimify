from functools import lru_cache
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from app.config import Settings, get_settings
from app.schemas import HealthResponse, RetrieveRequest, RetrieveResponse, VerifyResponse
from app.services.firecrawl_gateway import FirecrawlGateway, FirecrawlGatewayError
from app.services.nli import LocalNLIClassifier, NLIModelError
from app.services.retrieval_pipeline import RetrievalPipeline
from app.services.verification_pipeline import VerificationPipeline

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(
    title="Claimify API",
    version="0.3.0",
    description="Retrieves evidence and verifies factual claims with local NLI.",
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@lru_cache
def build_pipeline() -> RetrievalPipeline:
    settings = get_settings()
    api_key = settings.firecrawl_api_key.get_secret_value() if settings.firecrawl_api_key else ""
    if not api_key:
        raise RuntimeError("FIRECRAWL_API_KEY is not configured")
    return RetrievalPipeline(gateway=FirecrawlGateway(api_key=api_key), settings=settings)


@lru_cache
def build_classifier() -> LocalNLIClassifier:
    settings = get_settings()
    return LocalNLIClassifier(
        model_name=settings.nli_model_name,
        device=settings.nli_device,
        max_length=settings.nli_max_length,
    )


@lru_cache
def build_verification_pipeline() -> VerificationPipeline:
    return VerificationPipeline(
        retrieval=build_pipeline(),
        classifier=build_classifier(),
        settings=get_settings(),
    )


@app.get("/", include_in_schema=False)
def root() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api", include_in_schema=False)
def api_info() -> dict[str, str]:
    return {
        "name": "Claimify",
        "docs": "/docs",
        "retrieval_endpoint": "/retrieve",
        "verification_endpoint": "/verify",
    }


@app.get("/health", response_model=HealthResponse)
def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    classifier = build_classifier()
    return HealthResponse(
        status="ok",
        firecrawl_configured=settings.firecrawl_api_key is not None,
        nli_model=settings.nli_model_name,
        nli_loaded=classifier.loaded,
    )


@app.post("/retrieve", response_model=RetrieveResponse)
async def retrieve(request: RetrieveRequest) -> RetrieveResponse:
    try:
        return await run_in_threadpool(build_pipeline().retrieve, request.claim)
    except FirecrawlGatewayError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/verify", response_model=VerifyResponse)
async def verify(request: RetrieveRequest) -> VerifyResponse:
    try:
        return await run_in_threadpool(build_verification_pipeline().verify, request.claim)
    except FirecrawlGatewayError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except NLIModelError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
