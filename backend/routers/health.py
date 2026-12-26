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


@router.get("/health/model")
async def model_probe():
    """Ask the provider for one token and report what came back.

    Temporary: it separates "the key is missing" from "the provider refused the
    call" without a log or a secret.
    """
    from backend import config

    if not config.GROQ_API_KEY:
        return {"ok": False, "reason": "no_api_key"}
    try:
        from groq import Groq

        client = Groq(api_key=config.GROQ_API_KEY, timeout=20.0)
        response = client.chat.completions.create(
            model=config.LLM_MODEL_NAME,
            messages=[{"role": "user", "content": "say ok"}],
            max_tokens=5,
        )
        return {"ok": True, "model": config.LLM_MODEL_NAME, "reply": (response.choices[0].message.content or "")[:40]}
    except Exception as error:  # noqa: BLE001 - the message is the answer
        available: list[str] = []
        try:
            from groq import Groq as _Groq

            listing = _Groq(api_key=config.GROQ_API_KEY, timeout=20.0).models.list()
            available = sorted(getattr(item, "id", "") for item in listing.data)[:40]
        except Exception:  # noqa: BLE001 - the listing is a nicety
            available = []
        return {
            "ok": False,
            "model": config.LLM_MODEL_NAME,
            "error": f"{type(error).__name__}: {error}"[:300],
            "available_models": available,
        }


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
