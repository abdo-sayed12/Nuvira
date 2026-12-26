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


@router.get("/health/ready")
async def readiness(probe=Depends(get_readiness_probe)):
    if not probe():
        raise HTTPException(
            status_code=503,
            detail=f"Service is not ready: {readiness_reason()} ({readiness_detail()})",
        )
    return {"status": "ready"}
