"""Download and cache NLTK corpora and optionally pre-cache the HuggingFace Transformer model."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import nltk

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.config import settings


NLTK_CORPORA = [
    "punkt",
    "punkt_tab",
    "stopwords",
    "wordnet",
    "omw-1.4",
    "vader_lexicon",
]


def download_nltk() -> None:
    settings.nltk_data_dir.mkdir(parents=True, exist_ok=True)
    for corpus in NLTK_CORPORA:
        print(f"[NLTK] Downloading {corpus} -> {settings.nltk_data_dir}")
        nltk.download(corpus, download_dir=str(settings.nltk_data_dir), quiet=True)
    print("[NLTK] Done.")


def download_transformer(model_name: str) -> None:
    from transformers import AutoModel, AutoTokenizer

    print(f"[Transformers] Caching model '{model_name}'...")
    AutoTokenizer.from_pretrained(model_name)
    AutoModel.from_pretrained(model_name)
    print("[Transformers] Done.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pre-download NLP assets for NovaSupport AI.")
    parser.add_argument(
        "--with-transformer",
        action="store_true",
        help="Also pre-cache the HuggingFace Transformer embedding model.",
    )
    parser.add_argument(
        "--model",
        default=settings.transformer_model,
        help="HuggingFace model name to pre-cache.",
    )
    args = parser.parse_args()

    download_nltk()
    if args.with_transformer:
        download_transformer(args.model)
