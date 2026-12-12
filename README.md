# NovaSupport AI — Customer Support & FAQ Chatbot

An intelligent, context-aware Customer Support and FAQ Chatbot built with **Python (NLTK, HuggingFace Transformers, scikit-learn)**, **FastAPI**, and **SQLite**, featuring a modern web chat UI and real-time interaction logs & analytics dashboard.

## Features

- **Hybrid NLP Pipeline (`app/nlp_engine.py`)**:
  - **NLTK** tokenization, stopword filtering, WordNet lemmatization, and VADER sentiment analysis.
  - **HuggingFace Transformers** (`sentence-transformers/all-MiniLM-L6-v2`) dense semantic embeddings combined with **TF-IDF** cosine similarity (automatically falls back to `nltk+tfidf` when offline or uncached).
  - **Contextual Multi-Turn Memory**: Resolves short/anaphoric follow-ups (e.g., *"Where is my order #ORD-4821?"* → *"Can I cancel it?"* or *"How long does shipping take?"* → *"What about international?"*) using session topic/intent state and extracted entities (`order_id`, `email`).
  - **Smart Escalation**: Detects human-handoff requests and low-confidence queries, automatically generating support tickets in SQLite.
- **FastAPI Backend (`app/main.py`)**:
  - `POST /api/chat` — Contextual chat endpoint returning intent, confidence, entities, sentiment, follow-up suggestions, and latency.
  - `GET /api/sessions/{session_id}/history` — Retrieve persisted conversation history.
  - `POST /api/feedback` — Record helpful / not-helpful user ratings.
  - `GET /api/logs`, `GET /api/analytics`, `GET /api/tickets` — Query SQLite interaction logs, metrics, and escalated tickets.
  - `GET /api/faqs`, `POST /api/faqs`, `DELETE /api/faqs/{id}` — Manage FAQs with live NLP re-indexing.
- **SQLite Persistence (`app/database.py`)**:
  - Stores `faqs`, `sessions`, `interaction_logs`, and `support_tickets` in `data/chatbot.db`.
- **Web Interface (`static/`)**:
  - Interactive Chat Assistant, Interaction Logs & Analytics Dashboard, and Knowledge Base Manager.

## Setup & Running

1. **Create virtual environment & install dependencies**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. **Download NLTK corpora (and optionally pre-cache the Transformer model)**:
   ```powershell
   .\.venv\Scripts\python.exe scripts\setup_models.py
   # Optional: also pre-cache HuggingFace Transformer weights (~90 MB):
   .\.venv\Scripts\python.exe scripts\setup_models.py --with-transformer
   ```

3. **Start the FastAPI server**:
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
   Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser (or `/docs` for Swagger API docs).

4. **Run tests**:
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -v
   ```
