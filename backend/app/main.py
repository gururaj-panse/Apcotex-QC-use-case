import logging
import time
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import router
from app.core.config import settings
from app.core.logging import configure_logging
from app.modules.auth.router import router as auth_router
from app.modules.cases.files_api import router as files_router
from app.modules.cases.reports import router as reports_router
from app.modules.cases.router import router as cases_router
from app.modules.knowledge.api import router as knowledge_router
from app.modules.knowledge.worker_process import lifespan

configure_logging(settings.log_level)
logger = logging.getLogger("apcotex.http")
app = FastAPI(title="Apcotex Complaint Platform", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Request-ID", "X-Requested-With"],
    expose_headers=["X-Request-ID"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = str(uuid4())
    request.state.request_id = request_id
    started = time.monotonic()
    try:
        response = await call_next(request)
    except Exception:
        # Do not log request bodies, headers, or source documents.
        logger.error("request_failed request_id=%s", request_id)
        response = JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "internal_error",
                    "message": "Unexpected server error.",
                    "request_id": request_id,
                }
            },
        )
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "request_id=%s method=%s status=%s duration_ms=%.1f",
        request_id,
        request.method,
        response.status_code,
        (time.monotonic() - started) * 1000,
    )
    return response


app.include_router(router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(cases_router, prefix="/api/v1")
app.include_router(files_router, prefix="/api/v1")
app.include_router(reports_router, prefix="/api/v1")
app.include_router(knowledge_router, prefix="/api/v1")
