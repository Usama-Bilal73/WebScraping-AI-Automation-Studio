"""Web scraping, pagination, and data export module (Tasks 01-04)."""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable
from urllib.parse import urljoin, urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup
from openpyxl.utils import get_column_letter

from studio_logger import OUTPUT_DIR, ensure_directories

DEFAULT_SCRAPE_URL = "https://quotes.toscrape.com/"
DEFAULT_HEADERS = {
    "User-Agent": (
        "WebScrapingStudio/1.0 (+Educational Desktop Scraper; "
        "respectful rate-limited requests)"
    )
}


@dataclass
class FetchResult:
    """Result from fetching a webpage via Requests (Task 01)."""

    url: str
    status_code: int
    title: str
    html_preview: str
    raw_html: str


class ScraperError(Exception):
    """Raised when a scraping or export operation fails."""


def validate_http_url(url: str) -> str:
    """Validate and normalize an HTTP/HTTPS URL."""
    cleaned = (url or "").strip()
    if not cleaned:
        raise ScraperError("Please enter a website URL.")
    parsed = urlparse(cleaned)
    if not parsed.scheme:
        cleaned = f"https://{cleaned}"
        parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ScraperError(
            f"Invalid URL '{url}'. Use a valid http:// or https:// address."
        )
    return cleaned


class WebScraper:
    """Handles website fetching, BeautifulSoup quote scraping, pagination, and export."""

    def __init__(self, logger: logging.Logger | None = None, timeout: int = 15) -> None:
        self.logger = logger or logging.getLogger("WebScrapingStudio.scraper")
        self.timeout = timeout

    def fetch_website(self, url: str) -> FetchResult:
        """Fetch website HTML, HTTP status code, title, and first 1000 chars (Task 01)."""
        target_url = validate_http_url(url)
        try:
            response = requests.get(
                target_url, headers=DEFAULT_HEADERS, timeout=self.timeout
            )
            response.raise_for_status()
        except requests.exceptions.Timeout as exc:
            raise ScraperError(f"Request timed out while fetching {target_url}.") from exc
        except requests.exceptions.ConnectionError as exc:
            raise ScraperError(
                f"Network connection error while reaching {target_url}."
            ) from exc
        except requests.exceptions.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else "Unknown"
            raise ScraperError(f"HTTP error {status} for {target_url}.") from exc
        except requests.exceptions.RequestException as exc:
            raise ScraperError(f"Request failed: {exc}") from exc

        soup = BeautifulSoup(response.text, "html.parser")
        title_tag = soup.find("title")
        title = title_tag.get_text(strip=True) if title_tag else "(No <title> found)"
        preview = response.text[:1000]

        self.logger.info(
            "Fetched %s (status=%s, title='%s')",
            response.url,
            response.status_code,
            title,
        )
        return FetchResult(
            url=response.url,
            status_code=response.status_code,
            title=title,
            html_preview=preview,
            raw_html=response.text,
        )

    def parse_quotes_from_html(self, html: str, page_url: str = "") -> tuple[list[dict], str | None]:
        """Extract quote records and optional next-page URL from HTML (Tasks 02 & 03)."""
        soup = BeautifulSoup(html, "html.parser")
        quote_blocks = soup.select("div.quote")
        records: list[dict] = []

        for block in quote_blocks:
            text_el = block.select_one("span.text")
            author_el = block.select_one("small.author")
            tag_els = block.select("div.tags a.tag")

            quote_text = text_el.get_text(strip=True) if text_el else ""
            author_text = author_el.get_text(strip=True) if author_el else "Unknown"
            tags_list = [t.get_text(strip=True) for t in tag_els if t.get_text(strip=True)]

            if not quote_text:
                continue

            records.append(
                {
                    "quote": quote_text,
                    "author": author_text,
                    "tags": ", ".join(tags_list),
                }
            )

        next_link = soup.select_one("li.next a[href]")
        next_url = urljoin(page_url, next_link["href"]) if next_link and page_url else None
        return records, next_url

    def scrape_single_page(self, url: str = DEFAULT_SCRAPE_URL) -> list[dict]:
        """Scrape quotes from a single webpage using Requests and BeautifulSoup (Task 02)."""
        fetch_result = self.fetch_website(url)
        records, _ = self.parse_quotes_from_html(fetch_result.raw_html, fetch_result.url)
        if not records:
            raise ScraperError(
                "No quote elements (div.quote) were found on the target page."
            )
        self.logger.info("Scraped %d quotes from %s", len(records), fetch_result.url)
        return records

    def scrape_all_pages(
        self,
        start_url: str = DEFAULT_SCRAPE_URL,
        delay_seconds: float = 0.35,
        max_pages: int = 100,
        stop_event: threading.Event | None = None,
        progress_callback: Callable[[int, int, list[dict]], None] | None = None,
    ) -> tuple[list[dict], int, bool]:
        """Scrape all paginated pages using requests.Session() with cancellation (Task 03)."""
        current_url: str | None = validate_http_url(start_url)
        all_records: list[dict] = []
        pages_scraped = 0
        cancelled = False
        visited_urls: set[str] = set()

        with requests.Session() as session:
            session.headers.update(DEFAULT_HEADERS)
            while current_url and pages_scraped < max_pages:
                if stop_event and stop_event.is_set():
                    cancelled = True
                    break
                if current_url in visited_urls:
                    break
                visited_urls.add(current_url)

                try:
                    response = session.get(current_url, timeout=self.timeout)
                    response.raise_for_status()
                except requests.exceptions.RequestException as exc:
                    raise ScraperError(
                        f"Failed on page {pages_scraped + 1} ({current_url}): {exc}"
                    ) from exc

                page_records, next_url = self.parse_quotes_from_html(
                    response.text, response.url
                )
                pages_scraped += 1
                all_records.extend(page_records)

                if progress_callback:
                    progress_callback(pages_scraped, len(all_records), page_records)

                if not next_url:
                    break

                current_url = next_url
                if delay_seconds > 0:
                    if stop_event:
                        if stop_event.wait(delay_seconds):
                            cancelled = True
                            break
                    else:
                        threading.Event().wait(delay_seconds)

        if not all_records and not cancelled:
            raise ScraperError("No quote records were found across the scraped pages.")

        self.logger.info(
            "Pagination scrape finished: pages=%d, records=%d, cancelled=%s",
            pages_scraped,
            len(all_records),
            cancelled,
        )
        return all_records, pages_scraped, cancelled


def build_timestamped_filename(prefix: str, extension: str) -> str:
    """Create a timestamped filename such as quotes_20261211_171500.csv."""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    ext = extension.lstrip(".")
    return f"{prefix}_{stamp}.{ext}"


def _records_to_dataframe(records: list[dict]) -> pd.DataFrame:
    """Validate non-empty records and normalize into a clean Pandas DataFrame."""
    if not records:
        raise ScraperError("Cannot export empty dataset. Scrape some records first.")
    df = pd.DataFrame(records)
    expected_cols = [col for col in ("quote", "author", "tags") if col in df.columns]
    other_cols = [col for col in df.columns if col not in expected_cols]
    df = df[expected_cols + other_cols]
    df.columns = [str(col).title() for col in df.columns]
    return df


def export_records(
    records: list[dict],
    export_format: str,
    file_path: str | Path | None = None,
) -> Path:
    """Export scraped records to CSV, Excel XLSX, or JSON using Pandas/openpyxl (Task 04)."""
    ensure_directories()
    df = _records_to_dataframe(records)
    fmt = export_format.lower().strip()
    if fmt not in ("csv", "xlsx", "json"):
        raise ScraperError(f"Unsupported export format: {export_format}")

    if file_path is None:
        target = OUTPUT_DIR / build_timestamped_filename("scraped_quotes", fmt)
    else:
        target = Path(file_path)
        target.parent.mkdir(parents=True, exist_ok=True)

    try:
        if fmt == "csv":
            df.to_csv(target, index=False, encoding="utf-8-sig")
        elif fmt == "xlsx":
            with pd.ExcelWriter(target, engine="openpyxl") as writer:
                df.to_excel(writer, index=False, sheet_name="ScrapedData")
                worksheet = writer.sheets["ScrapedData"]
                for idx, col in enumerate(df.columns, start=1):
                    max_len = max(
                        [len(str(col))] + [len(str(val)) for val in df[col].tolist()],
                        default=12,
                    )
                    worksheet.column_dimensions[get_column_letter(idx)].width = min(
                        max_len + 4, 65
                    )
        elif fmt == "json":
            df.to_json(target, orient="records", indent=2, force_ascii=False)
    except Exception as exc:
        raise ScraperError(f"Failed to export {fmt.upper()} file: {exc}") from exc

    return target
