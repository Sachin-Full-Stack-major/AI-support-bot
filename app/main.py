"""FastAPI backend for the AI-Powered Customer Support Chatbot."""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import BASE_DIR, settings
from app.database import Database
from app.nlp_engine import ChatbotNLPEngine
from app.schemas import ChatRequest, ChatResponse, FAQCreate, FAQItem, FeedbackRequest, FeedbackResponse

STATIC_DIR = BASE_DIR / "static"


def create_app(
    *,
    db_path: Optional[Path] = None,
    use_transformers: Optional[str] = None,
) -> FastAPI:
    """Create and configure a FastAPI chatbot application instance."""
    resolved_db = db_path or settings.db_path
    resolved_tf = use_transformers if use_transformers is not None else settings.use_transformers

    db = Database(resolved_db)
    db.seed_faqs_if_empty()

    nlp = ChatbotNLPEngine(use_transformers=resolved_tf)
    nlp.refresh_index(db.list_faqs())

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield

    application = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Intelligent Customer Support & FAQ Chatbot powered by NLTK, Transformers, FastAPI, and SQLite.",
        lifespan=lifespan,
    )
    application.state.db = db
    application.state.nlp = nlp

    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if STATIC_DIR.exists():
        application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @application.get("/", include_in_schema=False)
    def serve_index():
        index_path = STATIC_DIR / "index.html"
        if not index_path.exists():
            return {"message": f"{settings.app_name} API is running. Visit /docs for Swagger UI."}
        return FileResponse(str(index_path))

    @application.get("/api/health")
    def health_check():
        return {
            "status": "ok",
            "app": settings.app_name,
            "db_path": str(db.db_path),
            "nlp": nlp.status,
        }

    @application.post("/api/chat", response_model=ChatResponse)
    def chat(payload: ChatRequest):
        started = time.perf_counter()
        user_text = payload.message.strip()
        if not user_text:
            raise HTTPException(status_code=400, detail="Message cannot be empty.")

        session = db.get_or_create_session(
            session_id=payload.session_id,
            user_id=payload.user_id or "guest",
        )
        result = nlp.generate_response(user_text, session_context=session)

        ticket_id: Optional[str] = None
        final_reply = result.reply
        if result.escalated:
            reason = (
                "User requested human agent"
                if result.intent == "human_handoff"
                else "Low NLP confidence fallback"
            )
            ticket_id = db.create_support_ticket(
                session_id=session["session_id"],
                user_id=session["user_id"],
                reason=reason,
                last_message=user_text,
                context_topic=result.topic,
            )
            final_reply = f"{result.reply} (Ticket ID: {ticket_id})"

        # Persist updated context only when a domain topic/intent was matched
        next_topic = (
            session["current_topic"]
            if result.intent in {"greeting", "thanks", "goodbye"} and session["current_topic"]
            else result.topic
        )
        next_intent = (
            session["last_intent"]
            if result.intent in {"greeting", "thanks", "goodbye", "human_handoff", "fallback_escalation"}
            else result.intent
        )
        db.update_session_context(
            session_id=session["session_id"],
            current_topic=next_topic,
            last_intent=next_intent,
            entities=result.entities,
        )

        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        message_id = db.log_interaction(
            session_id=session["session_id"],
            user_id=session["user_id"],
            user_message=user_text,
            bot_reply=final_reply,
            intent=result.intent,
            topic=result.topic,
            confidence=result.confidence,
            matched_faq_id=result.matched_faq_id,
            entities=result.entities,
            sentiment=result.sentiment,
            escalated=result.escalated,
            ticket_id=ticket_id,
            engine_used=result.engine_used,
            latency_ms=latency_ms,
        )

        return ChatResponse(
            session_id=session["session_id"],
            message_id=message_id,
            reply=final_reply,
            intent=result.intent,
            topic=result.topic,
            confidence=result.confidence,
            matched_faq_id=result.matched_faq_id,
            entities=result.entities,
            sentiment=result.sentiment,
            suggested_followups=result.suggested_followups,
            escalated=result.escalated,
            ticket_id=ticket_id,
            engine_used=result.engine_used,
            latency_ms=latency_ms,
        )

    @application.get("/api/sessions/{session_id}/history")
    def get_history(session_id: str, limit: int = Query(default=30, ge=1, le=200)):
        session = db.get_or_create_session(session_id=session_id)
        history = db.get_session_history(session_id=session_id, limit=limit)
        return {"session": session, "history": history}

    @application.post("/api/feedback", response_model=FeedbackResponse)
    def submit_feedback(payload: FeedbackRequest):
        updated = db.save_feedback(
            message_id=payload.message_id,
            helpful=payload.helpful,
            comment=payload.comment,
        )
        if not updated:
            raise HTTPException(status_code=404, detail="Interaction log not found.")
        return FeedbackResponse(
            status="recorded",
            message_id=payload.message_id,
            helpful=payload.helpful,
        )

    @application.get("/api/logs")
    def get_logs(
        limit: int = Query(default=50, ge=1, le=200),
        offset: int = Query(default=0, ge=0),
        intent: Optional[str] = None,
        escalated_only: bool = False,
        search: Optional[str] = None,
    ):
        return db.list_logs(
            limit=limit,
            offset=offset,
            intent=intent,
            escalated_only=escalated_only,
            search=search,
        )

    @application.get("/api/analytics")
    def get_analytics():
        return db.get_analytics()

    @application.get("/api/tickets")
    def get_tickets(limit: int = Query(default=50, ge=1, le=200)):
        return {"items": db.list_tickets(limit=limit)}

    @application.get("/api/faqs", response_model=list[FAQItem])
    def list_faqs():
        return db.list_faqs()

    @application.post("/api/faqs", response_model=FAQItem, status_code=201)
    def add_faq(payload: FAQCreate):
        created = db.create_faq(
            category=payload.category,
            intent=payload.intent,
            question=payload.question,
            answer=payload.answer,
            patterns=payload.patterns,
            followups=payload.followups,
        )
        nlp.refresh_index(db.list_faqs())
        return created

    @application.delete("/api/faqs/{faq_id}")
    def remove_faq(faq_id: int):
        deleted = db.delete_faq(faq_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="FAQ not found.")
        nlp.refresh_index(db.list_faqs())
        return {"status": "deleted", "id": faq_id}

    return application


app = create_app()
