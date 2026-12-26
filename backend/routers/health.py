"""Liveness and readiness."""

from fastapi import APIRouter, Depends, HTTPException

from backend.providers import (
    get_readiness_probe,
    readiness_detail,
    readiness_reason,
)

router = APIRouter(tags=["health"])


@router.get("/health/live")
async def liveness():
    return {"status": "ok"}


@router.get("/health/deps")
async def dependencies():
    """Which optional runtime dependencies the deployed function actually has.

    Temporary: it says which import fails after a deployment, without a log.
    """
    import importlib

    report = {}
    for name in ("fastembed", "onnxruntime", "faiss", "numpy", "huggingface_hub", "fastapi", "groq", "pydantic", "uvicorn", "httpx"):
        try:
            module = importlib.import_module(name)
            report[name] = getattr(module, "__version__", "imported")
        except Exception as error:  # noqa: BLE001 - the message is the answer
            report[name] = f"{type(error).__name__}: {error}"[:120]
    return report


@router.get("/health/ready")
async def readiness(probe=Depends(get_readiness_probe)):
    if not probe():
        raise HTTPException(
            status_code=503,
            detail=f"Service is not ready: {readiness_reason()} ({readiness_detail()})",
        )
    return {"status": "ready"}
