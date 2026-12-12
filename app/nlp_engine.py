"""Hybrid NLP engine combining NLTK preprocessing, TF-IDF, Transformers embeddings, and conversation context."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import nltk
import numpy as np
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
from nltk.tokenize import RegexpTokenizer, word_tokenize
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.config import settings

logger = logging.getLogger(__name__)

_FALLBACK_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from",
    "has", "have", "he", "her", "his", "i", "in", "is", "it", "its", "me",
    "my", "of", "on", "or", "our", "she", "so", "that", "the", "their",
    "them", "there", "they", "this", "to", "us", "was", "we", "were",
    "with", "you", "your",
}

_GREETING_PATTERN = re.compile(
    r"^\s*(hi|hello|hey|good\s*(morning|afternoon|evening)|greetings|howdy|yo)[\s!.,?]*$",
    re.IGNORECASE,
)
_THANKS_PATTERN = re.compile(
    r"\b(thank\s*you|thanks|thx|appreciate\s+it|much\s+appreciated|ty)\b",
    re.IGNORECASE,
)
_GOODBYE_PATTERN = re.compile(
    r"^\s*(bye|goodbye|see\s*ya|see\s*you|take\s*care|that'?s\s*all|exit|quit)[\s!.,?]*$",
    re.IGNORECASE,
)
_HANDOFF_PATTERN = re.compile(
    r"\b(human|real\s+person|live\s+agent|support\s+agent|representative|supervisor|manager|talk\s+to\s+someone|speak\s+to\s+agent|escalate)\b",
    re.IGNORECASE,
)
_ORDER_ID_PATTERN = re.compile(
    r"(?:#?\bORD[-_]?\d{3,10}\b|\border\s*(?:#|number|id)?\s*[:#]?\s*([A-Z0-9]{4,12})\b)",
    re.IGNORECASE,
)
_EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_FOLLOWUP_CUES = re.compile(
    r"\b(it|that|this|they|them|those|instead|also|too|international|abroad|longer|cost|price|fee|cancel|refund|how\s+long|what\s+about|and\s+what)\b",
    re.IGNORECASE,
)
_NEGATIVE_WORDS = {
    "angry", "broken", "terrible", "worst", "useless", "frustrated", "furious",
    "missing", "lost", "scam", "horrible", "annoyed", "stuck", "never",
    "disappointed", "unacceptable", "urgent", "asap", "crash", "crashed",
}


@dataclass
class NLPResult:
    reply: str
    intent: str
    topic: str
    confidence: float
    matched_faq_id: Optional[int]
    entities: dict[str, Any]
    sentiment: str
    suggested_followups: list[str]
    escalated: bool
    engine_used: str


class ChatbotNLPEngine:
    """Contextual FAQ & Customer Support NLP pipeline."""

    def __init__(
        self,
        *,
        use_transformers: str = settings.use_transformers,
        transformer_model: str = settings.transformer_model,
        local_files_only: bool = settings.local_files_only,
        confidence_threshold: float = settings.confidence_threshold,
        nltk_data_dir: Path = settings.nltk_data_dir,
    ) -> None:
        self.use_transformers = use_transformers
        self.transformer_model_name = transformer_model
        self.local_files_only = local_files_only
        self.confidence_threshold = confidence_threshold
        self.nltk_data_dir = Path(nltk_data_dir)
        self.nltk_data_dir.mkdir(parents=True, exist_ok=True)

        if str(self.nltk_data_dir) not in nltk.data.path:
            nltk.data.path.insert(0, str(self.nltk_data_dir))

        self._regexp_tokenizer = RegexpTokenizer(r"[A-Za-z0-9']+")
        self._lemmatizer = WordNetLemmatizer()
        self._stopwords = self._load_stopwords()
        self._vader = self._load_vader()

        self._faqs: list[dict[str, Any]] = []
        self._faq_by_id: dict[int, dict[str, Any]] = {}
        self._faq_by_intent: dict[str, dict[str, Any]] = {}
        self._tfidf_vectorizer: Optional[TfidfVectorizer] = None
        self._tfidf_matrix = None

        self._tokenizer = None
        self._transformer_model = None
        self._torch = None
        self._utterance_embeddings: Optional[np.ndarray] = None
        self._utterance_faq_indices: list[int] = []
        self._transformers_ready = False
        self._transformer_status = "disabled"

        self._init_transformers()

    def _load_stopwords(self) -> set[str]:
        try:
            words = set(stopwords.words("english"))
            # Keep interrogative and negation words useful for support intent matching
            words -= {"not", "no", "nor", "how", "what", "when", "where", "why", "can"}
            return words
        except LookupError:
            return set(_FALLBACK_STOPWORDS) - {
                "not", "no", "nor", "how", "what", "when", "where", "why", "can"
            }

    @staticmethod
    def _load_vader():
        try:
            from nltk.sentiment import SentimentIntensityAnalyzer

            return SentimentIntensityAnalyzer()
        except Exception:
            return None

    def _init_transformers(self) -> None:
        if self.use_transformers == "false":
            self._transformer_status = "disabled_by_config"
            return
        try:
            import torch
            from transformers import AutoModel, AutoTokenizer

            self._torch = torch
            self._tokenizer = AutoTokenizer.from_pretrained(
                self.transformer_model_name,
                local_files_only=self.local_files_only,
            )
            self._transformer_model = AutoModel.from_pretrained(
                self.transformer_model_name,
                local_files_only=self.local_files_only,
            )
            self._transformer_model.eval()
            self._transformers_ready = True
            self._transformer_status = f"loaded:{self.transformer_model_name}"
        except Exception as exc:
            self._transformers_ready = False
            self._transformer_status = f"fallback_nltk_tfidf ({type(exc).__name__})"
            if self.use_transformers == "true":
                logger.warning("Transformers requested but unavailable: %s", exc)
            else:
                logger.info("Transformers model not cached/available; using NLTK+TF-IDF: %s", exc)

    @property
    def engine_name(self) -> str:
        return "transformers+nltk" if self._transformers_ready else "nltk+tfidf"

    @property
    def status(self) -> dict[str, Any]:
        return {
            "engine": self.engine_name,
            "transformers_ready": self._transformers_ready,
            "transformer_status": self._transformer_status,
            "indexed_faqs": len(self._faqs),
            "confidence_threshold": self.confidence_threshold,
        }

    def preprocess(self, text: str) -> str:
        """Tokenize, remove stopwords, and lemmatize with NLTK (with safe offline fallbacks)."""
        cleaned = re.sub(r"[^A-Za-z0-9\s]", " ", text.lower()).strip()
        if not cleaned:
            return ""
        try:
            tokens = word_tokenize(cleaned)
        except LookupError:
            tokens = self._regexp_tokenizer.tokenize(cleaned)

        processed: list[str] = []
        for token in tokens:
            if len(token) <= 1 or token in self._stopwords:
                continue
            try:
                lemma = self._lemmatizer.lemmatize(token)
            except LookupError:
                lemma = token
            processed.append(lemma)

        return " ".join(processed) if processed else cleaned

    def extract_entities(self, text: str) -> dict[str, Any]:
        """Extract domain entities such as order IDs and email addresses."""
        entities: dict[str, Any] = {}
        order_match = _ORDER_ID_PATTERN.search(text)
        if order_match:
            raw = order_match.group(1) or order_match.group(0)
            normalized = raw.upper().lstrip("#")
            if not normalized.startswith("ORD"):
                normalized = f"ORD-{normalized}"
            entities["order_id"] = f"#{normalized}"

        email_match = _EMAIL_PATTERN.search(text)
        if email_match:
            entities["email"] = email_match.group(0).lower()

        return entities

    def detect_sentiment(self, text: str) -> str:
        """Detect user sentiment using NLTK VADER when available, with lexical fallback."""
        lowered_tokens = set(re.findall(r"[a-z']+", text.lower()))
        if lowered_tokens & _NEGATIVE_WORDS:
            return "negative"

        if self._vader is not None:
            scores = self._vader.polarity_scores(text)
            if scores["compound"] <= -0.25:
                return "negative"
            if scores["compound"] >= 0.35:
                return "positive"
            return "neutral"

        if any(word in lowered_tokens for word in ("great", "awesome", "love", "thanks", "helpful")):
            return "positive"
        return "neutral"

    def _encode_transformers(self, texts: list[str]) -> np.ndarray:
        """Compute L2-normalized mean-pooled Transformer embeddings."""
        assert self._tokenizer is not None and self._transformer_model is not None and self._torch is not None
        encoded = self._tokenizer(
            texts,
            padding=True,
            truncation=True,
            max_length=192,
            return_tensors="pt",
        )
        with self._torch.no_grad():
            output = self._transformer_model(**encoded)
            mask = encoded["attention_mask"].unsqueeze(-1).expand(output.last_hidden_state.size()).float()
            summed = (output.last_hidden_state * mask).sum(dim=1)
            counts = mask.sum(dim=1).clamp(min=1e-9)
            embeddings = summed / counts
            norms = embeddings.norm(p=2, dim=1, keepdim=True).clamp(min=1e-9)
            normalized = embeddings / norms
        return normalized.cpu().numpy()

    def refresh_index(self, faqs: list[dict[str, Any]]) -> None:
        """Build TF-IDF and (when enabled) Transformer embedding indices over FAQ entries."""
        self._faqs = list(faqs)
        self._faq_by_id = {faq["id"]: faq for faq in self._faqs}
        self._faq_by_intent = {faq["intent"]: faq for faq in self._faqs}

        if not self._faqs:
            self._tfidf_vectorizer = None
            self._tfidf_matrix = None
            self._utterance_embeddings = None
            self._utterance_faq_indices = []
            return

        corpus_docs: list[str] = []
        utterances: list[str] = []
        utterance_faq_indices: list[int] = []
        for idx, faq in enumerate(self._faqs):
            patterns_text = " ".join(faq.get("patterns", []))
            raw_doc = f"{faq['question']} {patterns_text} {faq['category']} {faq['intent'].replace('_', ' ')}"
            corpus_docs.append(self.preprocess(raw_doc))

            # Index question and each pattern individually for crisp semantic matching
            utterances.append(faq["question"])
            utterance_faq_indices.append(idx)
            for pattern in faq.get("patterns", []):
                if pattern.strip():
                    utterances.append(pattern.strip())
                    utterance_faq_indices.append(idx)

        self._tfidf_vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        self._tfidf_matrix = self._tfidf_vectorizer.fit_transform(corpus_docs)

        if self._transformers_ready:
            self._utterance_faq_indices = utterance_faq_indices
            self._utterance_embeddings = self._encode_transformers(utterances)
        else:
            self._utterance_embeddings = None
            self._utterance_faq_indices = []

    def _build_contextual_query(
        self, message: str, session_context: dict[str, Any]
    ) -> tuple[str, bool]:
        """Expand short or anaphoric follow-ups using the active session topic."""
        last_intent = session_context.get("last_intent") or ""
        current_topic = session_context.get("current_topic") or ""
        word_count = len(re.findall(r"[A-Za-z0-9]+", message))
        is_followup = bool(
            last_intent
            and (word_count <= 5 or _FOLLOWUP_CUES.search(message))
        )
        if not is_followup:
            return message, False

        # Use the category/topic (not the previous FAQ's full question) so sibling
        # FAQs in the same topic (e.g. "Can I cancel it?") aren't overpowered by the prior question.
        expanded = f"{message} {current_topic}".strip()
        return expanded, True

    def _score_faqs(
        self, query_text: str, *, active_topic: str = "", is_followup: bool = False
    ) -> list[tuple[int, float]]:
        if not self._faqs or self._tfidf_vectorizer is None or self._tfidf_matrix is None:
            return []

        processed_query = self.preprocess(query_text)
        q_vec = self._tfidf_vectorizer.transform([processed_query])
        tfidf_scores = cosine_similarity(q_vec, self._tfidf_matrix).flatten()

        if self._transformers_ready and self._utterance_embeddings is not None:
            sem_query = _EMAIL_PATTERN.sub("", _ORDER_ID_PATTERN.sub("", query_text)).strip() or query_text
            q_emb = self._encode_transformers([sem_query])
            utt_scores = np.clip((q_emb @ self._utterance_embeddings.T).flatten(), 0.0, 1.0)
            sem_scores = np.zeros(len(self._faqs), dtype=float)
            for utt_idx, faq_idx in enumerate(self._utterance_faq_indices):
                if utt_scores[utt_idx] > sem_scores[faq_idx]:
                    sem_scores[faq_idx] = float(utt_scores[utt_idx])
            combined = 0.70 * sem_scores + 0.30 * np.clip(tfidf_scores, 0.0, 1.0)
        else:
            combined = np.clip(tfidf_scores, 0.0, 1.0)

        scored: list[tuple[int, float]] = []
        for idx, faq in enumerate(self._faqs):
            score = float(combined[idx])
            if is_followup and active_topic and faq["category"] == active_topic:
                score = min(1.0, score + 0.08)
            scored.append((idx, score))

        scored.sort(key=lambda item: item[1], reverse=True)
        return scored

    def generate_response(
        self,
        message: str,
        session_context: Optional[dict[str, Any]] = None,
    ) -> NLPResult:
        """Analyze user query with context and return structured response + metadata."""
        ctx = session_context or {}
        merged_entities = dict(ctx.get("entities") or {})
        new_entities = self.extract_entities(message)
        merged_entities.update(new_entities)

        sentiment = self.detect_sentiment(message)
        active_topic = ctx.get("current_topic") or ""
        last_intent = ctx.get("last_intent") or ""

        # 1. Conversational & escalation fast-paths
        if _HANDOFF_PATTERN.search(message):
            order_note = (
                f" for order {merged_entities['order_id']}"
                if "order_id" in merged_entities
                else ""
            )
            return NLPResult(
                reply=(
                    f"I have created a priority support ticket{order_note} and routed your "
                    "conversation context to a human specialist. An agent will follow up shortly."
                ),
                intent="human_handoff",
                topic=active_topic or "Support Escalation",
                confidence=0.98,
                matched_faq_id=None,
                entities=merged_entities,
                sentiment=sentiment,
                suggested_followups=[
                    "What are your customer support hours?",
                    "How do I track my order status?",
                ],
                escalated=True,
                engine_used=self.engine_name,
            )

        if _GREETING_PATTERN.match(message):
            return NLPResult(
                reply=(
                    "Hello! I'm NovaSupport AI. Ask me anything about orders, shipping, "
                    "returns, billing, subscriptions, or account security."
                ),
                intent="greeting",
                topic=active_topic or "General",
                confidence=0.99,
                matched_faq_id=None,
                entities=merged_entities,
                sentiment=sentiment,
                suggested_followups=[
                    "How do I track my order status?",
                    "What is your return policy?",
                    "How long does shipping take?",
                ],
                escalated=False,
                engine_used=self.engine_name,
            )

        if _GOODBYE_PATTERN.match(message):
            return NLPResult(
                reply="You're all set! Feel free to reach out anytime if you need anything else. Have a great day!",
                intent="goodbye",
                topic=active_topic or "General",
                confidence=0.99,
                matched_faq_id=None,
                entities=merged_entities,
                sentiment=sentiment,
                suggested_followups=[],
                escalated=False,
                engine_used=self.engine_name,
            )

        if _THANKS_PATTERN.search(message) and len(message.split()) <= 8:
            return NLPResult(
                reply="Happy to help! Let me know if you have any other questions about your order or account.",
                intent="thanks",
                topic=active_topic or "General",
                confidence=0.97,
                matched_faq_id=None,
                entities=merged_entities,
                sentiment="positive",
                suggested_followups=[
                    "How do I track my order status?",
                    "What is your return policy?",
                ],
                escalated=False,
                engine_used=self.engine_name,
            )

        # 2. Pure entity follow-up (e.g. user only replies with "#ORD-4821" after a prompt)
        stripped_without_entities = _EMAIL_PATTERN.sub("", _ORDER_ID_PATTERN.sub("", message)).strip()
        if new_entities and len(stripped_without_entities) <= 4 and last_intent in self._faq_by_intent:
            prev_faq = self._faq_by_intent[last_intent]
            entity_summary = ", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in new_entities.items())
            return NLPResult(
                reply=(
                    f"Got it — I've noted {entity_summary} under your {prev_faq['category']} request. "
                    f"{prev_faq['answer']}"
                ),
                intent=prev_faq["intent"],
                topic=prev_faq["category"],
                confidence=0.92,
                matched_faq_id=prev_faq["id"],
                entities=merged_entities,
                sentiment=sentiment,
                suggested_followups=prev_faq.get("followups", [])[:3],
                escalated=False,
                engine_used=self.engine_name,
            )

        # 3. Context-aware FAQ matching
        contextual_query, is_followup = self._build_contextual_query(message, ctx)
        scored_raw = self._score_faqs(message, active_topic=active_topic, is_followup=False)
        scored_ctx = (
            self._score_faqs(contextual_query, active_topic=active_topic, is_followup=True)
            if is_followup
            else scored_raw
        )

        best_raw_idx, best_raw_score = scored_raw[0] if scored_raw else (-1, 0.0)
        best_ctx_idx, best_ctx_score = scored_ctx[0] if scored_ctx else (-1, 0.0)

        # Prefer raw query match when it's clearly strong; otherwise use contextual resolution
        if best_raw_score >= 0.45 or best_raw_score >= best_ctx_score:
            chosen_idx, chosen_score = best_raw_idx, best_raw_score
            used_context = False
        else:
            chosen_idx, chosen_score = best_ctx_idx, best_ctx_score
            used_context = is_followup

        if chosen_idx >= 0 and chosen_score >= self.confidence_threshold:
            faq = self._faqs[chosen_idx]
            prefix_parts: list[str] = []
            if sentiment == "negative":
                prefix_parts.append(
                    "I understand how frustrating that is, and I'm here to help get this resolved."
                )
            if used_context and active_topic and faq["category"] == active_topic:
                prefix_parts.append(f"Continuing with {active_topic}:")
            if "order_id" in new_entities:
                prefix_parts.append(f"Regarding order {new_entities['order_id']}:")

            reply = (
                f"{' '.join(prefix_parts)} {faq['answer']}".strip()
                if prefix_parts
                else faq["answer"]
            )
            return NLPResult(
                reply=reply,
                intent=faq["intent"],
                topic=faq["category"],
                confidence=round(chosen_score, 4),
                matched_faq_id=faq["id"],
                entities=merged_entities,
                sentiment=sentiment,
                suggested_followups=faq.get("followups", [])[:3],
                escalated=False,
                engine_used=self.engine_name,
            )

        # 4. Low-confidence fallback with escalation ticket & suggested topics
        top_suggestions = [
            self._faqs[idx]["question"] for idx, _ in scored_ctx[:3] if idx >= 0
        ]
        return NLPResult(
            reply=(
                "I'm not 100% certain I matched your exact question, so I've logged a support "
                "ticket for a specialist to review. Meanwhile, one of the related topics below might help:"
            ),
            intent="fallback_escalation",
            topic=active_topic or "General Support",
            confidence=round(max(best_raw_score, best_ctx_score), 4),
            matched_faq_id=None,
            entities=merged_entities,
            sentiment=sentiment,
            suggested_followups=top_suggestions,
            escalated=True,
            engine_used=self.engine_name,
        )
