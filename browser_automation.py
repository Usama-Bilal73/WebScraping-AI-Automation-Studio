"""Playwright Chromium browser & automated form interaction module (Tasks 06-07)."""

from __future__ import annotations

import logging
import queue
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from scraper import validate_http_url
from studio_logger import SCREENSHOTS_DIR, ensure_directories

DEFAULT_FORM_URL = "https://www.selenium.dev/selenium/web/web-form.html"
FORM_DROPDOWN_OPTIONS = [
    ("One", "1"),
    ("Two", "2"),
    ("Three", "3"),
]

CHROMIUM_INSTALL_INSTRUCTIONS = (
    "Chromium Setup Instructions:\n"
    "1. Install Playwright: pip install playwright\n"
    "2. Install Chromium engine: python -m playwright install chromium\n"
    "3. Restart the action once installation completes."
)


class BrowserAutomationError(Exception):
    """Raised when Playwright or Chromium automation encounters an error."""


@dataclass
class FormAutomationResult:
    """Result from automated form submission on Selenium Web Form (Task 07)."""

    url: str
    submitted_text: str
    selected_option: str
    confirmation_heading: str
    confirmation_message: str
    screenshot_path: Path


class PlaywrightController:
    """Runs Playwright Chromium safely on one dedicated background thread."""

    def __init__(self, logger: logging.Logger | None = None) -> None:
        self.logger = logger or logging.getLogger("WebScrapingStudio.browser")
        self._cmd_queue: queue.Queue[
            tuple[str, dict[str, Any], Callable[[bool, Any], None] | None]
        ] = queue.Queue()
        self._worker_thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._is_running = False

    @property
    def is_browser_open(self) -> bool:
        return self._is_running

    def _ensure_worker(self) -> None:
        with self._lock:
            if self._worker_thread is None or not self._worker_thread.is_alive():
                self._worker_thread = threading.Thread(
                    target=self._worker_loop,
                    name="PlaywrightWorkerThread",
                    daemon=True,
                )
                self._worker_thread.start()

    def _worker_loop(self) -> None:
        playwright_cm = None
        playwright = None
        browser = None
        context = None
        page = None

        def ensure_playwright() -> Any:
            nonlocal playwright_cm, playwright
            if playwright is None:
                from playwright.sync_api import sync_playwright

                playwright_cm = sync_playwright()
                playwright = playwright_cm.start()
            return playwright

        def close_resources(stop_pw: bool = False) -> None:
            nonlocal browser, context, page, playwright, playwright_cm
            for obj_name, obj in (("page", page), ("context", context), ("browser", browser)):
                if obj is not None:
                    try:
                        obj.close()
                    except Exception as exc:
                        self.logger.debug("Ignoring close error on %s: %s", obj_name, exc)
            page = None
            context = None
            browser = None
            self._is_running = False
            if stop_pw and playwright_cm is not None:
                try:
                    playwright_cm.stop()
                except Exception:
                    pass
                playwright = None
                playwright_cm = None

        while True:
            cmd, payload, callback = self._cmd_queue.get()
            if cmd == "__shutdown__":
                close_resources(stop_pw=True)
                if callback:
                    callback(True, "Playwright worker shut down.")
                break

            try:
                if cmd == "launch":
                    headless = bool(payload.get("headless", True))
                    if browser is not None and browser.is_connected():
                        result = "Browser is already running."
                    else:
                        pw = ensure_playwright()
                        try:
                            browser = pw.chromium.launch(headless=headless)
                        except Exception as exc:
                            raise BrowserAutomationError(
                                f"Failed to launch Chromium: {exc}\n\n{CHROMIUM_INSTALL_INSTRUCTIONS}"
                            ) from exc
                        context = browser.new_context(viewport={"width": 1280, "height": 800})
                        page = context.new_page()
                        self._is_running = True
                        mode_label = "headless" if headless else "headed"
                        self.logger.info("Launched Chromium browser (%s)", mode_label)
                        result = f"Chromium launched ({mode_label})."
                    if callback:
                        callback(True, result)

                elif cmd == "close":
                    close_resources(stop_pw=False)
                    self.logger.info("Closed Chromium browser")
                    if callback:
                        callback(True, "Browser closed.")

                elif cmd == "open":
                    url = validate_http_url(payload["url"])
                    headless = bool(payload.get("headless", True))
                    if page is None or browser is None or not browser.is_connected():
                        pw = ensure_playwright()
                        browser = pw.chromium.launch(headless=headless)
                        context = browser.new_context(viewport={"width": 1280, "height": 800})
                        page = context.new_page()
                        self._is_running = True
                    page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    title = page.title()
                    self.logger.info("Browser opened %s (title='%s')", page.url, title)
                    if callback:
                        callback(True, {"url": page.url, "title": title})

                elif cmd == "title":
                    if page is None or not self._is_running:
                        raise BrowserAutomationError(
                            "Browser is not open. Launch Browser or Open Website first."
                        )
                    title = page.title()
                    current_url = page.url
                    self.logger.info("Extracted page title '%s' from %s", title, current_url)
                    if callback:
                        callback(True, {"url": current_url, "title": title})

                elif cmd == "screenshot":
                    if page is None or not self._is_running:
                        raise BrowserAutomationError(
                            "Browser is not open. Open a website before taking a screenshot."
                        )
                    ensure_directories()
                    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    prefix = payload.get("prefix", "browser_capture")
                    shot_path = SCREENSHOTS_DIR / f"{prefix}_{stamp}.png"
                    page.screenshot(path=str(shot_path), full_page=True)
                    self.logger.info("Saved screenshot to %s", shot_path)
                    if callback:
                        callback(True, shot_path)

                elif cmd == "run_form":
                    target_url = validate_http_url(payload.get("url", DEFAULT_FORM_URL))
                    test_text = (payload.get("text") or "WebScrapingStudio Test Input").strip()
                    dummy_password = payload.get("dummy_password") or "DummyPass!2026"
                    option_value = payload.get("option_value", "2")
                    option_label = payload.get("option_label", "Two")
                    headless = bool(payload.get("headless", True))
                    progress_cb = payload.get("progress_cb")

                    if page is None or browser is None or not browser.is_connected():
                        if progress_cb:
                            progress_cb("Launching Chromium browser...")
                        pw = ensure_playwright()
                        try:
                            browser = pw.chromium.launch(headless=headless)
                        except Exception as exc:
                            raise BrowserAutomationError(
                                f"Failed to launch Chromium: {exc}\n\n{CHROMIUM_INSTALL_INSTRUCTIONS}"
                            ) from exc
                        context = browser.new_context(viewport={"width": 1280, "height": 800})
                        page = context.new_page()
                        self._is_running = True

                    if progress_cb:
                        progress_cb(f"Navigating to {target_url}...")
                    page.goto(target_url, wait_until="domcontentloaded", timeout=30000)

                    if progress_cb:
                        progress_cb("Filling text field, dummy password, and dropdown...")
                    page.locator('input[name="my-text"]').fill(test_text)
                    page.locator('input[name="my-password"]').fill(dummy_password)
                    page.locator('select[name="my-select"]').select_option(option_value)

                    if progress_cb:
                        progress_cb("Submitting form and waiting for confirmation page...")
                    with page.expect_navigation(wait_until="domcontentloaded", timeout=30000):
                        page.locator('button[type="submit"]').click()

                    heading = page.locator("h1").first.inner_text(timeout=10000).strip()
                    message = page.locator("#message").first.inner_text(timeout=10000).strip()

                    ensure_directories()
                    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    shot_path = SCREENSHOTS_DIR / f"form_submission_{stamp}.png"
                    page.screenshot(path=str(shot_path), full_page=True)

                    res = FormAutomationResult(
                        url=page.url,
                        submitted_text=test_text,
                        selected_option=f"{option_label} (value={option_value})",
                        confirmation_heading=heading,
                        confirmation_message=message,
                        screenshot_path=shot_path,
                    )
                    self.logger.info(
                        "Form automation submitted on %s -> '%s: %s'",
                        res.url,
                        res.confirmation_heading,
                        res.confirmation_message,
                    )
                    if callback:
                        callback(True, res)

                else:
                    raise BrowserAutomationError(f"Unknown browser command: {cmd}")
            except Exception as exc:
                self.logger.error("Playwright action '%s' failed: %s", cmd, exc)
                if callback:
                    callback(False, exc)

    def submit_async(
        self,
        cmd: str,
        payload: dict[str, Any] | None = None,
        callback: Callable[[bool, Any], None] | None = None,
    ) -> None:
        """Queue a browser command asynchronously."""
        self._ensure_worker()
        self._cmd_queue.put((cmd, payload or {}, callback))

    def execute_sync(
        self, cmd: str, payload: dict[str, Any] | None = None, timeout: float = 60.0
    ) -> Any:
        """Execute a browser command synchronously (for CLI testing or non-GUI callers)."""
        done = threading.Event()
        holder: dict[str, Any] = {}

        def _on_done(ok: bool, data: Any) -> None:
            holder["ok"] = ok
            holder["data"] = data
            done.set()

        self.submit_async(cmd, payload, _on_done)
        if not done.wait(timeout):
            raise BrowserAutomationError(f"Playwright command '{cmd}' timed out.")
        if not holder.get("ok"):
            err = holder.get("data")
            if isinstance(err, Exception):
                raise err
            raise BrowserAutomationError(str(err))
        return holder.get("data")

    def shutdown(self) -> None:
        """Stop the background Playwright worker cleanly."""
        if self._worker_thread and self._worker_thread.is_alive():
            try:
                self.execute_sync("__shutdown__", timeout=10.0)
            except Exception:
                pass
