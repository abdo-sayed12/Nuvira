"""Request and response models shared by the routers and services."""

from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend import config


class SessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    access_token: Optional[str] = Field(default=None)
    refresh_token: Optional[str] = Field(default=None)


class QueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=config.AI_MAX_QUERY_CHARS)
    conversation_id: Optional[UUID] = None
    history: Any = None
    file_base64: Optional[str] = None


class SourceItem(BaseModel):
    """A verified source: a real page the answer may be checked against."""

    title: str
    publisher: str = ""
    url: str = ""
    retrieved_at: Optional[str] = None


class QueryResponse(BaseModel):
    conversation_id: Optional[str] = None
    answer: str
    risk_level: str = "normal"
    sources: list[SourceItem]


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message_id: UUID
    feedback: str = Field(pattern="^(up|down)$")


class TTSRequest(BaseModel):
    text: str


class ConversationItem(BaseModel):
    """One row in the history sidebar."""

    id: str
    title: Optional[str] = None
    created_at: Optional[str] = None


class MessageItem(BaseModel):
    """One stored turn."""

    id: str
    role: str
    content: str
    created_at: Optional[str] = None


class ConversationDetail(BaseModel):
    id: str
    title: Optional[str] = None
    messages: list[MessageItem]
