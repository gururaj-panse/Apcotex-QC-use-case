from fastapi import APIRouter

router = APIRouter()


@router.get("/health", tags=["operations"])
def health() -> dict[str, str]:
    """Process liveness only; does not assert database or integration readiness."""
    return {"status": "ok", "service": "apcotex-api", "phase": "foundation"}
