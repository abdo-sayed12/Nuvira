"""The signed-in user's own chat history.

The browser used to keep every conversation in localStorage, which meant a
health question stayed on the device and travelled with it. History now lives
in the database, scoped to the account, and the browser only asks for it.
"""

from fastapi import APIRouter, Depends, HTTPException

from backend.auth_middleware import UserIdentity, get_verified_user
from backend.repositories import supabase
from backend.schemas import ConversationDetail, ConversationItem, MessageItem

router = APIRouter(tags=["conversations"])


@router.get("/api/conversations", response_model=list[ConversationItem])
async def list_conversations(user: UserIdentity = Depends(get_verified_user)):
    try:
        rows = await supabase.list_conversations(user.user_id)
    except supabase.SupabaseUnavailable:
        raise HTTPException(status_code=503, detail="History is temporarily unavailable")
    except supabase.SupabaseError:
        raise HTTPException(status_code=503, detail="History is temporarily unavailable")
    return [
        ConversationItem(
            id=str(row.get("id")),
            title=row.get("title"),
            created_at=row.get("created_at"),
        )
        for row in rows
    ]


@router.get("/api/conversations/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: str, user: UserIdentity = Depends(get_verified_user)
):
    try:
        rows = await supabase.list_messages(conversation_id, user.user_id)
    except supabase.SupabaseUnavailable:
        raise HTTPException(status_code=503, detail="History is temporarily unavailable")
    except supabase.SupabaseError:
        raise HTTPException(status_code=503, detail="History is temporarily unavailable")
    if not rows:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return ConversationDetail(
        id=conversation_id,
        messages=[
            MessageItem(
                id=str(row.get("id")),
                role=row.get("role", "assistant"),
                content=row.get("content", ""),
                created_at=row.get("created_at"),
            )
            for row in rows
        ],
    )


@router.delete("/api/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: str, user: UserIdentity = Depends(get_verified_user)
):
    try:
        deleted = await supabase.delete_conversation(conversation_id, user.user_id)
    except supabase.SupabaseUnavailable:
        raise HTTPException(status_code=503, detail="History is temporarily unavailable")
    except supabase.SupabaseError:
        raise HTTPException(status_code=503, detail="History is temporarily unavailable")
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"deleted": True}
