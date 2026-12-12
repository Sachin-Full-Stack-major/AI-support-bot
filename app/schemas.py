"""Pydantic request and response schemas for the chatbot API."""

from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000, description="User query text")
    session_id: Optional[str] = Field(
        default=None, max_length=128, description="Optional existing conversation session ID"
    )
    user_id: Optional[str] = Field(
        default="guest", max_length=128, description="Optional user identifier"
    )


class ChatResponse(BaseModel):
    session_id: str
    message_id: int
    reply: str
    intent: str
    topic: str
    confidence: float
    matched_faq_id: Optional[int] = None
    entities: dict[str, Any] = Field(default_factory=dict)
    sentiment: str = "neutral"
    suggested_followups: list[str] = Field(default_factory=list)
    escalated: bool = False
    ticket_id: Optional[str] = None
    engine_used: str
    latency_ms: float


class FeedbackRequest(BaseModel):
    message_id: int
    helpful: bool
    comment: Optional[str] = Field(default=None, max_length=500)


class FeedbackResponse(BaseModel):
    status: str
    message_id: int
    helpful: bool


class FAQCreate(BaseModel):
    category: str = Field(..., min_length=2, max_length=80)
    intent: str = Field(..., min_length=2, max_length=80)
    question: str = Field(..., min_length=5, max_length=500)
    answer: str = Field(..., min_length=5, max_length=3000)
    patterns: list[str] = Field(default_factory=list)
    followups: list[str] = Field(default_factory=list)


class FAQItem(BaseModel):
    id: int
    category: str
    intent: str
    question: str
    answer: str
    patterns: list[str]
    followups: list[str]
    created_at: str
