"""The clinical chat endpoint."""

from fastapi import APIRouter, Depends, HTTPException, Request

from backend import authorization
from backend.auth_middleware import UserIdentity, get_verified_user
from backend.providers import get_chat_service, get_ownership_checker
from backend.rate_limit import (
    account_dimension,
    client_ip,
    enforce,
    enforce_daily_quota,
)
from backend.schemas import QueryRequest, QueryResponse, SourceItem
from backend.services.chat_service import (
    AssistantBusy,
    AssistantTimeout,
    AssistantUnavailable,
    ChatService,
    DuplicateRequest,
    InvalidRequest,
)

router = APIRouter(tags=["chat"])


@router.post("/api/chat", response_model=QueryResponse)
async def chat_endpoint(
    query_request: QueryRequest,
    http_request: Request,
    user: UserIdentity = Depends(get_verified_user),
    service: ChatService = Depends(get_chat_service),
    ownership_checker=Depends(get_ownership_checker),
):
    # IDOR prevention: a supplied conversation_id must belong to this user.
    if query_request.conversation_id:
        await authorization.require_conversation_owner(
            str(query_request.conversation_id), user, ownership_checker
        )

    http_request.state.user = user
    await enforce(
        "ai_chat",
        (account_dimension(http_request), client_ip(http_request), http_request.url.path),
    )
    await enforce_daily_quota(user.user_id)
    await enforce("rag_retrieval", (user.user_id, http_request.url.path))

    try:
        result = await service.answer(
            user_id=user.user_id,
            message=query_request.message,
            conversation_id=(
                str(query_request.conversation_id) if query_request.conversation_id else None
            ),
            history=query_request.history,
            file_base64=query_request.file_base64,
        )
    except DuplicateRequest as error:
        raise HTTPException(status_code=409, detail=str(error))
    except AssistantBusy:
        # Known bug, preserved on purpose: the original endpoint turned every
        # non-timeout exception into 503, so "the assistant is busy" arrives as
        # 503 rather than 429. Listed in the Phase 2 bug report, not fixed here.
        raise HTTPException(
            status_code=503, detail="The clinical assistant is temporarily unavailable"
        )
    except AssistantTimeout as error:
        raise HTTPException(status_code=504, detail=str(error))
    except InvalidRequest:
        raise HTTPException(status_code=422, detail="Invalid clinical request")
    except AssistantUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error))

    return QueryResponse(
        conversation_id=result.conversation_id,
        answer=result.answer,
        risk_level=result.risk_level,
        sources=[
            SourceItem(
                title=source.title,
                publisher=source.publisher,
                url=source.url,
                retrieved_at=source.retrieved_at,
            )
            for source in result.sources
        ],
    )
