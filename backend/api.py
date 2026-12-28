import os
import asyncio
import hashlib
# Use /tmp on serverless read-only filesystems; locally keep model cache on repo drive
if os.getenv("VERCEL"):
    os.environ.setdefault("HF_HOME", "/tmp/.hf_cache")
else:
    os.environ["HF_HOME"] = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".hf_cache")

from fastapi import FastAPI, HTTPException, Request, Depends, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, ConfigDict
from uuid import UUID
import httpx
import uvicorn
import io

from backend.retriever import metadata_aware_retrieve, rerank_evidence, retrieve_with_corpora
from backend.external_sources import search_verified_medical_web
from backend.generator import (
    append_fixed_disclaimer,
    generate_clinical_answer,
    greeting_response,
    no_verified_source_notice,
    no_verified_source_response,
    strip_ungrounded_references,
)
from backend.safety import detect_risk_level
from backend.dosing import contains_personal_dose, is_personal_dose_request, safe_dose_answer
from backend import tts as tts_engine
from backend import stt as stt_engine
from backend.sources_catalog import (
    is_arabic_text,
    resolve_source_metadata,
    select_language_matched_sources,
    select_sources_with_grounding,
    verify_sources,
)
from backend.arabic_sources import catalog_sources
from backend.english_sources import catalog_sources as english_catalog_sources
from backend.scope import classify_scope, detect_language, refusal_text
from backend.auth_middleware import get_current_user, get_verified_user, UserIdentity
from backend.config import AI_MAX_CONCURRENT_REQUESTS, AI_MAX_QUERY_CHARS, AI_PROVIDER_TIMEOUT_SECONDS, AI_QUEUE_TIMEOUT_SECONDS, LLM_MODEL_NAME, SUPABASE_ANON_KEY, SUPABASE_URL
from backend.rate_limit import enforce, route_scope, client_ip, account_dimension, enforce_daily_quota

def required_env(key: str) -> str:
    """Ensures a mandatory environment variable is set, otherwise fails closed."""
    val = os.getenv(key)
    if not val:
        raise RuntimeError(f"CRITICAL ERROR: Mandatory environment secret {key} is missing. Application cannot start safely.")
    return val

app = FastAPI(title="Nuvira Health Information API")

@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Add production-grade security headers to every response."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    # CSP is omitted by default to avoid breaking frontend, but can be added for production
    return response

ai_slots = asyncio.Semaphore(AI_MAX_CONCURRENT_REQUESTS)
inflight_requests: set[str] = set()
inflight_lock = asyncio.Lock()

FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
_EXTRA_ORIGINS = [o.strip().rstrip("/") for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
CORS_ORIGINS = list(dict.fromkeys([FRONTEND_ORIGIN.rstrip("/"), *_EXTRA_ORIGINS]))

# Cookie hardening. In development the app is served over plain HTTP on
# localhost, so Secure must stay off; production defaults to Secure=true.
_ENVIRONMENT = os.getenv("ENVIRONMENT", "production").strip().lower()
_COOKIE_SECURE_DEFAULT = "false" if _ENVIRONMENT in {"development", "dev", "local", "test"} else "true"
COOKIE_SECURE = os.getenv("COOKIE_SECURE", _COOKIE_SECURE_DEFAULT).strip().lower() in {"1", "true", "yes", "on"}
COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax").strip().lower()
if COOKIE_SAMESITE not in {"lax", "strict", "none"}:
    COOKIE_SAMESITE = "lax"
if COOKIE_SAMESITE == "none":
    COOKIE_SECURE = True

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Request-ID"],
)


@app.get("/")
async def root():
    return {"service": "Nuvira Health Information API", "status": "ok"}


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/health/live")
async def liveness():
    return {"status": "ok"}


@app.get("/health/ready")
async def readiness():
    from backend import retriever as retriever_module

    if getattr(retriever_module, "faiss_index", None) is None or not SUPABASE_URL:
        raise HTTPException(status_code=503, detail="Service is not ready")
    return {"status": "ready"}


_EMERGENCY_DIRECTORY: dict[str, tuple[str, str, str]] = {
    "EG": ("123", "مصر", "Egypt"),
    "SA": ("997", "السعودية", "Saudi Arabia"),
    "AE": ("998", "الإمارات", "United Arab Emirates"),
    "KW": ("112", "الكويت", "Kuwait"),
    "QA": ("999", "قطر", "Qatar"),
    "BH": ("999", "البحرين", "Bahrain"),
    "OM": ("9999", "عُمان", "Oman"),
    "JO": ("911", "الأردن", "Jordan"),
    "LB": ("140", "لبنان", "Lebanon"),
    "MA": ("15", "المغرب", "Morocco"),
    "TN": ("190", "تونس", "Tunisia"),
    "DZ": ("14", "الجزائر", "Algeria"),
    "IQ": ("122", "العراق", "Iraq"),
    "PS": ("101", "فلسطين", "Palestine"),
    "SD": ("333", "السودان", "Sudan"),
    "LY": ("193", "ليبيا", "Libya"),
    "YE": ("195", "اليمن", "Yemen"),
    "SY": ("110", "سوريا", "Syria"),
    "US": ("911", "الولايات المتحدة", "United States"),
    "CA": ("911", "كندا", "Canada"),
    "GB": ("999", "المملكة المتحدة", "United Kingdom"),
    "UK": ("999", "المملكة المتحدة", "United Kingdom"),
    "FR": ("112", "فرنسا", "France"),
    "DE": ("112", "ألمانيا", "Germany"),
    "IT": ("112", "إيطاليا", "Italy"),
    "ES": ("112", "إسبانيا", "Spain"),
    "NL": ("112", "هولندا", "Netherlands"),
    "TR": ("112", "تركيا", "Turkey"),
    "AU": ("000", "أستراليا", "Australia"),
    "IN": ("112", "الهند", "India"),
}


@app.get("/api/emergency-info")
async def get_emergency_info(request: Request):
    """Resolve country and local ambulance number from trusted proxy/IP headers."""
    code = (
        request.headers.get("x-vercel-ip-country")
        or request.headers.get("cf-ipcountry")
        or ""
    ).strip().upper()
    country_name = ""
    source = "edge-header"

    if not code or code in {"XX", "T1"}:
        source = "geo-fallback"
        async with httpx.AsyncClient(timeout=3.0) as client:
            for url, code_key, name_key in (
                ("https://get.geojs.io/v1/ip/country.json", "country", "name"),
                ("https://ipwho.is/", "country_code", "country"),
            ):
                try:
                    resp = await client.get(url)
                    if resp.status_code == 200:
                        data = resp.json()
                        candidate = str(data.get(code_key) or "").strip().upper()
                        if len(candidate) == 2 and candidate.isalpha():
                            code = candidate
                            country_name = str(data.get(name_key) or "").strip()
                            break
                except Exception:
                    continue

    if code in _EMERGENCY_DIRECTORY:
        num, ar_name, en_name = _EMERGENCY_DIRECTORY[code]
        return {
            "country_code": code,
            "country_ar": ar_name,
            "country_en": en_name,
            "number": num,
            "source": source,
        }

    if code:
        return {
            "country_code": code,
            "country_ar": country_name or code,
            "country_en": country_name or code,
            "number": "112",
            "source": source,
        }

    return {
        "country_code": "EG",
        "country_ar": "مصر (تلقائي)",
        "country_en": "Egypt (fallback)",
        "number": "123",
        "source": "default",
    }


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if request.url.path == "/api/auth/session" and request.method == "POST":
        return await call_next(request)

    scope = route_scope(request.url.path, request.method)
    ip = client_ip(request)
    try:
        # Use per-route limits from RATE_LIMIT_CONFIG with IP-based identity
        await enforce(scope, (ip, request.method, request.url.path))
        if not request.cookies.get("nuvira_access_token") and not request.headers.get("authorization"):
            await enforce("anonymous", (ip, request.method, request.url.path))
    except HTTPException as error:
        return JSONResponse({"detail": error.detail}, status_code=error.status_code, headers=error.headers)
    response = await call_next(request)
    return response


from typing import Optional, Literal

class SessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    access_token: Optional[str] = Field(default=None)
    refresh_token: Optional[str] = Field(default=None)


@app.post("/api/auth/session")
async def establish_session(request: SessionRequest):
    if not request.access_token:
        return JSONResponse({"authenticated": False})

    # This endpoint copies the client's tokens into HttpOnly cookies so that
    # cookie-based authentication keeps working alongside Bearer auth. The token
    # is fully validated on every protected request by get_verified_user, so a
    # transient JWKS/network hiccup here must not silently prevent the cookie
    # from being stored (that was one cause of unexpected logout loops).
    response = JSONResponse({"authenticated": True})
    set_session_cookies(response, request.access_token, request.refresh_token)
    return response

def set_session_cookies(response: Response, access_token: str, refresh_token: Optional[str] = None):
    """Set HTTP-only cookies for the session."""
    response.set_cookie(
        key="nuvira_access_token",
        value=access_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        path="/",
        max_age=3600 # 1 hour
    )
    if refresh_token:
        response.set_cookie(
            key="nuvira_refresh_token",
            value=refresh_token,
            httponly=True,
            secure=COOKIE_SECURE,
            samesite=COOKIE_SAMESITE,
            path="/",
            max_age=60 * 60 * 24 * 7 # 7 days
        )

@app.post("/api/auth/refresh")
async def refresh_session(request: Request):
    refresh_token = request.cookies.get("nuvira_refresh_token")
    if not refresh_token or not SUPABASE_URL or not SUPABASE_ANON_KEY:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            token_response = await client.post(
                f"{SUPABASE_URL}/auth/v1/token?grant_type=refresh_token",
                headers={"apikey": SUPABASE_ANON_KEY},
                json={"refresh_token": refresh_token},
            )
        if token_response.status_code >= 400:
            resp = JSONResponse({"authenticated": False}, status_code=401)
            clear_session_cookies(resp)
            return resp
        tokens = token_response.json()
        from backend.auth import _decode_token
        _decode_token(tokens["access_token"])
        response = JSONResponse({"authenticated": True})
        set_session_cookies(response, tokens["access_token"], tokens["refresh_token"])
        return response
    except HTTPException:
        resp = JSONResponse({"authenticated": False}, status_code=401)
        clear_session_cookies(resp)
        return resp
    except (httpx.HTTPError, KeyError, ValueError) as error:
        resp = JSONResponse({"authenticated": False}, status_code=401)
        clear_session_cookies(resp)
        return resp


@app.post("/api/auth/logout")
async def logout(response: Response):
    clear_session_cookies(response)
    return {"authenticated": False}

def clear_session_cookies(response: Response):
    response.delete_cookie(
        key="nuvira_access_token",
        path="/",
        secure=COOKIE_SECURE,
        httponly=True,
        samesite=COOKIE_SAMESITE
    )
    response.delete_cookie(
        key="nuvira_refresh_token",
        path="/",
        secure=COOKIE_SECURE,
        httponly=True,
        samesite=COOKIE_SAMESITE
    )


@app.get("/api/auth/session")
async def session(user: dict = Depends(get_verified_user)):
    return {"authenticated": True, "user": {"id": user.user_id, "email": user.email}}

from typing import Any

class MessageHistory(BaseModel):
    role: str
    content: str
    timestamp: str | None = None

class QueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=AI_MAX_QUERY_CHARS)
    conversation_id: UUID | None = None
    history: Any = None
    file_base64: str | None = None

class SourceItem(BaseModel):
    """Verified evidence reference returned with a clinical answer."""

    model_config = ConfigDict(extra="forbid")
    title: str
    publisher: str
    url: str = Field(pattern=r"^https://.+")
    retrieved_at: str

class QueryResponse(BaseModel):
    answer: str
    sources: list[SourceItem]
    risk_level: Literal["normal", "caution", "urgent"] = "normal"
    conversation_id: Optional[UUID] = None
    response_type: Optional[Literal["medical", "greeting", "off_topic", "urgent"]] = None

class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message_id: UUID
    feedback: str = Field(pattern="^(up|down)$")

class TTSRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=1, max_length=5000)
    lang: Optional[str] = Field(default=None, max_length=20)

@app.post("/api/tts")
async def generate_tts(request: TTSRequest, user: UserIdentity = Depends(get_verified_user)):
    """Speak an answer with the neural voice that matches its language/dialect."""
    from fastapi.responses import StreamingResponse

    spoken, locale, voice, rate = tts_engine.prepare(request.text, request.lang)
    if not spoken:
        # Nothing readable: answer 204 so the client falls back instead of hanging.
        return Response(status_code=204)

    pitch = tts_engine.pitch_for(locale)
    key = tts_engine.cache_key(voice, rate, pitch, spoken)
    cached = tts_engine.cache_get(key)
    if cached:
        return Response(content=cached, media_type="audio/mpeg",
                        headers={"X-Nuvira-Voice": voice, "X-Nuvira-Locale": locale})

    async def audio_stream():
        buffer = b""
        async for chunk in tts_engine.stream_audio(spoken, voice, rate, pitch):
            buffer += chunk
            yield chunk
        if buffer:
            tts_engine.cache_put(key, buffer)

    headers = {"X-Nuvira-Voice": voice, "X-Nuvira-Locale": locale}
    try:
        # Prime the stream so a failing voice can fall back before any audio is sent.
        generator = tts_engine.stream_audio(spoken, voice, rate, pitch)
        first = await generator.__anext__()
    except StopAsyncIteration:
        return Response(status_code=204)
    except Exception as error:
        print(f"TTS voice {voice} failed ({error}); trying fallbacks")
        for fallback in tts_engine.fallback_voices(locale)[1:]:
            try:
                generator = tts_engine.stream_audio(spoken, fallback, rate, tts_engine.pitch_for(fallback))
                first = await generator.__anext__()
                headers["X-Nuvira-Voice"] = fallback
                break
            except Exception as inner:
                print(f"TTS fallback {fallback} failed: {inner}")
                continue
        else:
            # Every neural voice failed: the client switches to browser speech.
            raise HTTPException(status_code=503, detail="Speech is temporarily unavailable")

    async def relay():
        buffer = first
        yield first
        try:
            async for chunk in generator:
                buffer += chunk
                yield chunk
        finally:
            if buffer:
                tts_engine.cache_put(key, buffer)

    return StreamingResponse(relay(), media_type="audio/mpeg", headers=headers)


@app.post("/api/transcribe")
async def transcribe_audio(
    http_request: Request,
    file: UploadFile = File(...),
    user: UserIdentity = Depends(get_verified_user),
):
    """Transcribe uploaded user audio via fast Whisper STT (Groq LPU + HF Space fallback)."""
    await enforce("ai_chat", (account_dimension(http_request), client_ip(http_request), http_request.url.path))
    raw = await file.read(stt_engine.MAX_AUDIO_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=400, detail="Audio file is empty")
    if len(raw) > stt_engine.MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Audio file exceeds maximum size (15 MB)")

    try:
        text = await stt_engine.transcribe_audio_fast(
            raw,
            filename=file.filename or "recording.webm",
            content_type=file.content_type or "audio/webm",
        )
        return {"text": text}
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))
    except Exception as err:
        print("Whisper STT error:", err)
        raise HTTPException(status_code=503, detail="Speech transcription is temporarily unavailable")


def _supabase_db_headers(http_request: Request) -> Optional[dict[str, str]]:
    """Build Supabase REST headers using service role key or the caller's verified JWT (RLS)."""
    if not SUPABASE_URL:
        return None
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if service_key:
        return {
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }
    auth_header = http_request.headers.get("authorization", "")
    token = auth_header.split(" ", 1)[1].strip() if auth_header.lower().startswith("bearer ") else ""
    if not token:
        token = (http_request.cookies.get("nuvira_access_token") or "").strip()
    if token and SUPABASE_ANON_KEY:
        return {
            "apikey": SUPABASE_ANON_KEY,
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }
    return None


async def _persist_chat_turn(
    http_request: Request,
    user: UserIdentity,
    conv_id: Optional[UUID],
    user_message: str,
    assistant_answer: str,
    reply_payload: Optional[dict] = None,
) -> Optional[UUID]:
    """Persist user + assistant messages in Supabase conversations/messages tables (RLS-safe)."""
    headers = _supabase_db_headers(http_request)
    if not headers:
        return conv_id
    try:
        from datetime import datetime, timezone

        now_iso = datetime.now(timezone.utc).isoformat()
        async with httpx.AsyncClient(timeout=5.0) as client:
            if not conv_id:
                resp = await client.post(
                    f"{SUPABASE_URL}/rest/v1/conversations",
                    json={"user_id": user.user_id, "title": user_message[:60]},
                    headers=headers,
                )
                if resp.status_code in (200, 201) and resp.json():
                    conv_id = UUID(str(resp.json()[0]["id"]))
            else:
                await client.patch(
                    f"{SUPABASE_URL}/rest/v1/conversations",
                    params={"id": f"eq.{conv_id}", "user_id": f"eq.{user.user_id}"},
                    json={"updated_at": now_iso},
                    headers=headers,
                )

            if conv_id:
                await client.post(
                    f"{SUPABASE_URL}/rest/v1/messages",
                    json=[
                        {
                            "conversation_id": str(conv_id),
                            "user_id": user.user_id,
                            "role": "user",
                            "content": user_message,
                        },
                        {
                            "conversation_id": str(conv_id),
                            "user_id": user.user_id,
                            "role": "assistant",
                            "content": assistant_answer,
                            "reply_json": reply_payload,
                        },
                    ],
                    headers=headers,
                )
    except Exception as e:
        print("Warning: Failed to persist chat history:", e)
    return conv_id


@app.get("/api/conversations")
async def list_conversations(http_request: Request, user: UserIdentity = Depends(get_verified_user)):
    """Fetch saved conversations and messages strictly belonging to the signed-in user."""
    headers = _supabase_db_headers(http_request)
    if not headers:
        return {"conversations": []}
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            conv_resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/conversations",
                params={
                    "user_id": f"eq.{user.user_id}",
                    "select": "id,title,created_at,updated_at",
                    "order": "updated_at.desc",
                    "limit": "40",
                },
                headers=headers,
            )
            if conv_resp.status_code != 200:
                return {"conversations": []}
            convs = conv_resp.json() or []
            if not convs:
                return {"conversations": []}

            conv_ids = ",".join(str(c["id"]) for c in convs if c.get("id"))
            msg_resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/messages",
                params={
                    "conversation_id": f"in.({conv_ids})",
                    "user_id": f"eq.{user.user_id}",
                    "select": "id,conversation_id,role,content,reply_json,created_at",
                    "order": "created_at.asc",
                },
                headers=headers,
            )
            msgs_by_conv: dict[str, list[dict]] = {}
            if msg_resp.status_code == 200:
                for row in msg_resp.json() or []:
                    cid = str(row.get("conversation_id", ""))
                    if not cid:
                        continue
                    msgs_by_conv.setdefault(cid, []).append(
                        {
                            "id": str(row.get("id")),
                            "role": row.get("role"),
                            "body": row.get("content", ""),
                            "reply": row.get("reply_json") or undefined_none(),
                            "timestamp": row.get("created_at"),
                        }
                    )

            result = []
            for conv in convs:
                cid = str(conv.get("id"))
                conv_msgs = msgs_by_conv.get(cid, [])
                if not conv_msgs:
                    continue
                result.append(
                    {
                        "id": cid,
                        "title": conv.get("title") or "Conversation",
                        "conversationId": cid,
                        "messages": conv_msgs,
                        "updatedAt": conv.get("updated_at") or conv.get("created_at"),
                    }
                )
            return {"conversations": result}
    except Exception as e:
        print("Warning: Failed to list conversations:", e)
        return {"conversations": []}


def undefined_none():
    return None


@app.delete("/api/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: UUID,
    http_request: Request,
    user: UserIdentity = Depends(get_verified_user),
):
    """Delete a conversation owned by the signed-in user."""
    headers = _supabase_db_headers(http_request)
    if not headers:
        return {"deleted": False}
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.delete(
                f"{SUPABASE_URL}/rest/v1/conversations",
                params={"id": f"eq.{conversation_id}", "user_id": f"eq.{user.user_id}"},
                headers=headers,
            )
            return {"deleted": resp.status_code in (200, 204)}
    except Exception as e:
        print("Warning: Failed to delete conversation:", e)
        return {"deleted": False}


@app.post("/api/chat", response_model=QueryResponse)
async def chat_endpoint(
    query_request: QueryRequest, 
    http_request: Request, 
    user: UserIdentity = Depends(get_verified_user)
):
    # IDOR Prevention: If conversation_id is provided, verify ownership.
    # Without a service-role key the app runs in stateless mode (no chat
    # persistence), so there is no stored conversation to leak and the DB
    # ownership lookup cannot run. Guarding here prevents a misleading 500.
    if query_request.conversation_id and os.getenv("SUPABASE_SERVICE_ROLE_KEY"):
        from backend.authorization import require_conversation_owner
        await require_conversation_owner(str(query_request.conversation_id), user)

    http_request.state.user = user

    # 1. Deterministic Emergency Check FIRST, ALWAYS — never delayed by quotas,
    #    file parsing, retrieval, or any model call, and never suppressed.
    safety_result = detect_risk_level(query_request.message)
    if safety_result["risk_level"] == "urgent":
        req_lang = detect_language(query_request.message)
        try:
            geo = await asyncio.wait_for(get_emergency_info(http_request), timeout=1.2)
        except Exception:
            geo = {"country_ar": "موقعك", "country_en": "your location", "number": "112"}
        if req_lang == "ar":
            urgent_text = (
                f"{safety_result['guidance']}\n\n"
                f"رقم الطوارئ المحلي ({geo.get('country_ar') or geo.get('country_code') or 'موقعك'}): {geo['number']}."
            )
        else:
            urgent_text = (
                f"{safety_result['guidance']}\n\n"
                f"Local emergency number ({geo.get('country_en') or geo.get('country_code') or 'your location'}): {geo['number']}."
            )
        urgent_answer = append_fixed_disclaimer(urgent_text, req_lang)
        conv_id = await _persist_chat_turn(
            http_request,
            user,
            query_request.conversation_id,
            query_request.message,
            urgent_answer,
            {"sources": [], "risk_level": "urgent", "response_type": "urgent"},
        )
        return QueryResponse(
            answer=urgent_answer,
            sources=[],
            risk_level="urgent",
            conversation_id=conv_id,
            response_type="urgent",
        )

    await enforce("ai_chat", (account_dimension(http_request), client_ip(http_request), http_request.url.path))
    await enforce_daily_quota(user.user_id)
    await enforce("rag_retrieval", (user.user_id, http_request.url.path))
    request_key = hashlib.sha256(f"{user.user_id}|{query_request.message}".encode("utf-8")).hexdigest()
    async with inflight_lock:
        if request_key in inflight_requests:
            raise HTTPException(status_code=409, detail="A matching request is already being processed")
        inflight_requests.add(request_key)
    acquired = False
    try:
        try:
            await asyncio.wait_for(ai_slots.acquire(), timeout=AI_QUEUE_TIMEOUT_SECONDS)
            acquired = True
        except asyncio.TimeoutError:
            raise HTTPException(status_code=429, detail="The health information service is busy. Please try again shortly.")

        try:
            # Handle file attachments (PDFs, PPTX, or Images via local extract + HF Qwen2.5-VL)
            from backend.document_vision import extract_document_context

            extracted_doc_text = ""
            if query_request.file_base64:
                try:
                    extracted_doc_text = await extract_document_context(
                        query_request.file_base64,
                        query_request.message,
                    )
                except ValueError as file_err:
                    raise HTTPException(status_code=400, detail=str(file_err))
                except Exception as file_err:
                    print("Error processing attached document:", file_err)

            final_file_base64 = None
            final_message = query_request.message
            doc_context_for_llm = extracted_doc_text
            if not doc_context_for_llm and query_request.file_base64:
                doc_context_for_llm = "A file was attached, but no readable text or visual values could be extracted from it."

            retrieval_text = (
                f"{final_message}\n\n{extracted_doc_text[:1200]}".strip()
                if extracted_doc_text
                else final_message
            )

            clean_history = []
            if query_request.history and isinstance(query_request.history, list):
                for msg in query_request.history:
                    try:
                        role = ""
                        content = ""
                        if hasattr(msg, "role"):
                            role = str(getattr(msg, "role", "")).lower()
                            content = str(getattr(msg, "content", "")).strip()
                        elif isinstance(msg, dict):
                            role = str(msg.get("role", "")).lower()
                            content = str(msg.get("content", "")).strip()
                        
                        if not content or "Welcome to Nuvira" in content:
                            continue
                        
                        if role not in ["user", "assistant"]:
                            role = "user"
                            
                        clean_history.append({"role": role, "content": content})
                    except Exception:
                        continue

            search_query_context = retrieval_text
            if len(clean_history) >= 2:
                last_user = clean_history[-2]["content"]
                last_asst = clean_history[-1]["content"]
                search_query_context = f"Previous Context: {last_user} -> {last_asst}\n\nCurrent Topic: {retrieval_text}"

            # 2. Scope gate: Nuvira answers health-information questions only.
            scope = classify_scope(query_request.message)
            if scope == "off_topic" and not query_request.file_base64:
                req_lang = detect_language(query_request.message)
                refusal = append_fixed_disclaimer(refusal_text(req_lang), req_lang)
                conv_id = await _persist_chat_turn(
                    http_request,
                    user,
                    query_request.conversation_id,
                    query_request.message,
                    refusal,
                    {"sources": [], "risk_level": "normal", "response_type": "off_topic"},
                )
                return QueryResponse(
                    answer=refusal,
                    sources=[],
                    risk_level="normal",
                    conversation_id=conv_id,
                    response_type="off_topic",
                )

            # 3. Greeting Check
            greeting = greeting_response(final_message) if not query_request.file_base64 else None
            if greeting is not None:
                req_lang = detect_language(final_message)
                greeting_with_disclaimer = append_fixed_disclaimer(greeting, req_lang)
                conv_id = await _persist_chat_turn(
                    http_request,
                    user,
                    query_request.conversation_id,
                    query_request.message,
                    greeting_with_disclaimer,
                    {"sources": [], "risk_level": "normal", "response_type": "greeting"},
                )
                return QueryResponse(
                    answer=greeting_with_disclaimer,
                    sources=[],
                    risk_level="normal",
                    conversation_id=conv_id,
                    response_type="greeting",
                )
            else:
                from datetime import datetime, timezone
                from backend.generator import translate_to_english_medical_query
                english_query = await asyncio.to_thread(translate_to_english_medical_query, search_query_context)

                corpus_bundle = await asyncio.wait_for(
                    asyncio.to_thread(
                        retrieve_with_corpora,
                        retrieval_text,
                        5,
                        user.user_id,
                        english_query,
                    ),
                    timeout=AI_PROVIDER_TIMEOUT_SECONDS,
                )
                retrieved_chunks = corpus_bundle.get("publisher_chunks", [])
                corpus_chunks = corpus_bundle.get("corpus_chunks", [])
                top_chunks = await asyncio.wait_for(
                    asyncio.to_thread(rerank_evidence, english_query, retrieved_chunks, 5),
                    timeout=AI_PROVIDER_TIMEOUT_SECONDS,
                )

                def _extract_verified_sources(chunks_list: list) -> list[dict]:
                    allowed_urls: set[str] = set()
                    candidates: list[dict] = []
                    for chunk in chunks_list:
                        meta = chunk.get("metadata", {}) or {}
                        if meta.get("citable") is False:
                            continue
                        resolved = resolve_source_metadata(meta)
                        if resolved:
                            allowed_urls.add(resolved["url"])
                            candidates.append({**resolved, "retrieved_at": retrieved_at})
                    return verify_sources(
                        candidates,
                        allowed_urls=allowed_urls,
                        max_items=5,
                        retrieved_at=retrieved_at,
                    )

                retrieved_at = datetime.now(timezone.utc).isoformat()
                verified_source_dicts = _extract_verified_sources(top_chunks)
                catalog_dicts = []

                if not top_chunks or not verified_source_dicts:
                    web_query = query_request.message if detect_language(query_request.message) == "en" else english_query
                    try:
                        external_chunks = await asyncio.wait_for(
                            asyncio.to_thread(search_verified_medical_web, web_query, 4),
                            timeout=5.0,
                        )
                    except Exception:
                        external_chunks = []
                    if external_chunks:
                        top_chunks = external_chunks
                        verified_source_dicts = _extract_verified_sources(top_chunks)

                publisher_active = top_chunks if verified_source_dicts else []
                active_chunks = publisher_active + list(corpus_chunks)
                raw_answer = await asyncio.wait_for(
                    asyncio.to_thread(
                        generate_clinical_answer,
                        final_message,
                        active_chunks,
                        final_file_base64,
                        clean_history,
                        doc_context_for_llm,
                    ),
                    timeout=AI_PROVIDER_TIMEOUT_SECONDS,
                )
                cleaned_answer = strip_ungrounded_references(raw_answer)
                # Personal doses are never acceptable, whatever the model produced.
                if is_personal_dose_request(query_request.message) and contains_personal_dose(cleaned_answer):
                    print("Dosing guard: replaced a personal-dose answer with the safe response")
                    cleaned_answer = safe_dose_answer(
                        detect_language(cleaned_answer or query_request.message)
                    )
                answer_is_arabic = is_arabic_text(cleaned_answer or query_request.message)

                def _topic_catalog(catalog_fn):
                    """Pick catalog links from the patient's own words first.

                    The answer mentions everything the model explained (headache,
                    breathing, chest pain), so letting it drive the catalog pulled
                    stroke and asthma pages into a blood-pressure answer. The
                    question decides the topic; the answer only fills in when the
                    question alone matches too little.
                    """

                    def pick(topic_text, *, max_items=3, retrieved_at=None):
                        items = catalog_fn(query_request.message, max_items=max_items, retrieved_at=retrieved_at)
                        if items:
                            return items
                        return catalog_fn(topic_text, max_items=max_items, retrieved_at=retrieved_at)

                    return pick

                citation_bundle = select_sources_with_grounding(
                    answer_is_arabic=answer_is_arabic,
                    topic_text=f"{query_request.message}\n{cleaned_answer}",
                    retrieved_sources=verified_source_dicts,
                    catalog_sources_fn=_topic_catalog(catalog_sources),
                    english_catalog_sources_fn=_topic_catalog(english_catalog_sources),
                    max_items=5,
                    retrieved_at=retrieved_at,
                )
                verified_source_dicts = citation_bundle["sources"]

                if not verified_source_dicts:
                    notice = no_verified_source_notice(final_message)
                    base_answer = f"{notice}\n\n{cleaned_answer}".strip() if cleaned_answer else no_verified_source_response(final_message)
                else:
                    base_answer = cleaned_answer
                response_lang = "ar" if answer_is_arabic else detect_language(cleaned_answer or query_request.message)
                answer = append_fixed_disclaimer(base_answer, response_lang)
        finally:
            if acquired:
                ai_slots.release()
        
        sources = [SourceItem(**src) for src in verified_source_dicts]

        # Include risk_level and conversation_id in response
        response_risk_level = safety_result["risk_level"] if "safety_result" in locals() else "normal"
            
        # Persist chat history per user in Supabase (RLS or service role).
        conv_id = await _persist_chat_turn(
            http_request,
            user,
            query_request.conversation_id,
            query_request.message,
            answer,
            {
                "answer": answer,
                "sources": verified_source_dicts,
                "risk_level": response_risk_level,
                "response_type": "medical",
            },
        )
            
        return QueryResponse(
                answer=answer,
                sources=sources,
                risk_level=response_risk_level,
                conversation_id=conv_id,
                response_type="medical",
            )
        
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="The health information service timed out. Please try again.")
    except ValueError as err:
        print("Chat 422 ValueError:", repr(err))
        raise HTTPException(status_code=422, detail="Invalid request")
    except Exception:
        raise HTTPException(status_code=503, detail="The health information service is temporarily unavailable")
    finally:
        async with inflight_lock:
            inflight_requests.discard(request_key)

@app.post("/api/feedback")
async def submit_feedback(request: FeedbackRequest, http_request: Request, user: UserIdentity = Depends(get_verified_user)):
    try:
        headers = _supabase_db_headers(http_request)
        if headers:
            async with httpx.AsyncClient(timeout=5) as client:
                await client.post(
                    f"{SUPABASE_URL}/rest/v1/feedback",
                    json={
                        "user_id": user.user_id,
                        "message_id": str(request.message_id),
                        "feedback": request.feedback
                    },
                    headers={
                        "apikey": service_key,
                        "Authorization": f"Bearer {service_key}",
                        "Prefer": "resolution=merge-duplicates"
                    }
                )
        print(f"✅ Feedback Received! Message ID: {request.message_id} | Type: {request.feedback}")
        return {"success": True}
    except Exception as e:
        print("Feedback error:", e)
        raise HTTPException(status_code=503, detail="Feedback is temporarily unavailable")

if __name__ == "__main__":
    uvicorn.run("backend.api:app", host="0.0.0.0", port=8000, reload=True)