"""SQLite database management for FAQs, sessions, contextual state, and interaction logs."""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from app.seed_data import SEED_FAQS


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    """Thread-safe SQLite repository for the AI chatbot."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS faqs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    intent TEXT NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    patterns_json TEXT NOT NULL DEFAULT '[]',
                    followups_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL DEFAULT 'guest',
                    current_topic TEXT NOT NULL DEFAULT '',
                    last_intent TEXT NOT NULL DEFAULT '',
                    entities_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS interaction_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    user_id TEXT NOT NULL DEFAULT 'guest',
                    user_message TEXT NOT NULL,
                    bot_reply TEXT NOT NULL,
                    intent TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    matched_faq_id INTEGER,
                    entities_json TEXT NOT NULL DEFAULT '{}',
                    sentiment TEXT NOT NULL DEFAULT 'neutral',
                    escalated INTEGER NOT NULL DEFAULT 0,
                    ticket_id TEXT,
                    engine_used TEXT NOT NULL,
                    latency_ms REAL NOT NULL,
                    helpful INTEGER,
                    feedback_comment TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE,
                    FOREIGN KEY (matched_faq_id) REFERENCES faqs(id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS support_tickets (
                    ticket_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    user_id TEXT NOT NULL DEFAULT 'guest',
                    reason TEXT NOT NULL,
                    last_message TEXT NOT NULL,
                    context_topic TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'open',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_logs_session
                    ON interaction_logs(session_id, id);
                CREATE INDEX IF NOT EXISTS idx_logs_created
                    ON interaction_logs(created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_logs_intent
                    ON interaction_logs(intent);
                """
            )

    def seed_faqs_if_empty(self) -> int:
        with self.connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM faqs").fetchone()[0]
            if count > 0:
                return 0
            now = _utc_now()
            conn.executemany(
                """
                INSERT INTO faqs (category, intent, question, answer, patterns_json, followups_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        item["category"],
                        item["intent"],
                        item["question"],
                        item["answer"],
                        json.dumps(item.get("patterns", [])),
                        json.dumps(item.get("followups", [])),
                        now,
                    )
                    for item in SEED_FAQS
                ],
            )
            return len(SEED_FAQS)

    @staticmethod
    def _row_to_faq(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "category": row["category"],
            "intent": row["intent"],
            "question": row["question"],
            "answer": row["answer"],
            "patterns": json.loads(row["patterns_json"] or "[]"),
            "followups": json.loads(row["followups_json"] or "[]"),
            "created_at": row["created_at"],
        }

    def list_faqs(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM faqs ORDER BY id ASC").fetchall()
            return [self._row_to_faq(r) for r in rows]

    def create_faq(
        self,
        category: str,
        intent: str,
        question: str,
        answer: str,
        patterns: list[str] | None = None,
        followups: list[str] | None = None,
    ) -> dict[str, Any]:
        now = _utc_now()
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO faqs (category, intent, question, answer, patterns_json, followups_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    category.strip(),
                    intent.strip(),
                    question.strip(),
                    answer.strip(),
                    json.dumps(patterns or []),
                    json.dumps(followups or []),
                    now,
                ),
            )
            faq_id = cursor.lastrowid
            row = conn.execute("SELECT * FROM faqs WHERE id = ?", (faq_id,)).fetchone()
            return self._row_to_faq(row)

    def delete_faq(self, faq_id: int) -> bool:
        with self.connect() as conn:
            cursor = conn.execute("DELETE FROM faqs WHERE id = ?", (faq_id,))
            return cursor.rowcount > 0

    def get_or_create_session(
        self, session_id: Optional[str] = None, user_id: str = "guest"
    ) -> dict[str, Any]:
        sid = session_id.strip() if session_id and session_id.strip() else str(uuid.uuid4())
        now = _utc_now()
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE session_id = ?", (sid,)
            ).fetchone()
            if row is None:
                conn.execute(
                    """
                    INSERT INTO sessions (session_id, user_id, current_topic, last_intent, entities_json, created_at, updated_at)
                    VALUES (?, ?, '', '', '{}', ?, ?)
                    """,
                    (sid, user_id or "guest", now, now),
                )
                row = conn.execute(
                    "SELECT * FROM sessions WHERE session_id = ?", (sid,)
                ).fetchone()
            return {
                "session_id": row["session_id"],
                "user_id": row["user_id"],
                "current_topic": row["current_topic"],
                "last_intent": row["last_intent"],
                "entities": json.loads(row["entities_json"] or "{}"),
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }

    def update_session_context(
        self,
        session_id: str,
        current_topic: str,
        last_intent: str,
        entities: dict[str, Any],
    ) -> None:
        now = _utc_now()
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE sessions
                SET current_topic = ?, last_intent = ?, entities_json = ?, updated_at = ?
                WHERE session_id = ?
                """,
                (current_topic, last_intent, json.dumps(entities), now, session_id),
            )

    def get_session_history(self, session_id: str, limit: int = 20) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT id, session_id, user_id, user_message, bot_reply, intent, topic,
                       confidence, matched_faq_id, entities_json, sentiment, escalated,
                       ticket_id, engine_used, latency_ms, helpful, feedback_comment, created_at
                FROM interaction_logs
                WHERE session_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
        items = []
        for row in reversed(rows):
            items.append(
                {
                    "id": row["id"],
                    "session_id": row["session_id"],
                    "user_id": row["user_id"],
                    "user_message": row["user_message"],
                    "bot_reply": row["bot_reply"],
                    "intent": row["intent"],
                    "topic": row["topic"],
                    "confidence": row["confidence"],
                    "matched_faq_id": row["matched_faq_id"],
                    "entities": json.loads(row["entities_json"] or "{}"),
                    "sentiment": row["sentiment"],
                    "escalated": bool(row["escalated"]),
                    "ticket_id": row["ticket_id"],
                    "engine_used": row["engine_used"],
                    "latency_ms": row["latency_ms"],
                    "helpful": None if row["helpful"] is None else bool(row["helpful"]),
                    "feedback_comment": row["feedback_comment"],
                    "created_at": row["created_at"],
                }
            )
        return items

    def log_interaction(
        self,
        *,
        session_id: str,
        user_id: str,
        user_message: str,
        bot_reply: str,
        intent: str,
        topic: str,
        confidence: float,
        matched_faq_id: Optional[int],
        entities: dict[str, Any],
        sentiment: str,
        escalated: bool,
        ticket_id: Optional[str],
        engine_used: str,
        latency_ms: float,
    ) -> int:
        now = _utc_now()
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO interaction_logs (
                    session_id, user_id, user_message, bot_reply, intent, topic,
                    confidence, matched_faq_id, entities_json, sentiment, escalated,
                    ticket_id, engine_used, latency_ms, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    user_id,
                    user_message,
                    bot_reply,
                    intent,
                    topic,
                    round(float(confidence), 4),
                    matched_faq_id,
                    json.dumps(entities),
                    sentiment,
                    1 if escalated else 0,
                    ticket_id,
                    engine_used,
                    round(float(latency_ms), 2),
                    now,
                ),
            )
            return int(cursor.lastrowid)

    def create_support_ticket(
        self,
        *,
        session_id: str,
        user_id: str,
        reason: str,
        last_message: str,
        context_topic: str = "",
    ) -> str:
        ticket_id = f"TKT-{uuid.uuid4().hex[:6].upper()}"
        now = _utc_now()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO support_tickets (
                    ticket_id, session_id, user_id, reason, last_message, context_topic, status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, 'open', ?)
                """,
                (ticket_id, session_id, user_id, reason, last_message, context_topic, now),
            )
        return ticket_id

    def save_feedback(
        self, message_id: int, helpful: bool, comment: Optional[str] = None
    ) -> bool:
        with self.connect() as conn:
            cursor = conn.execute(
                """
                UPDATE interaction_logs
                SET helpful = ?, feedback_comment = COALESCE(?, feedback_comment)
                WHERE id = ?
                """,
                (1 if helpful else 0, comment, message_id),
            )
            return cursor.rowcount > 0

    def list_logs(
        self,
        limit: int = 50,
        offset: int = 0,
        intent: Optional[str] = None,
        escalated_only: bool = False,
        search: Optional[str] = None,
    ) -> dict[str, Any]:
        clauses: list[str] = []
        params: list[Any] = []

        if intent:
            clauses.append("intent = ?")
            params.append(intent)
        if escalated_only:
            clauses.append("escalated = 1")
        if search:
            clauses.append("(user_message LIKE ? OR bot_reply LIKE ? OR session_id LIKE ?)")
            like = f"%{search}%"
            params.extend([like, like, like])

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        with self.connect() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) FROM interaction_logs {where}", params
            ).fetchone()[0]
            rows = conn.execute(
                f"""
                SELECT id, session_id, user_id, user_message, bot_reply, intent, topic,
                       confidence, matched_faq_id, entities_json, sentiment, escalated,
                       ticket_id, engine_used, latency_ms, helpful, feedback_comment, created_at
                FROM interaction_logs
                {where}
                ORDER BY id DESC
                LIMIT ? OFFSET ?
                """,
                [*params, limit, offset],
            ).fetchall()

        logs = [
            {
                "id": row["id"],
                "session_id": row["session_id"],
                "user_id": row["user_id"],
                "user_message": row["user_message"],
                "bot_reply": row["bot_reply"],
                "intent": row["intent"],
                "topic": row["topic"],
                "confidence": row["confidence"],
                "matched_faq_id": row["matched_faq_id"],
                "entities": json.loads(row["entities_json"] or "{}"),
                "sentiment": row["sentiment"],
                "escalated": bool(row["escalated"]),
                "ticket_id": row["ticket_id"],
                "engine_used": row["engine_used"],
                "latency_ms": row["latency_ms"],
                "helpful": None if row["helpful"] is None else bool(row["helpful"]),
                "feedback_comment": row["feedback_comment"],
                "created_at": row["created_at"],
            }
            for row in rows
        ]
        return {"total": total, "items": logs}

    def list_tickets(self, limit: int = 50) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM support_tickets ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def get_analytics(self) -> dict[str, Any]:
        with self.connect() as conn:
            summary = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_interactions,
                    COUNT(DISTINCT session_id) AS total_sessions,
                    COALESCE(AVG(confidence), 0) AS avg_confidence,
                    COALESCE(AVG(latency_ms), 0) AS avg_latency_ms,
                    COALESCE(SUM(escalated), 0) AS escalated_count,
                    SUM(CASE WHEN helpful = 1 THEN 1 ELSE 0 END) AS helpful_count,
                    SUM(CASE WHEN helpful = 0 THEN 1 ELSE 0 END) AS unhelpful_count
                FROM interaction_logs
                """
            ).fetchone()

            top_intents = conn.execute(
                """
                SELECT intent, COUNT(*) AS count, ROUND(AVG(confidence), 3) AS avg_confidence
                FROM interaction_logs
                GROUP BY intent
                ORDER BY count DESC
                LIMIT 8
                """
            ).fetchall()

            ticket_count = conn.execute("SELECT COUNT(*) FROM support_tickets").fetchone()[0]
            faq_count = conn.execute("SELECT COUNT(*) FROM faqs").fetchone()[0]

        rated = (summary["helpful_count"] or 0) + (summary["unhelpful_count"] or 0)
        helpful_rate = (
            round((summary["helpful_count"] / rated) * 100, 1) if rated > 0 else None
        )
        total_interactions = summary["total_interactions"] or 0
        escalation_rate = (
            round((summary["escalated_count"] / total_interactions) * 100, 1)
            if total_interactions > 0
            else 0.0
        )

        return {
            "total_interactions": total_interactions,
            "total_sessions": summary["total_sessions"] or 0,
            "avg_confidence": round(float(summary["avg_confidence"] or 0.0), 3),
            "avg_latency_ms": round(float(summary["avg_latency_ms"] or 0.0), 1),
            "escalated_count": summary["escalated_count"] or 0,
            "escalation_rate_pct": escalation_rate,
            "helpful_count": summary["helpful_count"] or 0,
            "unhelpful_count": summary["unhelpful_count"] or 0,
            "helpful_rate_pct": helpful_rate,
            "open_tickets": ticket_count,
            "faq_count": faq_count,
            "top_intents": [dict(r) for r in top_intents],
        }
