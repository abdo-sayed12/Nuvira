"""Speech synthesis for an answer."""

from fastapi import APIRouter, Depends
from fastapi.responses import Response, StreamingResponse

from backend.auth_middleware import UserIdentity, get_verified_user
from backend.providers import get_tts_service
from backend.schemas import TTSRequest
from backend.services.tts_service import TtsService

router = APIRouter(tags=["tts"])


@router.post("/api/tts")
async def generate_tts(
    request: TTSRequest,
    user: UserIdentity = Depends(get_verified_user),
    service: TtsService = Depends(get_tts_service),
):
    speech = await service.prepare(request.text)
    if speech is None:
        return Response(content=b"", media_type="audio/mpeg")

    cached = service.cached(speech)
    if cached is not None:
        return Response(content=cached, media_type="audio/mpeg")

    return StreamingResponse(service.stream(speech), media_type="audio/mpeg")
