"""Automated tests for the AI-Powered Customer Support Chatbot."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "test_chatbot.db"
    application = create_app(db_path=db_file, use_transformers="false")
    with TestClient(application) as test_client:
        yield test_client


def test_health_and_seeded_faqs(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    payload = health.json()
    assert payload["status"] == "ok"
    assert payload["nlp"]["indexed_faqs"] >= 15

    faqs = client.get("/api/faqs")
    assert faqs.status_code == 200
    assert len(faqs.json()) >= 15


def test_web_ui_served(client: TestClient) -> None:
    res = client.get("/")
    assert res.status_code == 200
    assert "NovaSupport AI" in res.text


def test_contextual_conversation_and_entity_memory(client: TestClient) -> None:
    # Turn 1: Greeting
    t1 = client.post("/api/chat", json={"message": "Hello!"})
    assert t1.status_code == 200
    d1 = t1.json()
    assert d1["intent"] == "greeting"
    sid = d1["session_id"]

    # Turn 2: Order tracking with Order ID entity
    t2 = client.post(
        "/api/chat",
        json={"session_id": sid, "message": "Where is my order #ORD-4821?"},
    )
    assert t2.status_code == 200
    d2 = t2.json()
    assert d2["intent"] == "order_tracking"
    assert d2["entities"].get("order_id") == "#ORD-4821"
    assert "#ORD-4821" in d2["reply"]

    # Turn 3: Anaphoric follow-up ("Can I cancel it?") retains #ORD-4821
    t3 = client.post(
        "/api/chat",
        json={"session_id": sid, "message": "Can I cancel it?"},
    )
    assert t3.status_code == 200
    d3 = t3.json()
    assert d3["intent"] == "order_cancellation"
    assert d3["entities"].get("order_id") == "#ORD-4821"

    # Turn 4: Shipping follow-up ("How long does shipping take?" -> "What about international?")
    t4 = client.post(
        "/api/chat",
        json={"session_id": sid, "message": "How long does shipping take?"},
    )
    assert t4.status_code == 200
    assert t4.json()["intent"] == "shipping_times"

    t5 = client.post(
        "/api/chat",
        json={"session_id": sid, "message": "What about international?"},
    )
    assert t5.status_code == 200
    assert t5.json()["intent"] == "international_shipping"

    # Verify session history logged all 5 turns
    hist = client.get(f"/api/sessions/{sid}/history")
    assert hist.status_code == 200
    assert len(hist.json()["history"]) == 5


def test_sentiment_and_human_handoff_escalation(client: TestClient) -> None:
    res = client.post(
        "/api/chat",
        json={"message": "This is terrible, I want to talk to a human agent for #ORD-9001"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["intent"] == "human_handoff"
    assert data["escalated"] is True
    assert data["ticket_id"] is not None
    assert data["sentiment"] == "negative"
    assert data["entities"].get("order_id") == "#ORD-9001"

    tickets = client.get("/api/tickets")
    assert tickets.status_code == 200
    ticket_ids = [t["ticket_id"] for t in tickets.json()["items"]]
    assert data["ticket_id"] in ticket_ids


def test_feedback_logs_and_analytics(client: TestClient) -> None:
    chat_res = client.post("/api/chat", json={"message": "How do I reset my password?"})
    assert chat_res.status_code == 200
    msg_id = chat_res.json()["message_id"]
    assert chat_res.json()["intent"] == "password_reset"

    fb_res = client.post(
        "/api/feedback",
        json={"message_id": msg_id, "helpful": True, "comment": "Very clear"},
    )
    assert fb_res.status_code == 200
    assert fb_res.json()["helpful"] is True

    logs_res = client.get("/api/logs?search=password")
    assert logs_res.status_code == 200
    items = logs_res.json()["items"]
    assert len(items) == 1
    assert items[0]["helpful"] is True

    analytics = client.get("/api/analytics").json()
    assert analytics["total_interactions"] == 1
    assert analytics["helpful_rate_pct"] == 100.0


def test_dynamic_faq_creation_and_deletion(client: TestClient) -> None:
    create_res = client.post(
        "/api/faqs",
        json={
            "category": "Gifting",
            "intent": "gift_wrapping",
            "question": "Do you offer gift wrapping at checkout?",
            "answer": "Yes! Select 'Add Gift Wrap' during checkout for $4.99.",
            "patterns": ["gift wrap", "present wrapping", "gift message"],
            "followups": ["What payment methods do you accept?"],
        },
    )
    assert create_res.status_code == 201
    faq_id = create_res.json()["id"]

    # Newly indexed FAQ should immediately answer matching queries
    chat_res = client.post("/api/chat", json={"message": "Can I add gift wrap to my order?"})
    assert chat_res.status_code == 200
    assert chat_res.json()["intent"] == "gift_wrapping"
    assert "$4.99" in chat_res.json()["reply"]

    del_res = client.delete(f"/api/faqs/{faq_id}")
    assert del_res.status_code == 200
