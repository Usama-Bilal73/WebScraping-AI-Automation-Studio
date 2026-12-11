"""Data Analytics calculations and Matplotlib charts (Task 11)."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

import pandas as pd
from matplotlib.figure import Figure


@dataclass
class AnalyticsSummary:
    """Computed metrics and series for the Data Analytics Dashboard."""

    total_records: int
    unique_authors: int
    unique_tags: int
    most_common_tag: str
    top_tags: list[tuple[str, int]]
    top_authors: list[tuple[str, int]]


def compute_analytics(records: list[dict]) -> AnalyticsSummary:
    """Compute Pandas and tag/author frequency metrics from scraped records."""
    if not records:
        return AnalyticsSummary(
            total_records=0,
            unique_authors=0,
            unique_tags=0,
            most_common_tag="N/A",
            top_tags=[],
            top_authors=[],
        )

    df = pd.DataFrame(records)
    total_records = int(len(df))

    if "author" in df.columns:
        author_series = df["author"].fillna("Unknown").astype(str).str.strip()
        author_counts = author_series.value_counts()
        unique_authors = int(author_series.nunique())
        top_authors = list(zip(author_counts.index[:10].tolist(), author_counts.values[:10].tolist()))
    else:
        unique_authors = 0
        top_authors = []

    tag_counter: Counter[str] = Counter()
    if "tags" in df.columns:
        for raw_tags in df["tags"].dropna():
            if isinstance(raw_tags, list):
                parts = [str(t).strip() for t in raw_tags if str(t).strip()]
            else:
                parts = [t.strip() for t in str(raw_tags).split(",") if t.strip()]
            tag_counter.update(parts)

    top_tags = tag_counter.most_common(10)
    unique_tags = len(tag_counter)
    most_common_tag = f"{top_tags[0][0]} ({top_tags[0][1]})" if top_tags else "N/A"

    return AnalyticsSummary(
        total_records=total_records,
        unique_authors=unique_authors,
        unique_tags=unique_tags,
        most_common_tag=most_common_tag,
        top_tags=top_tags,
        top_authors=top_authors,
    )


def build_analytics_figure(summary: AnalyticsSummary) -> Figure:
    """Build a Matplotlib Figure with Top 10 Tags and Records by Author charts."""
    fig = Figure(figsize=(10.5, 4.4), dpi=100, facecolor="#ffffff")
    ax_tags = fig.add_subplot(1, 2, 1)
    ax_authors = fig.add_subplot(1, 2, 2)

    for ax in (ax_tags, ax_authors):
        ax.set_facecolor("#f8fafc")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#cbd5e1")
        ax.spines["bottom"].set_color("#cbd5e1")
        ax.tick_params(colors="#334155", labelsize=9)

    if summary.total_records == 0:
        for ax, title in (
            (ax_tags, "Top 10 Tags"),
            (ax_authors, "Records by Author"),
        ):
            ax.set_title(title, fontsize=11, fontweight="bold", color="#0f172a", pad=10)
            ax.text(
                0.5,
                0.5,
                "No scraped data yet.\nRun Website Scraper to populate charts.",
                ha="center",
                va="center",
                fontsize=10,
                color="#64748b",
                transform=ax.transAxes,
            )
            ax.set_xticks([])
            ax.set_yticks([])
        fig.tight_layout(pad=2.0)
        return fig

    if summary.top_tags:
        tags, counts = zip(*reversed(summary.top_tags))
        ax_tags.barh(tags, counts, color="#2563eb", height=0.65)
        ax_tags.set_title(
            "Top 10 Tags", fontsize=11, fontweight="bold", color="#0f172a", pad=10
        )
        ax_tags.set_xlabel("Frequency", fontsize=9, color="#475569")
        ax_tags.grid(axis="x", linestyle="--", alpha=0.4, color="#94a3b8")
    else:
        ax_tags.set_title("Top 10 Tags", fontsize=11, fontweight="bold", color="#0f172a")
        ax_tags.text(0.5, 0.5, "No tags available", ha="center", va="center", transform=ax_tags.transAxes)

    if summary.top_authors:
        authors, a_counts = zip(*reversed(summary.top_authors))
        ax_authors.barh(authors, a_counts, color="#0d9488", height=0.65)
        ax_authors.set_title(
            "Records by Author (Top 10)",
            fontsize=11,
            fontweight="bold",
            color="#0f172a",
            pad=10,
        )
        ax_authors.set_xlabel("Quotes Count", fontsize=9, color="#475569")
        ax_authors.grid(axis="x", linestyle="--", alpha=0.4, color="#94a3b8")
    else:
        ax_authors.set_title(
            "Records by Author", fontsize=11, fontweight="bold", color="#0f172a"
        )
        ax_authors.text(
            0.5, 0.5, "No authors available", ha="center", va="center", transform=ax_authors.transAxes
        )

    fig.tight_layout(pad=2.2)
    return fig
