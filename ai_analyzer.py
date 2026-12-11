"""Groq AI Integration module using Groq Python SDK and python-dotenv (Task 10)."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from groq import (
    APIConnectionError,
    APIError,
    AuthenticationError,
    Groq,
    RateLimitError,
)

from studio_logger import BASE_DIR

DEFAULT_GROQ_MODELS = [
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
    "qwen/qwen3.8-27b",
    "allam-2-7b",
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
]


class AIAnalyzerError(Exception):
    """Raised when Groq AI analysis fails."""


class AIAnalyzer:
    """Provides AI summarization, topic extraction, categorization, and Q&A via Groq."""

    def __init__(
        self,
        env_path: Path | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self.logger = logger or logging.getLogger("WebScrapingStudio.ai")
        self.env_path = env_path or (BASE_DIR / ".env")
        self._load_env_safely()
        self.model = os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODELS[0]).strip() or DEFAULT_GROQ_MODELS[0]

    def _load_env_safely(self) -> None:
        """Read .env without modifying, deleting, overwriting, or logging secrets."""
        if self.env_path.exists():
            load_dotenv(dotenv_path=self.env_path, override=False)
        else:
            load_dotenv(override=False)

    def has_api_key(self) -> bool:
        """Return whether GROQ_API_KEY is configured without revealing its value."""
        self._load_env_safely()
        key = os.getenv("GROQ_API_KEY", "").strip()
        return bool(key and key != "your_groq_api_key_here")

    def get_key_status_text(self) -> str:
        """Return safe status indicator for UI display (never exposes the secret)."""
        if self.has_api_key():
            return "GROQ_API_KEY loaded securely from environment/.env"
        return "GROQ_API_KEY not found. Place your key in .env (see .env.example)."

    def _get_client(self) -> Groq:
        self._load_env_safely()
        api_key = os.getenv("GROQ_API_KEY", "").strip()
        if not api_key or api_key == "your_groq_api_key_here":
            raise AIAnalyzerError(
                "Missing GROQ_API_KEY. Please add GROQ_API_KEY to your .env file without quotes and try again."
            )
        return Groq(api_key=api_key)

    @staticmethod
    def prepare_records_context(
        records: list[dict], max_records: int = 40, max_chars: int = 8000
    ) -> tuple[str, int, int]:
        """Batch/limit large scraped datasets safely for LLM context limits."""
        if not records:
            raise AIAnalyzerError(
                "No scraped records available. Scrape quotes first before running AI analysis."
            )
        total = len(records)
        limited = records[:max_records]
        serialized = json.dumps(limited, indent=2, ensure_ascii=False)
        if len(serialized) > max_chars:
            trimmed: list[dict] = []
            running = 0
            for rec in limited:
                chunk = json.dumps(rec, ensure_ascii=False)
                if running + len(chunk) > max_chars and trimmed:
                    break
                trimmed.append(rec)
                running += len(chunk)
            limited = trimmed
            serialized = json.dumps(limited, indent=2, ensure_ascii=False)
        return serialized, len(limited), total

    def _chat(self, system_prompt: str, user_prompt: str, model: str | None = None) -> str:
        client = self._get_client()
        chosen_model = (model or self.model or DEFAULT_GROQ_MODELS[0]).strip()
        try:
            completion = client.chat.completions.create(
                model=chosen_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.3,
                max_tokens=1024,
            )
            content = completion.choices[0].message.content or ""
            self.logger.info(
                "Groq AI response received (model=%s, chars=%d)",
                chosen_model,
                len(content),
            )
            return content.strip()
        except AuthenticationError as exc:
            raise AIAnalyzerError(
                "Groq authentication failed. Verify GROQ_API_KEY in your .env file."
            ) from exc
        except RateLimitError as exc:
            raise AIAnalyzerError(
                "Groq API rate limit reached. Please wait a moment and retry."
            ) from exc
        except APIConnectionError as exc:
            raise AIAnalyzerError(
                "Network connection error while contacting Groq API."
            ) from exc
        except APIError as exc:
            raise AIAnalyzerError(f"Groq API error: {exc}") from exc
        except Exception as exc:
            raise AIAnalyzerError(f"Unexpected AI analysis error: {exc}") from exc

    def analyze_scraped_data(
        self, records: list[dict], model: str | None = None
    ) -> str:
        """Generate summary, common topics/keywords, and categories from scraped records."""
        context_json, included_count, total_count = self.prepare_records_context(records)
        system_prompt = (
            "You are a senior data analyst assisting inside Web Scraping & AI Automation Studio. "
            "Be concise, structured, and accurate based strictly on the provided scraped records."
        )
        user_prompt = (
            f"Analyze these {included_count} scraped records (out of {total_count} total collected).\n"
            "Provide clearly formatted sections:\n"
            "1. Executive Summary\n"
            "2. Common Topics & Keywords\n"
            "3. Suggested Categories (group authors/themes)\n"
            "4. Notable Observations\n\n"
            f"Scraped Records:\n{context_json}"
        )
        return self._chat(system_prompt, user_prompt, model=model)

    def ask_ai(
        self, question: str, records: list[dict], model: str | None = None
    ) -> str:
        """Answer a user question grounded in the currently scraped records."""
        q = (question or "").strip()
        if not q:
            raise AIAnalyzerError("Please enter a question in the Ask AI field.")

        if records:
            context_json, included_count, total_count = self.prepare_records_context(
                records
            )
            context_note = (
                f"Context: {included_count} of {total_count} scraped records:\n{context_json}"
            )
        else:
            context_note = "Note: No records have been scraped yet."

        system_prompt = (
            "You are a helpful AI assistant inside Web Scraping & AI Automation Studio. "
            "Answer the user's question clearly using the provided scraped dataset when relevant."
        )
        user_prompt = f"{context_note}\n\nUser Question: {q}"
        return self._chat(system_prompt, user_prompt, model=model)
