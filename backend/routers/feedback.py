"""Thumbs up/down on an assistant message."""

from fastapi import APIRouter, Depends, HTTPException

from backend.auth_middleware import UserIdentity, get_verified_user
from backend.providers import get_feedback_service
from backend.schemas import FeedbackRequest
from backend.services.feedback_service import FeedbackService, FeedbackUnavailable

router = APIRouter(tags=["feedback"])


@router.post("/api/feedback")
async def submit_feedback(
    request: FeedbackRequest,
    user: UserIdentity = Depends(get_verified_user),
    service: FeedbackService = Depends(get_feedback_service),
):
    try:
        await service.record(user.user_id, str(request.message_id), request.feedback)
    except FeedbackUnavailable as error:
        print("Feedback error:", error)
        raise HTTPException(status_code=503, detail="Feedback is temporarily unavailable")

    print(f"Feedback received: {request.message_id} | {request.feedback}")
    return {"success": True}
