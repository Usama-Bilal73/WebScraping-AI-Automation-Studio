"""HTML Element Inspector module using Requests and BeautifulSoup select() (Task 05)."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import requests
from bs4 import BeautifulSoup
from soupsieve import SelectorSyntaxError

from scraper import DEFAULT_HEADERS, validate_http_url

EXAMPLE_SELECTORS = ["h1", ".quote", ".author", "span.text", "div.tags a.tag", "title"]


class InspectorError(Exception):
    """Raised when HTML inspection fails due to network or selector issues."""


@dataclass
class InspectionResult:
    """Results returned from inspecting HTML elements matching a CSS selector."""

    url: str
    selector: str
    total_matches: int
    extracted_text: str
    matching_html: str


class HTMLInspector:
    """Fetches a webpage and inspects elements matching a CSS selector."""

    def __init__(self, logger: logging.Logger | None = None, timeout: int = 15) -> None:
        self.logger = logger or logging.getLogger("WebScrapingStudio.inspector")
        self.timeout = timeout

    def inspect_elements(self, url: str, css_selector: str) -> InspectionResult:
        """Fetch URL, parse HTML with BeautifulSoup, and match elements via select()."""
        target_url = validate_http_url(url)
        selector = (css_selector or "").strip()
        if not selector:
            raise InspectorError("Please enter a CSS selector (e.g., h1, .quote, .author).")

        try:
            response = requests.get(
                target_url, headers=DEFAULT_HEADERS, timeout=self.timeout
            )
            response.raise_for_status()
        except requests.exceptions.Timeout as exc:
            raise InspectorError(f"Request timed out for {target_url}.") from exc
        except requests.exceptions.RequestException as exc:
            raise InspectorError(f"Website request error: {exc}") from exc

        soup = BeautifulSoup(response.text, "html.parser")
        try:
            matches = soup.select(selector)
        except (SelectorSyntaxError, ValueError, NotImplementedError) as exc:
            raise InspectorError(f"Invalid CSS selector '{selector}': {exc}") from exc

        text_parts: list[str] = []
        html_parts: list[str] = []
        for idx, element in enumerate(matches, start=1):
            text_val = element.get_text(" ", strip=True) or "(empty text)"
            text_parts.append(f"[{idx}] {text_val}")
            html_parts.append(f"<!-- Match #{idx} -->\n{element.prettify().strip()}")

        extracted_text = (
            "\n\n".join(text_parts)
            if text_parts
            else f"No elements matched selector '{selector}'."
        )
        matching_html = (
            "\n\n".join(html_parts)
            if html_parts
            else f"<!-- No elements matched selector '{selector}' -->"
        )

        self.logger.info(
            "Inspected %s with selector '%s': %d matches",
            response.url,
            selector,
            len(matches),
        )
        return InspectionResult(
            url=response.url,
            selector=selector,
            total_matches=len(matches),
            extracted_text=extracted_text,
            matching_html=matching_html,
        )
