"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("CHATBOT_APP_NAME", "NovaSupport AI Chatbot")
    db_path: Path = Path(os.getenv("CHATBOT_DB_PATH", str(DATA_DIR / "chatbot.db")))
    # "auto" tries Transformers when available/cached and falls back to NLTK+TF-IDF;
    # "true" forces attempting Transformers load; "false" uses lightweight NLTK+TF-IDF only.
    use_transformers: str = os.getenv("CHATBOT_USE_TRANSFORMERS", "auto").lower()
    transformer_model: str = os.getenv(
        "CHATBOT_TRANSFORMER_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
    )
    local_files_only: bool = os.getenv("CHATBOT_LOCAL_FILES_ONLY", "false").lower() == "true"
    confidence_threshold: float = float(os.getenv("CHATBOT_CONFIDENCE_THRESHOLD", "0.34"))
    nltk_data_dir: Path = Path(
        os.getenv("NLTK_DATA", str(DATA_DIR / "nltk_data"))
    )


settings = Settings()
