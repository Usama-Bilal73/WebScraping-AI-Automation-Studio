"""Website Change Monitoring module (Task 08)."""

from __future__ import annotations

import hashlib
import json
import logging
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable
from urllib.parse import unquote, urlparse

import requests
from bs4 import BeautifulSoup
from soupsieve import SelectorSyntaxError

from scraper import DEFAULT_HEADERS, validate_http_url
from studio_logger import ASSETS_DIR, OUTPUT_DIR, ensure_directories

MONITOR_HISTORY_FILE = OUTPUT_DIR / "monitor_history.json"
SAMPLE_MONITOR_HTML = ASSETS_DIR / "sample_monitor.html"
MIN_REMOTE_INTERVAL_SECONDS = 10


class MonitorError(Exception):
    """Raised when website change monitoring encounters an error."""


@dataclass
class MonitorCheckResult:
    """Outcome of a single website change monitoring check."""

    timestamp: str
    url: str
    selector: str
    status: str  # "NEW CHANGE DETECTED", "NO CHANGES", or "BASELINE RECORDED"
    content_hash: str
    extracted_preview: str


class WebsiteMonitor:
    """Monitors a target URL + CSS selector and tracks changes in monitor_history.json."""

    def __init__(
        self,
        history_file: Path = MONITOR_HISTORY_FILE,
        logger: logging.Logger | None = None,
        timeout: int = 15,
    ) -> None:
        self.history_file = history_file
        self.logger = logger or logging.getLogger("WebScrapingStudio.monitor")
        self.timeout = timeout
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _load_history(self) -> list[dict]:
        ensure_directories()
        if not self.history_file.exists():
            return []
        try:
            data = json.loads(self.history_file.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception as exc:
            self.logger.warning("Could not parse monitor history: %s", exc)
            return []

    def _save_history(self, entries: list[dict]) -> None:
        ensure_directories()
        self.history_file.write_text(
            json.dumps(entries, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    def get_history(self) -> list[dict]:
        """Return saved monitoring history entries."""
        with self._lock:
            return self._load_history()

    def _fetch_html(self, url_or_path: str) -> tuple[str, str]:
        raw = (url_or_path or "").strip()
        if not raw:
            raise MonitorError("Please enter a URL or local HTML file path to monitor.")

        parsed = urlparse(raw)
        if parsed.scheme == "file":
            local_path = Path(unquote(parsed.path.lstrip("/") if parsed.path.startswith("/") and len(parsed.path) > 2 and parsed.path[2] == ":" else parsed.path))
            if not local_path.exists():
                raise MonitorError(f"Local HTML file not found: {local_path}")
            return local_path.read_text(encoding="utf-8"), raw

        potential_path = Path(raw)
        if potential_path.exists() and potential_path.is_file():
            return potential_path.read_text(encoding="utf-8"), str(potential_path)

        target_url = validate_http_url(raw)
        try:
            response = requests.get(
                target_url, headers=DEFAULT_HEADERS, timeout=self.timeout
            )
            response.raise_for_status()
            return response.text, response.url
        except requests.exceptions.Timeout as exc:
            raise MonitorError(f"Request timed out while checking {target_url}.") from exc
        except requests.exceptions.RequestException as exc:
            raise MonitorError(f"Failed to fetch {target_url}: {exc}") from exc

    def check_once(self, url_or_path: str, css_selector: str) -> MonitorCheckResult:
        """Fetch target content, extract selector text, compare with history, and save."""
        selector = (css_selector or "").strip()
        if not selector:
            raise MonitorError("Please provide a CSS selector (e.g., #monitored-content or h1).")

        html, resolved_url = self._fetch_html(url_or_path)
        soup = BeautifulSoup(html, "html.parser")
        try:
            matches = soup.select(selector)
        except (SelectorSyntaxError, ValueError, NotImplementedError) as exc:
            raise MonitorError(f"Invalid CSS selector '{selector}': {exc}") from exc

        extracted = "\n".join(el.get_text(" ", strip=True) for el in matches).strip()
        if not extracted:
            extracted = "(No matching content found)"

        content_hash = hashlib.sha256(extracted.encode("utf-8")).hexdigest()
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        preview = extracted[:500]

        with self._lock:
            history = self._load_history()
            previous_for_target = [
                item
                for item in history
                if item.get("url") == resolved_url and item.get("selector") == selector
            ]
            if not previous_for_target:
                status = "BASELINE RECORDED"
            else:
                last_hash = previous_for_target[-1].get("content_hash")
                status = (
                    "NEW CHANGE DETECTED"
                    if last_hash != content_hash
                    else "NO CHANGES"
                )

            entry = {
                "timestamp": timestamp,
                "url": resolved_url,
                "selector": selector,
                "status": status,
                "content_hash": content_hash,
                "content_preview": preview,
            }
            history.append(entry)
            self._save_history(history[-200:])

        self.logger.info(
            "Monitor check [%s] url=%s selector='%s' hash=%s",
            status,
            resolved_url,
            selector,
            content_hash[:10],
        )
        return MonitorCheckResult(
            timestamp=timestamp,
            url=resolved_url,
            selector=selector,
            status=status,
            content_hash=content_hash,
            extracted_preview=preview,
        )

    def start_monitoring(
        self,
        url_or_path: str,
        css_selector: str,
        interval_seconds: int,
        on_result: Callable[[MonitorCheckResult], None],
        on_error: Callable[[Exception], None],
    ) -> int:
        """Start periodic background monitoring and return the effective interval."""
        if self.is_running:
            raise MonitorError("Monitoring is already running.")

        is_local = Path(url_or_path.strip()).exists() or url_or_path.strip().startswith("file:")
        min_interval = 2 if is_local else MIN_REMOTE_INTERVAL_SECONDS
        effective_interval = max(int(interval_seconds), min_interval)

        self._stop_event.clear()

        def _loop() -> None:
            while not self._stop_event.is_set():
                try:
                    result = self.check_once(url_or_path, css_selector)
                    on_result(result)
                except Exception as exc:
                    self.logger.error("Monitor check error: %s", exc)
                    on_error(exc)
                if self._stop_event.wait(effective_interval):
                    break

        self._thread = threading.Thread(
            target=_loop, name="WebsiteMonitorThread", daemon=True
        )
        self._thread.start()
        return effective_interval

    def stop_monitoring(self) -> None:
        """Signal the background monitoring thread to stop safely."""
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._thread = None
        self.logger.info("Website monitoring stopped.")
