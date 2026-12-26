"""Application assembly.

Routers hold the HTTP surface, services hold the logic, providers choose the
implementations, and this module does nothing but wire them together and
install the middleware.
"""

import os

# Keep the model cache inside the project before anything imports the models.
os.environ["HF_HOME"] = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".hf_cache"
)

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend import config
from backend.config import required_env  # noqa: F401  (kept for existing imports)
from backend.rate_limit import client_ip, enforce, route_scope
from backend.routers import auth as auth_routes
from backend.routers import chat as chat_routes
from backend.routers import conversations as conversations_routes
from backend.routers import feedback as feedback_routes
from backend.routers import health as health_routes
from backend.routers import tts as tts_routes
from backend.services.session import (  # noqa: F401  (re-exported for tests)
    clear_session_cookies,
    set_session_cookies,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the retrieval models once, explicitly, instead of at import time."""
    from backend import providers

    try:
        providers.load_retriever()
    except Exception as error:  # a broken model must not look like a broken app
        providers.get_retriever().load_error = str(error)
        print(f"WARNING: retrieval models failed to load: {error}")
    yield


app = FastAPI(title="Nuvira Clinical RAG API", lifespan=lifespan)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Add production-grade security headers to every response."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=[config.FRONTEND_ORIGIN],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Request-ID"],
)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if request.url.path == "/api/auth/session" and request.method == "POST":
        return await call_next(request)

    scope = route_scope(request.url.path, request.method)
    ip = client_ip(request)
    try:
        await enforce(scope, (ip, request.method, request.url.path))
        if not request.cookies.get("nuvira_access_token") and not request.headers.get(
            "authorization"
        ):
            await enforce("anonymous", (ip, request.method, request.url.path))
    except HTTPException as error:
        return JSONResponse(
            {"detail": error.detail}, status_code=error.status_code, headers=error.headers
        )
    return await call_next(request)


app.include_router(health_routes.router)
app.include_router(auth_routes.router)
app.include_router(chat_routes.router)
app.include_router(conversations_routes.router)
app.include_router(tts_routes.router)
app.include_router(feedback_routes.router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.api:app", host="0.0.0.0", port=8000, reload=True)
