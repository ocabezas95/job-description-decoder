import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.core.security import (
    InMemoryRateLimitMiddleware,
    RequestSizeLimitMiddleware,
    SecurityHeadersMiddleware,
    get_allowed_origins,
)
from backend.routes.analyze import router as analyze_router
from backend.routes.match import router as match_router
from backend.utils.env_loader import load_env_file


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_env_file(PROJECT_ROOT / ".env")

app = FastAPI(
    title="Job Description Decoder API",
    description="Analyze job descriptions and generate early-career resume tailoring suggestions.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestSizeLimitMiddleware)
app.add_middleware(
    InMemoryRateLimitMiddleware,
    protected_paths={"/analyze", "/match", "/analyze-match"},
)

app.include_router(analyze_router)
app.include_router(match_router)


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc):
    return JSONResponse(
        status_code=422,
        content={
            "detail": (
                "Invalid input. Job descriptions and resume text must be plain text, "
                "non-empty, and no more than 15,000 characters per field."
            )
        },
    )
