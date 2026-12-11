"""Web Scraping & AI Automation Studio - Main Desktop Application (Tasks 01-12)."""

from __future__ import annotations

import logging
import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk
from typing import Any, Callable

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from ai_analyzer import AIAnalyzer, DEFAULT_GROQ_MODELS
from analytics import build_analytics_figure, compute_analytics
from browser_automation import (
    CHROMIUM_INSTALL_INSTRUCTIONS,
    DEFAULT_FORM_URL,
    FORM_DROPDOWN_OPTIONS,
    PlaywrightController,
)
from html_inspector import EXAMPLE_SELECTORS, HTMLInspector
from monitor import SAMPLE_MONITOR_HTML, WebsiteMonitor
from scheduler import TaskSchedulerManager
from scraper import (
    DEFAULT_SCRAPE_URL,
    ScraperError,
    WebScraper,
    build_timestamped_filename,
    export_records,
)
from studio_logger import (
    LOGS_DIR,
    OUTPUT_DIR,
    SCREENSHOTS_DIR,
    ensure_directories,
    setup_logger,
)

# Theme palette
SIDEBAR_BG = "#0f172a"
SIDEBAR_HOVER = "#1e293b"
SIDEBAR_ACTIVE = "#2563eb"
SIDEBAR_TEXT = "#cbd5e1"
CANVAS_BG = "#f1f5f9"
CARD_BG = "#ffffff"
BORDER_COLOR = "#cbd5e1"
TEXT_PRIMARY = "#0f172a"
TEXT_MUTED = "#475569"
ACCENT_BLUE = "#2563eb"
ACCENT_TEAL = "#0d9488"
ACCENT_GREEN = "#16a34a"
ACCENT_AMBER = "#d97706"
ACCENT_RED = "#dc2626"


class WebScrapingStudioApp:
    """Main Tkinter desktop studio integrating all 12 assignment modules."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Web Scraping & AI Automation Studio")
        self.root.geometry("1320x840")
        self.root.minsize(1140, 740)
        self.root.configure(bg=CANVAS_BG)

        ensure_directories()
        self.ui_queue: queue.Queue[Callable[[], None]] = queue.Queue()
        self.log_queue: queue.Queue[str] = queue.Queue()
        self.logger: logging.Logger = setup_logger(
            "WebScrapingStudio", log_queue=self.log_queue
        )

        # Shared backend services
        self.scraper = WebScraper(logger=self.logger)
        self.inspector = HTMLInspector(logger=self.logger)
        self.browser_ctrl = PlaywrightController(logger=self.logger)
        self.monitor = WebsiteMonitor(logger=self.logger)
        self.scheduler = TaskSchedulerManager(logger=self.logger)
        self.ai_analyzer = AIAnalyzer(logger=self.logger)

        # Application state
        self.scraped_records: list[dict] = []
        self.scrape_stop_event = threading.Event()
        self.is_scraping = False
        self.active_nav_key = "home"
        self.nav_buttons: dict[str, tk.Button] = {}
        self.pages: dict[str, tk.Frame] = {}
        self.analytics_canvas: FigureCanvasTkAgg | None = None

        # Global shared Tk variables
        self.header_title_var = tk.StringVar(value="Home Dashboard")
        self.global_status_var = tk.StringVar(value="Ready")
        self.global_records_badge_var = tk.StringVar(value="Records: 0")

        # Settings variables
        self.setting_default_url_var = tk.StringVar(value=DEFAULT_SCRAPE_URL)
        self.setting_delay_var = tk.StringVar(value="0.35")
        self.setting_timeout_var = tk.StringVar(value="15")
        self.setting_groq_model_var = tk.StringVar(value=self.ai_analyzer.model)
        self.setting_headless_var = tk.BooleanVar(value=True)

        # Thread-safe plain-Python mirrors for background workers
        self._cached_default_url = DEFAULT_SCRAPE_URL
        self._cached_delay = 0.35
        self._cached_timeout = 15
        self.setting_default_url_var.trace_add("write", lambda *_: self._sync_cached_settings())
        self.setting_delay_var.trace_add("write", lambda *_: self._sync_cached_settings())
        self.setting_timeout_var.trace_add("write", lambda *_: self._sync_cached_settings())

        self._configure_styles()
        self._register_scheduled_tasks()
        self._build_shell()
        self._build_all_pages()
        self._refresh_home_dashboard()
        self._refresh_analytics()
        self._refresh_monitor_history_table()
        self.show_page("home")

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(75, self._poll_queues)
        self.logger.info("Web Scraping & AI Automation Studio launched.")

    # ------------------------------------------------------------------
    # Styling & Thread-Safe Queue Polling
    # ------------------------------------------------------------------
    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(".", font=("Segoe UI", 10), background=CANVAS_BG, foreground=TEXT_PRIMARY)
        style.configure("Card.TFrame", background=CARD_BG)
        style.configure("TLabel", background=CARD_BG, foreground=TEXT_PRIMARY)
        style.configure("Muted.TLabel", background=CARD_BG, foreground=TEXT_MUTED, font=("Segoe UI", 9))
        style.configure("Header.TLabel", background=CARD_BG, foreground=TEXT_PRIMARY, font=("Segoe UI", 13, "bold"))

        style.configure(
            "Primary.TButton",
            background=ACCENT_BLUE,
            foreground="#ffffff",
            font=("Segoe UI", 10, "bold"),
            padding=(12, 6),
            borderwidth=0,
        )
        style.map(
            "Primary.TButton",
            background=[("active", "#1d4ed8"), ("disabled", "#94a3b8")],
        )

        style.configure(
            "Secondary.TButton",
            background="#e2e8f0",
            foreground=TEXT_PRIMARY,
            font=("Segoe UI", 9, "bold"),
            padding=(10, 6),
            borderwidth=0,
        )
        style.map("Secondary.TButton", background=[("active", "#cbd5e1")])

        style.configure(
            "Success.TButton",
            background=ACCENT_GREEN,
            foreground="#ffffff",
            font=("Segoe UI", 9, "bold"),
            padding=(10, 6),
            borderwidth=0,
        )
        style.map("Success.TButton", background=[("active", "#15803d")])

        style.configure(
            "Danger.TButton",
            background=ACCENT_RED,
            foreground="#ffffff",
            font=("Segoe UI", 9, "bold"),
            padding=(10, 6),
            borderwidth=0,
        )
        style.map(
            "Danger.TButton",
            background=[("active", "#b91c1c"), ("disabled", "#fca5a5")],
        )

        style.configure(
            "Treeview",
            background="#ffffff",
            fieldbackground="#ffffff",
            foreground=TEXT_PRIMARY,
            rowheight=26,
            font=("Segoe UI", 9),
        )
        style.configure(
            "Treeview.Heading",
            background="#e2e8f0",
            foreground=TEXT_PRIMARY,
            font=("Segoe UI", 9, "bold"),
            padding=(6, 5),
        )
        style.configure(
            "Studio.Horizontal.TProgressbar",
            troughcolor="#e2e8f0",
            background=ACCENT_BLUE,
            thickness=10,
        )

    def post_ui(self, fn: Callable[[], None]) -> None:
        """Enqueue a UI update callable so Tkinter widgets are touched only on the main thread."""
        self.ui_queue.put(fn)

    def _poll_queues(self) -> None:
        while True:
            try:
                fn = self.ui_queue.get_nowait()
                fn()
            except queue.Empty:
                break
            except Exception as exc:
                self.logger.error("UI callback error: %s", exc)

        log_lines: list[str] = []
        while True:
            try:
                log_lines.append(self.log_queue.get_nowait())
            except queue.Empty:
                break
        if log_lines:
            self._append_logs_to_views(log_lines)

        self.root.after(75, self._poll_queues)

    def _set_global_status(self, message: str, busy: bool = False) -> None:
        self.global_status_var.set(message)
        if busy:
            self.header_spinner.start(12)
        else:
            self.header_spinner.stop()

    def _create_card(self, parent: tk.Widget, title: str | None = None, pad: int = 14) -> tk.Frame:
        outer = tk.Frame(
            parent,
            bg=CARD_BG,
            highlightbackground=BORDER_COLOR,
            highlightthickness=1,
            padx=pad,
            pady=pad,
        )
        if title:
            tk.Label(
                outer,
                text=title,
                bg=CARD_BG,
                fg=TEXT_PRIMARY,
                font=("Segoe UI", 11, "bold"),
                anchor="w",
            ).pack(fill="x", pady=(0, 8))
        return outer

    # ------------------------------------------------------------------
    # Shell Layout: Sidebar + Header + Stacked Views
    # ------------------------------------------------------------------
    def _build_shell(self) -> None:
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(1, weight=1)

        # Sidebar
        sidebar = tk.Frame(self.root, bg=SIDEBAR_BG, width=235)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        brand_frame = tk.Frame(sidebar, bg=SIDEBAR_BG, padx=16, pady=18)
        brand_frame.pack(fill="x")
        tk.Label(
            brand_frame,
            text="Web Scraping\n& AI Studio",
            bg=SIDEBAR_BG,
            fg="#ffffff",
            font=("Segoe UI", 14, "bold"),
            justify="left",
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            brand_frame,
            text="Automation & Analytics Suite",
            bg=SIDEBAR_BG,
            fg="#94a3b8",
            font=("Segoe UI", 8),
            anchor="w",
        ).pack(fill="x", pady=(4, 0))

        tk.Frame(sidebar, bg="#1e293b", height=1).pack(fill="x", padx=12, pady=(0, 10))

        nav_items = [
            ("home", "Home Dashboard"),
            ("scraper", "Website Scraper"),
            ("inspector", "HTML Element Inspector"),
            ("browser", "Browser Automation"),
            ("monitor", "Website Change Monitor"),
            ("scheduler", "Task Scheduler"),
            ("ai", "Groq AI Analysis"),
            ("analytics", "Data Analytics"),
            ("logs", "Activity Logs"),
            ("settings", "Application Settings"),
        ]

        for key, label in nav_items:
            btn = tk.Button(
                sidebar,
                text=f"  {label}",
                anchor="w",
                bg=SIDEBAR_BG,
                fg=SIDEBAR_TEXT,
                activebackground=SIDEBAR_ACTIVE,
                activeforeground="#ffffff",
                relief="flat",
                bd=0,
                font=("Segoe UI", 10),
                padx=14,
                pady=9,
                cursor="hand2",
                command=lambda k=key: self.show_page(k),
            )
            btn.pack(fill="x", padx=8, pady=2)
            self.nav_buttons[key] = btn

        footer = tk.Frame(sidebar, bg=SIDEBAR_BG, padx=14, pady=12)
        footer.pack(side="bottom", fill="x")
        tk.Label(
            footer,
            text="Python • Tkinter • Playwright\nPandas • Matplotlib • Groq",
            bg=SIDEBAR_BG,
            fg="#64748b",
            font=("Segoe UI", 8),
            justify="left",
            anchor="w",
        ).pack(fill="x")

        # Main Content Area
        right_shell = tk.Frame(self.root, bg=CANVAS_BG)
        right_shell.grid(row=0, column=1, sticky="nsew")
        right_shell.grid_rowconfigure(1, weight=1)
        right_shell.grid_columnconfigure(0, weight=1)

        # Top Header Bar
        header = tk.Frame(
            right_shell,
            bg=CARD_BG,
            highlightbackground=BORDER_COLOR,
            highlightthickness=1,
            padx=20,
            pady=10,
        )
        header.grid(row=0, column=0, sticky="ew")

        tk.Label(
            header,
            textvariable=self.header_title_var,
            bg=CARD_BG,
            fg=TEXT_PRIMARY,
            font=("Segoe UI", 14, "bold"),
        ).pack(side="left")

        right_hdr = tk.Frame(header, bg=CARD_BG)
        right_hdr.pack(side="right")

        self.header_spinner = ttk.Progressbar(
            right_hdr,
            mode="indeterminate",
            length=100,
            style="Studio.Horizontal.TProgressbar",
        )
        self.header_spinner.pack(side="left", padx=(0, 10))

        tk.Label(
            right_hdr,
            textvariable=self.global_records_badge_var,
            bg="#dbeafe",
            fg="#1e40af",
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=4,
        ).pack(side="left", padx=(0, 8))

        tk.Label(
            right_hdr,
            textvariable=self.global_status_var,
            bg="#e2e8f0",
            fg=TEXT_PRIMARY,
            font=("Segoe UI", 9),
            padx=10,
            pady=4,
        ).pack(side="left")

        # Content stack container
        self.content_container = tk.Frame(right_shell, bg=CANVAS_BG, padx=18, pady=16)
        self.content_container.grid(row=1, column=0, sticky="nsew")
        self.content_container.grid_rowconfigure(0, weight=1)
        self.content_container.grid_columnconfigure(0, weight=1)

    def show_page(self, key: str) -> None:
        self.active_nav_key = key
        titles = {
            "home": "Home Dashboard",
            "scraper": "Web Scraping Studio (Tasks 01–04)",
            "inspector": "HTML Element Inspector (Task 05)",
            "browser": "Playwright Browser & Form Automation (Tasks 06–07)",
            "monitor": "Website Change Monitoring (Task 08)",
            "scheduler": "Task Scheduler (Task 09)",
            "ai": "Groq AI Analysis (Task 10)",
            "analytics": "Data Analytics Dashboard (Task 11)",
            "logs": "Activity Logs",
            "settings": "Application Settings",
        }
        self.header_title_var.set(titles.get(key, "Web Scraping & AI Automation Studio"))
        for nav_key, btn in self.nav_buttons.items():
            if nav_key == key:
                btn.configure(bg=SIDEBAR_ACTIVE, fg="#ffffff", font=("Segoe UI", 10, "bold"))
            else:
                btn.configure(bg=SIDEBAR_BG, fg=SIDEBAR_TEXT, font=("Segoe UI", 10))
        page = self.pages[key]
        page.tkraise()
        if key == "home":
            self._refresh_home_dashboard()
        elif key == "analytics":
            self._refresh_analytics()
        elif key == "ai":
            self.ai_key_status_var.set(self.ai_analyzer.get_key_status_text())

    def _build_all_pages(self) -> None:
        builders = {
            "home": self._build_home_page,
            "scraper": self._build_scraper_page,
            "inspector": self._build_inspector_page,
            "browser": self._build_browser_page,
            "monitor": self._build_monitor_page,
            "scheduler": self._build_scheduler_page,
            "ai": self._build_ai_page,
            "analytics": self._build_analytics_page,
            "logs": self._build_logs_page,
            "settings": self._build_settings_page,
        }
        for key, builder in builders.items():
            frame = tk.Frame(self.content_container, bg=CANVAS_BG)
            frame.grid(row=0, column=0, sticky="nsew")
            self.pages[key] = frame
            builder(frame)

    # ------------------------------------------------------------------
    # Page 1: Home Dashboard (Task 12)
    # ------------------------------------------------------------------
    def _build_home_page(self, parent: tk.Frame) -> None:
        hero = self._create_card(parent, pad=18)
        hero.pack(fill="x", pady=(0, 14))
        tk.Label(
            hero,
            text="Welcome to Web Scraping & AI Automation Studio",
            bg=CARD_BG,
            fg=TEXT_PRIMARY,
            font=("Segoe UI", 16, "bold"),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            hero,
            text=(
                "Integrated desktop workbench for HTTP scraping, CSS element inspection, "
                "Playwright Chromium automation, website change detection, scheduled tasks, "
                "Groq AI insights, and Pandas/Matplotlib analytics."
            ),
            bg=CARD_BG,
            fg=TEXT_MUTED,
            font=("Segoe UI", 10),
            wraplength=920,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(6, 12))

        quick_bar = tk.Frame(hero, bg=CARD_BG)
        quick_bar.pack(fill="x")
        for label, target_key in (
            ("Open Website Scraper", "scraper"),
            ("Inspect HTML Elements", "inspector"),
            ("Launch Browser Tools", "browser"),
            ("Run AI Analysis", "ai"),
            ("View Analytics", "analytics"),
        ):
            ttk.Button(
                quick_bar,
                text=label,
                style="Primary.TButton" if target_key == "scraper" else "Secondary.TButton",
                command=lambda k=target_key: self.show_page(k),
            ).pack(side="left", padx=(0, 8))

        # KPI Cards Grid
        kpi_grid = tk.Frame(parent, bg=CANVAS_BG)
        kpi_grid.pack(fill="x", pady=(0, 14))
        for i in range(4):
            kpi_grid.grid_columnconfigure(i, weight=1, uniform="kpi")

        self.home_kpi_records = tk.StringVar(value="0")
        self.home_kpi_authors = tk.StringVar(value="0")
        self.home_kpi_browser = tk.StringVar(value="Closed")
        self.home_kpi_scheduler = tk.StringVar(value="Stopped")

        kpi_specs = [
            ("Scraped Records", self.home_kpi_records, ACCENT_BLUE),
            ("Unique Authors", self.home_kpi_authors, ACCENT_TEAL),
            ("Playwright Browser", self.home_kpi_browser, ACCENT_AMBER),
            ("Task Scheduler", self.home_kpi_scheduler, ACCENT_GREEN),
        ]
        for col, (title, var, color) in enumerate(kpi_specs):
            card = self._create_card(kpi_grid, pad=14)
            card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 8, 0))
            tk.Label(card, text=title, bg=CARD_BG, fg=TEXT_MUTED, font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
            tk.Label(card, textvariable=var, bg=CARD_BG, fg=color, font=("Segoe UI", 18, "bold"), anchor="w").pack(fill="x", pady=(6, 0))

        # Recent Activity Preview
        recent_card = self._create_card(parent, title="Recent Studio Activity", pad=14)
        recent_card.pack(fill="both", expand=True)
        self.home_logs_text = scrolledtext.ScrolledText(
            recent_card,
            height=12,
            font=("Consolas", 9),
            bg="#0f172a",
            fg="#e2e8f0",
            relief="flat",
            state="disabled",
        )
        self.home_logs_text.pack(fill="both", expand=True)

    def _refresh_home_dashboard(self) -> None:
        summary = compute_analytics(self.scraped_records)
        self.home_kpi_records.set(str(summary.total_records))
        self.home_kpi_authors.set(str(summary.unique_authors))
        self.home_kpi_browser.set("Open" if self.browser_ctrl.is_browser_open else "Closed")
        self.home_kpi_scheduler.set(
            f"Running ({self.scheduler.active_task_name})"
            if self.scheduler.is_running
            else "Stopped"
        )
        self.global_records_badge_var.set(f"Records: {summary.total_records}")

    # ------------------------------------------------------------------
    # Page 2: Website Scraper (Tasks 01, 02, 03, 04)
    # ------------------------------------------------------------------
    def _build_scraper_page(self, parent: tk.Frame) -> None:
        # Controls Card
        ctrl_card = self._create_card(parent, title="Scraper Controls & Export", pad=12)
        ctrl_card.pack(fill="x", pady=(0, 10))

        url_row = tk.Frame(ctrl_card, bg=CARD_BG)
        url_row.pack(fill="x", pady=(0, 8))
        tk.Label(url_row, text="Target URL:", bg=CARD_BG, font=("Segoe UI", 10, "bold")).pack(side="left", padx=(0, 8))
        self.scrape_url_var = tk.StringVar(value=DEFAULT_SCRAPE_URL)
        ttk.Entry(url_row, textvariable=self.scrape_url_var, font=("Segoe UI", 10)).pack(
            side="left", fill="x", expand=True, padx=(0, 8)
        )
        self.btn_fetch = ttk.Button(
            url_row, text="Fetch Website", style="Secondary.TButton", command=self._on_fetch_website
        )
        self.btn_fetch.pack(side="left", padx=(0, 6))
        self.btn_scrape_one = ttk.Button(
            url_row, text="Scrape Quotes", style="Primary.TButton", command=self._on_scrape_single_page
        )
        self.btn_scrape_one.pack(side="left", padx=(0, 6))
        self.btn_scrape_all = ttk.Button(
            url_row, text="Scrape All Pages", style="Primary.TButton", command=self._on_scrape_all_pages
        )
        self.btn_scrape_all.pack(side="left", padx=(0, 6))
        self.btn_stop_scrape = ttk.Button(
            url_row, text="Stop Scraping", style="Danger.TButton", command=self._on_stop_scraping, state="disabled"
        )
        self.btn_stop_scrape.pack(side="left", padx=(0, 6))
        ttk.Button(
            url_row, text="Clear", style="Secondary.TButton", command=self._on_clear_scraper
        ).pack(side="left")

        export_row = tk.Frame(ctrl_card, bg=CARD_BG)
        export_row.pack(fill="x")
        tk.Label(export_row, text="Export Dataset:", bg=CARD_BG, font=("Segoe UI", 9, "bold"), fg=TEXT_MUTED).pack(side="left", padx=(0, 8))
        ttk.Button(
            export_row, text="Export CSV", style="Success.TButton", command=lambda: self._on_export("csv")
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            export_row, text="Export Excel", style="Success.TButton", command=lambda: self._on_export("xlsx")
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            export_row, text="Export JSON", style="Success.TButton", command=lambda: self._on_export("json")
        ).pack(side="left", padx=(0, 14))

        self.scrape_progress_bar = ttk.Progressbar(
            export_row,
            mode="indeterminate",
            length=180,
            style="Studio.Horizontal.TProgressbar",
        )
        self.scrape_progress_bar.pack(side="right", padx=(8, 0))
        self.scrape_loading_var = tk.StringVar(value="Idle")
        tk.Label(export_row, textvariable=self.scrape_loading_var, bg=CARD_BG, fg=ACCENT_BLUE, font=("Segoe UI", 9, "bold")).pack(side="right")

        # Metadata & Counters Strip
        meta_card = self._create_card(parent, pad=10)
        meta_card.pack(fill="x", pady=(0, 10))
        self.http_status_var = tk.StringVar(value="HTTP Status: -")
        self.site_title_var = tk.StringVar(value="Website Title: -")
        self.pages_counter_var = tk.StringVar(value="Pages Scraped: 0 (Current: -)")
        self.records_counter_var = tk.StringVar(value="Total Records: 0")

        for var, fg_col in (
            (self.http_status_var, TEXT_PRIMARY),
            (self.site_title_var, TEXT_PRIMARY),
            (self.pages_counter_var, ACCENT_BLUE),
            (self.records_counter_var, ACCENT_TEAL),
        ):
            tk.Label(
                meta_card,
                textvariable=var,
                bg="#f8fafc",
                fg=fg_col,
                font=("Segoe UI", 9, "bold"),
                padx=10,
                pady=4,
            ).pack(side="left", padx=(0, 10))

        # Split Pane: Treeview (Task 02/03) + First 1000 HTML Chars Preview (Task 01)
        paned = ttk.PanedWindow(parent, orient="vertical")
        paned.pack(fill="both", expand=True)

        tree_card = self._create_card(paned, title="Extracted Quotes (Quote, Author, Tags)", pad=10)
        tree_wrap = tk.Frame(tree_card, bg=CARD_BG)
        tree_wrap.pack(fill="both", expand=True)
        tree_wrap.grid_rowconfigure(0, weight=1)
        tree_wrap.grid_columnconfigure(0, weight=1)

        self.quotes_tree = ttk.Treeview(
            tree_wrap,
            columns=("Quote", "Author", "Tags"),
            show="headings",
            selectmode="browse",
        )
        self.quotes_tree.heading("Quote", text="Quote")
        self.quotes_tree.heading("Author", text="Author")
        self.quotes_tree.heading("Tags", text="Tags")
        self.quotes_tree.column("Quote", width=620, minwidth=280, stretch=True)
        self.quotes_tree.column("Author", width=180, minwidth=120, stretch=False)
        self.quotes_tree.column("Tags", width=260, minwidth=150, stretch=True)

        vsb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.quotes_tree.yview)
        hsb = ttk.Scrollbar(tree_wrap, orient="horizontal", command=self.quotes_tree.xview)
        self.quotes_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.quotes_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        html_card = self._create_card(paned, title="HTML Preview (First 1000 Characters)", pad=10)
        self.html_preview_text = scrolledtext.ScrolledText(
            html_card,
            height=8,
            font=("Consolas", 9),
            bg="#f8fafc",
            fg=TEXT_PRIMARY,
            wrap="word",
        )
        self.html_preview_text.pack(fill="both", expand=True)

        paned.add(tree_card, weight=3)
        paned.add(html_card, weight=2)

    def _set_scraping_busy(self, busy: bool, label: str = "Idle") -> None:
        self.is_scraping = busy
        state_normal = "disabled" if busy else "normal"
        self.btn_fetch.configure(state=state_normal)
        self.btn_scrape_one.configure(state=state_normal)
        self.btn_scrape_all.configure(state=state_normal)
        self.btn_stop_scrape.configure(state="normal" if busy else "disabled")
        self.scrape_loading_var.set(label)
        if busy:
            self.scrape_progress_bar.start(12)
            self._set_global_status(label, busy=True)
        else:
            self.scrape_progress_bar.stop()
            self._set_global_status("Ready", busy=False)

    def _populate_quotes_tree(self, records: list[dict]) -> None:
        self.quotes_tree.delete(*self.quotes_tree.get_children())
        for idx, rec in enumerate(records):
            self.quotes_tree.insert(
                "",
                "end",
                iid=str(idx),
                values=(rec.get("quote", ""), rec.get("author", ""), rec.get("tags", "")),
            )
        self.records_counter_var.set(f"Total Records: {len(records)}")
        self.global_records_badge_var.set(f"Records: {len(records)}")

    def _on_fetch_website(self) -> None:
        url = self.scrape_url_var.get()
        timeout = self._get_timeout_setting()
        self._set_scraping_busy(True, "Fetching website...")

        def worker() -> None:
            try:
                self.scraper.timeout = timeout
                result = self.scraper.fetch_website(url)

                def apply() -> None:
                    self.http_status_var.set(f"HTTP Status: {result.status_code}")
                    self.site_title_var.set(f"Website Title: {result.title}")
                    self.html_preview_text.delete("1.0", tk.END)
                    self.html_preview_text.insert("1.0", result.html_preview)
                    self._set_scraping_busy(False)
                    self._set_global_status(f"Fetched {result.url} ({result.status_code})")

                self.post_ui(apply)
            except Exception as exc:
                self.post_ui(
                    lambda err=exc: self._handle_scraper_error("Fetch Website Error", err)
                )

        threading.Thread(target=worker, daemon=True).start()

    def _on_scrape_single_page(self) -> None:
        url = self.scrape_url_var.get()
        timeout = self._get_timeout_setting()
        self._set_scraping_busy(True, "Scraping quotes...")

        def worker() -> None:
            try:
                self.scraper.timeout = timeout
                fetch_res = self.scraper.fetch_website(url)
                records, _ = self.scraper.parse_quotes_from_html(
                    fetch_res.raw_html, fetch_res.url
                )
                if not records:
                    raise ScraperError("No quote elements (div.quote) found on this page.")

                def apply() -> None:
                    self.scraped_records = records
                    self.http_status_var.set(f"HTTP Status: {fetch_res.status_code}")
                    self.site_title_var.set(f"Website Title: {fetch_res.title}")
                    self.html_preview_text.delete("1.0", tk.END)
                    self.html_preview_text.insert("1.0", fetch_res.html_preview)
                    self.pages_counter_var.set("Pages Scraped: 1 (Current: Page 1)")
                    self._populate_quotes_tree(records)
                    self._set_scraping_busy(False)
                    self._set_global_status(f"Scraped {len(records)} quotes")
                    self._refresh_home_dashboard()
                    self._refresh_analytics()

                self.post_ui(apply)
            except Exception as exc:
                self.post_ui(
                    lambda err=exc: self._handle_scraper_error("Scrape Error", err)
                )

        threading.Thread(target=worker, daemon=True).start()

    def _on_scrape_all_pages(self) -> None:
        url = self.scrape_url_var.get()
        timeout = self._get_timeout_setting()
        delay = self._get_delay_setting()
        self.scrape_stop_event.clear()
        self._set_scraping_busy(True, "Scraping all pages...")
        self.scraped_records = []
        self._populate_quotes_tree([])
        self.pages_counter_var.set("Pages Scraped: 0 (Current: Starting...)")

        def on_progress(page_num: int, total_count: int, page_records: list[dict]) -> None:
            def update() -> None:
                for rec in page_records:
                    self.quotes_tree.insert(
                        "",
                        "end",
                        values=(rec.get("quote", ""), rec.get("author", ""), rec.get("tags", "")),
                    )
                self.pages_counter_var.set(
                    f"Pages Scraped: {page_num} (Current: Page {page_num})"
                )
                self.records_counter_var.set(f"Total Records: {total_count}")
                self.global_records_badge_var.set(f"Records: {total_count}")
                self.scrape_loading_var.set(f"Scraping page {page_num}...")

            self.post_ui(update)

        def worker() -> None:
            try:
                self.scraper.timeout = timeout
                records, total_pages, cancelled = self.scraper.scrape_all_pages(
                    start_url=url,
                    delay_seconds=delay,
                    stop_event=self.scrape_stop_event,
                    progress_callback=on_progress,
                )

                def finish() -> None:
                    self.scraped_records = records
                    self._populate_quotes_tree(records)
                    status_msg = (
                        f"Stopped after {total_pages} page(s): {len(records)} records kept."
                        if cancelled
                        else f"Completed {total_pages} page(s): {len(records)} records."
                    )
                    self.pages_counter_var.set(
                        f"Pages Scraped: {total_pages} (Current: {'Stopped' if cancelled else 'Done'})"
                    )
                    self._set_scraping_busy(False)
                    self._set_global_status(status_msg)
                    self._refresh_home_dashboard()
                    self._refresh_analytics()

                self.post_ui(finish)
            except Exception as exc:
                self.post_ui(
                    lambda err=exc: self._handle_scraper_error("Pagination Error", err)
                )

        threading.Thread(target=worker, daemon=True).start()

    def _on_stop_scraping(self) -> None:
        self.scrape_stop_event.set()
        self.scrape_loading_var.set("Stopping...")
        self.btn_stop_scrape.configure(state="disabled")
        self.logger.info("User requested scraping cancellation.")

    def _on_clear_scraper(self) -> None:
        self.scrape_url_var.set(self.setting_default_url_var.get() or DEFAULT_SCRAPE_URL)
        self.http_status_var.set("HTTP Status: -")
        self.site_title_var.set("Website Title: -")
        self.pages_counter_var.set("Pages Scraped: 0 (Current: -)")
        self.html_preview_text.delete("1.0", tk.END)
        self.scraped_records = []
        self._populate_quotes_tree([])
        self._refresh_home_dashboard()
        self._refresh_analytics()
        self._set_global_status("Cleared scraper view")

    def _handle_scraper_error(self, title: str, exc: Exception) -> None:
        self._set_scraping_busy(False)
        self._set_global_status(f"Error: {exc}")
        messagebox.showerror(title, str(exc))

    def _on_export(self, fmt: str) -> None:
        if not self.scraped_records:
            messagebox.showwarning(
                "Empty Dataset",
                "There are no scraped records to export. Scrape quotes first.",
            )
            return

        ensure_directories()
        default_name = build_timestamped_filename("scraped_quotes", fmt)
        ext_map = {
            "csv": [("CSV files", "*.csv")],
            "xlsx": [("Excel Workbook", "*.xlsx")],
            "json": [("JSON files", "*.json")],
        }
        chosen = filedialog.asksaveasfilename(
            title=f"Export Scraped Data as {fmt.upper()}",
            initialdir=str(OUTPUT_DIR),
            initialfile=default_name,
            defaultextension=f".{fmt}",
            filetypes=ext_map[fmt],
        )
        if not chosen:
            return

        try:
            saved_path = export_records(self.scraped_records, fmt, chosen)
            self.logger.info("Exported %d records to %s", len(self.scraped_records), saved_path)
            self._set_global_status(f"Exported {saved_path.name}")
            messagebox.showinfo(
                "Export Successful",
                f"Exported {len(self.scraped_records)} records to:\n{saved_path}",
            )
        except Exception as exc:
            self.logger.error("Export failed: %s", exc)
            messagebox.showerror("Export Failed", str(exc))

    # ------------------------------------------------------------------
    # Page 3: HTML Element Inspector (Task 05)
    # ------------------------------------------------------------------
    def _build_inspector_page(self, parent: tk.Frame) -> None:
        ctrl = self._create_card(parent, title="CSS Selector Inspector", pad=12)
        ctrl.pack(fill="x", pady=(0, 10))

        row1 = tk.Frame(ctrl, bg=CARD_BG)
        row1.pack(fill="x", pady=(0, 8))
        tk.Label(row1, text="URL:", bg=CARD_BG, font=("Segoe UI", 10, "bold")).pack(side="left", padx=(0, 8))
        self.insp_url_var = tk.StringVar(value=DEFAULT_SCRAPE_URL)
        ttk.Entry(row1, textvariable=self.insp_url_var).pack(side="left", fill="x", expand=True, padx=(0, 10))

        tk.Label(row1, text="CSS Selector:", bg=CARD_BG, font=("Segoe UI", 10, "bold")).pack(side="left", padx=(0, 8))
        self.insp_selector_var = tk.StringVar(value=".quote")
        ttk.Entry(row1, textvariable=self.insp_selector_var, width=24).pack(side="left", padx=(0, 10))

        self.btn_inspect = ttk.Button(
            row1, text="Inspect Elements", style="Primary.TButton", command=self._on_inspect_elements
        )
        self.btn_inspect.pack(side="left")

        row2 = tk.Frame(ctrl, bg=CARD_BG)
        row2.pack(fill="x")
        tk.Label(row2, text="Example Selectors:", bg=CARD_BG, fg=TEXT_MUTED, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 8))
        for sel in EXAMPLE_SELECTORS:
            ttk.Button(
                row2,
                text=sel,
                style="Secondary.TButton",
                command=lambda s=sel: self.insp_selector_var.set(s),
            ).pack(side="left", padx=(0, 6))

        self.insp_count_var = tk.StringVar(value="Matching Elements: 0")
        tk.Label(
            row2,
            textvariable=self.insp_count_var,
            bg="#dbeafe",
            fg="#1e40af",
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=4,
        ).pack(side="right")

        split = tk.Frame(parent, bg=CANVAS_BG)
        split.pack(fill="both", expand=True)
        split.grid_rowconfigure(0, weight=1)
        split.grid_columnconfigure(0, weight=1)
        split.grid_columnconfigure(1, weight=1)

        text_card = self._create_card(split, title="Extracted Element Text", pad=10)
        text_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.insp_text_area = scrolledtext.ScrolledText(
            text_card, font=("Segoe UI", 10), bg="#f8fafc", wrap="word"
        )
        self.insp_text_area.pack(fill="both", expand=True)

        html_card = self._create_card(split, title="Matching HTML Source", pad=10)
        html_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.insp_html_area = scrolledtext.ScrolledText(
            html_card, font=("Consolas", 9), bg="#f8fafc", wrap="none"
        )
        self.insp_html_area.pack(fill="both", expand=True)

    def _on_inspect_elements(self) -> None:
        url = self.insp_url_var.get()
        selector = self.insp_selector_var.get()
        timeout = self._get_timeout_setting()
        self.btn_inspect.configure(state="disabled")
        self._set_global_status(f"Inspecting '{selector}'...", busy=True)

        def worker() -> None:
            try:
                self.inspector.timeout = timeout
                res = self.inspector.inspect_elements(url, selector)

                def apply() -> None:
                    self.insp_count_var.set(f"Matching Elements: {res.total_matches}")
                    self.insp_text_area.delete("1.0", tk.END)
                    self.insp_text_area.insert("1.0", res.extracted_text)
                    self.insp_html_area.delete("1.0", tk.END)
                    self.insp_html_area.insert("1.0", res.matching_html)
                    self.btn_inspect.configure(state="normal")
                    self._set_global_status(
                        f"Inspector found {res.total_matches} match(es) for '{res.selector}'"
                    )

                self.post_ui(apply)
            except Exception as exc:
                def on_err(err: Exception = exc) -> None:
                    self.btn_inspect.configure(state="normal")
                    self._set_global_status("Inspector error")
                    messagebox.showerror("HTML Inspector Error", str(err))

                self.post_ui(on_err)

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------------
    # Page 4: Playwright Browser & Form Automation (Tasks 06 & 07)
    # ------------------------------------------------------------------
    def _build_browser_page(self, parent: tk.Frame) -> None:
        # Task 06 Browser Control Card
        browser_card = self._create_card(
            parent, title="Chromium Browser Controls (Task 06)", pad=12
        )
        browser_card.pack(fill="x", pady=(0, 10))

        top_row = tk.Frame(browser_card, bg=CARD_BG)
        top_row.pack(fill="x", pady=(0, 8))
        tk.Label(top_row, text="Target URL:", bg=CARD_BG, font=("Segoe UI", 10, "bold")).pack(side="left", padx=(0, 8))
        self.browser_url_var = tk.StringVar(value=DEFAULT_SCRAPE_URL)
        ttk.Entry(top_row, textvariable=self.browser_url_var).pack(side="left", fill="x", expand=True, padx=(0, 10))

        ttk.Checkbutton(
            top_row, text="Headless Mode", variable=self.setting_headless_var
        ).pack(side="left", padx=(0, 10))

        self.browser_status_var = tk.StringVar(value="Browser Status: Closed")
        tk.Label(
            top_row,
            textvariable=self.browser_status_var,
            bg="#e2e8f0",
            fg=TEXT_PRIMARY,
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=4,
        ).pack(side="right")

        btn_row = tk.Frame(browser_card, bg=CARD_BG)
        btn_row.pack(fill="x", pady=(0, 8))
        for text, style_name, cmd in (
            ("Launch Browser", "Primary.TButton", self._on_launch_browser),
            ("Open Website", "Secondary.TButton", self._on_open_website),
            ("Extract Page Title", "Secondary.TButton", self._on_extract_browser_title),
            ("Take Screenshot", "Success.TButton", self._on_take_screenshot),
            ("Close Browser", "Danger.TButton", self._on_close_browser),
        ):
            ttk.Button(btn_row, text=text, style=style_name, command=cmd).pack(side="left", padx=(0, 8))

        self.browser_output_var = tk.StringVar(
            value=f"Screenshots saved to: {SCREENSHOTS_DIR}"
        )
        tk.Label(
            browser_card,
            textvariable=self.browser_output_var,
            bg="#f8fafc",
            fg=ACCENT_BLUE,
            font=("Segoe UI", 9),
            anchor="w",
            padx=8,
            pady=6,
        ).pack(fill="x")

        # Task 07 Form Automation Card
        form_card = self._create_card(
            parent, title="Automated Form Interaction (Task 07)", pad=12
        )
        form_card.pack(fill="both", expand=True, pady=(0, 10))

        grid_f = tk.Frame(form_card, bg=CARD_BG)
        grid_f.pack(fill="x", pady=(0, 8))
        grid_f.grid_columnconfigure(1, weight=1)

        tk.Label(grid_f, text="Form Target URL:", bg=CARD_BG, font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="w", pady=4, padx=(0, 10))
        self.form_url_var = tk.StringVar(value=DEFAULT_FORM_URL)
        ttk.Entry(grid_f, textvariable=self.form_url_var).grid(row=0, column=1, columnspan=3, sticky="ew", pady=4)

        tk.Label(grid_f, text="Text Input:", bg=CARD_BG, font=("Segoe UI", 9, "bold")).grid(row=1, column=0, sticky="w", pady=4, padx=(0, 10))
        self.form_text_var = tk.StringVar(value="WebScrapingStudio Demo User")
        ttk.Entry(grid_f, textvariable=self.form_text_var).grid(row=1, column=1, sticky="ew", pady=4, padx=(0, 14))

        tk.Label(grid_f, text="Dropdown Option:", bg=CARD_BG, font=("Segoe UI", 9, "bold")).grid(row=1, column=2, sticky="w", pady=4, padx=(0, 8))
        self.form_dropdown_var = tk.StringVar(value="Two")
        ttk.Combobox(
            grid_f,
            textvariable=self.form_dropdown_var,
            values=[lbl for lbl, _ in FORM_DROPDOWN_OPTIONS],
            state="readonly",
            width=16,
        ).grid(row=1, column=3, sticky="w", pady=4)

        tk.Label(grid_f, text="Dummy Password:", bg=CARD_BG, font=("Segoe UI", 9, "bold")).grid(row=2, column=0, sticky="w", pady=4, padx=(0, 10))
        self.form_password_var = tk.StringVar(value="DummyTestPass!2026")
        ttk.Entry(grid_f, textvariable=self.form_password_var, show="*").grid(row=2, column=1, sticky="ew", pady=4, padx=(0, 14))

        self.btn_run_form = ttk.Button(
            grid_f,
            text="Run Form Automation",
            style="Primary.TButton",
            command=self._on_run_form_automation,
        )
        self.btn_run_form.grid(row=2, column=2, columnspan=2, sticky="e", pady=4)

        self.form_progress_var = tk.StringVar(
            value="Uses dummy test credentials only. Never enter real passwords."
        )
        tk.Label(
            form_card,
            textvariable=self.form_progress_var,
            bg=CARD_BG,
            fg=TEXT_MUTED,
            font=("Segoe UI", 9),
            anchor="w",
        ).pack(fill="x", pady=(2, 6))

        self.form_result_text = scrolledtext.ScrolledText(
            form_card, height=7, font=("Consolas", 9), bg="#f8fafc"
        )
        self.form_result_text.pack(fill="both", expand=True)

        # Chromium instructions banner
        info_card = self._create_card(parent, pad=10)
        info_card.pack(fill="x")
        tk.Label(
            info_card,
            text=CHROMIUM_INSTALL_INSTRUCTIONS.replace("\n", "  |  "),
            bg=CARD_BG,
            fg=TEXT_MUTED,
            font=("Segoe UI", 8),
            anchor="w",
            wraplength=980,
            justify="left",
        ).pack(fill="x")

    def _on_launch_browser(self) -> None:
        self._set_global_status("Launching Chromium...", busy=True)

        def cb(ok: bool, data: Any) -> None:
            def ui() -> None:
                if ok:
                    self.browser_status_var.set("Browser Status: Running")
                    self.browser_output_var.set(str(data))
                    self._set_global_status(str(data))
                    self._refresh_home_dashboard()
                else:
                    self._set_global_status("Browser launch failed")
                    messagebox.showerror("Playwright Launch Error", str(data))

            self.post_ui(ui)

        self.browser_ctrl.submit_async(
            "launch", {"headless": self.setting_headless_var.get()}, cb
        )

    def _on_close_browser(self) -> None:
        def cb(ok: bool, data: Any) -> None:
            def ui() -> None:
                self.browser_status_var.set("Browser Status: Closed")
                self.browser_output_var.set(str(data))
                self._set_global_status("Browser closed")
                self._refresh_home_dashboard()

            self.post_ui(ui)

        self.browser_ctrl.submit_async("close", {}, cb)

    def _on_open_website(self) -> None:
        url = self.browser_url_var.get()
        self._set_global_status(f"Opening {url} in Chromium...", busy=True)

        def cb(ok: bool, data: Any) -> None:
            def ui() -> None:
                if ok:
                    self.browser_status_var.set("Browser Status: Running")
                    self.browser_output_var.set(
                        f"Opened: {data['url']} | Title: {data['title']}"
                    )
                    self._set_global_status("Website opened in Chromium")
                    self._refresh_home_dashboard()
                else:
                    self._set_global_status("Failed to open website")
                    messagebox.showerror("Browser Navigation Error", str(data))

            self.post_ui(ui)

        self.browser_ctrl.submit_async(
            "open", {"url": url, "headless": self.setting_headless_var.get()}, cb
        )

    def _on_extract_browser_title(self) -> None:
        self._set_global_status("Extracting page title...", busy=True)

        def cb(ok: bool, data: Any) -> None:
            def ui() -> None:
                if ok:
                    self.browser_output_var.set(
                        f"Extracted Page Title: '{data['title']}' ({data['url']})"
                    )
                    self._set_global_status(f"Title: {data['title']}")
                else:
                    self._set_global_status("Title extraction failed")
                    messagebox.showerror("Browser Error", str(data))

            self.post_ui(ui)

        self.browser_ctrl.submit_async("title", {}, cb)

    def _on_take_screenshot(self) -> None:
        self._set_global_status("Capturing screenshot...", busy=True)

        def cb(ok: bool, data: Any) -> None:
            def ui() -> None:
                if ok:
                    self.browser_output_var.set(f"Screenshot saved: {data}")
                    self._set_global_status(f"Screenshot saved: {Path(data).name}")
                    messagebox.showinfo("Screenshot Saved", f"Saved to:\n{data}")
                else:
                    self._set_global_status("Screenshot failed")
                    messagebox.showerror("Screenshot Error", str(data))

            self.post_ui(ui)

        self.browser_ctrl.submit_async("screenshot", {"prefix": "browser_page"}, cb)

    def _on_run_form_automation(self) -> None:
        label = self.form_dropdown_var.get()
        opt_map = dict(FORM_DROPDOWN_OPTIONS)
        opt_val = opt_map.get(label, "2")

        self.btn_run_form.configure(state="disabled")
        self.form_progress_var.set("Starting automated form workflow...")
        self._set_global_status("Running Playwright form automation...", busy=True)

        def on_progress(step_msg: str) -> None:
            self.post_ui(lambda: self.form_progress_var.set(step_msg))

        def cb(ok: bool, data: Any) -> None:
            def ui() -> None:
                self.btn_run_form.configure(state="normal")
                if ok:
                    self.browser_status_var.set("Browser Status: Running")
                    self.form_progress_var.set("Form automation completed successfully!")
                    self.form_result_text.delete("1.0", tk.END)
                    self.form_result_text.insert(
                        "1.0",
                        (
                            f"Result URL:           {data.url}\n"
                            f"Submitted Text:       {data.submitted_text}\n"
                            f"Selected Option:      {data.selected_option}\n"
                            f"Confirmation Heading: {data.confirmation_heading}\n"
                            f"Confirmation Text:    {data.confirmation_message}\n"
                            f"Screenshot Saved:     {data.screenshot_path}\n"
                        ),
                    )
                    self._set_global_status("Form automation completed")
                    self._refresh_home_dashboard()
                else:
                    self.form_progress_var.set(f"Error: {data}")
                    self._set_global_status("Form automation failed")
                    messagebox.showerror("Form Automation Error", str(data))

            self.post_ui(ui)

        self.browser_ctrl.submit_async(
            "run_form",
            {
                "url": self.form_url_var.get(),
                "text": self.form_text_var.get(),
                "dummy_password": self.form_password_var.get(),
                "option_value": opt_val,
                "option_label": label,
                "headless": self.setting_headless_var.get(),
                "progress_cb": on_progress,
            },
            cb,
        )

    # ------------------------------------------------------------------
    # Page 5: Website Change Monitoring (Task 08)
    # ------------------------------------------------------------------
    def _build_monitor_page(self, parent: tk.Frame) -> None:
        ctrl = self._create_card(parent, title="Website Change Monitor (Task 08)", pad=12)
        ctrl.pack(fill="x", pady=(0, 10))

        row1 = tk.Frame(ctrl, bg=CARD_BG)
        row1.pack(fill="x", pady=(0, 8))
        tk.Label(row1, text="URL / Local File:", bg=CARD_BG, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 8))
        self.mon_url_var = tk.StringVar(value=str(SAMPLE_MONITOR_HTML))
        ttk.Entry(row1, textvariable=self.mon_url_var).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(
            row1,
            text="Use Local Sample HTML",
            style="Secondary.TButton",
            command=lambda: self.mon_url_var.set(str(SAMPLE_MONITOR_HTML)),
        ).pack(side="left")

        row2 = tk.Frame(ctrl, bg=CARD_BG)
        row2.pack(fill="x", pady=(0, 8))
        tk.Label(row2, text="CSS Selector:", bg=CARD_BG, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 8))
        self.mon_selector_var = tk.StringVar(value="#monitored-content")
        ttk.Entry(row2, textvariable=self.mon_selector_var, width=26).pack(side="left", padx=(0, 12))

        tk.Label(row2, text="Interval (sec):", bg=CARD_BG, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 6))
        self.mon_interval_var = tk.StringVar(value="10")
        ttk.Entry(row2, textvariable=self.mon_interval_var, width=8).pack(side="left", padx=(0, 12))

        ttk.Button(row2, text="Check Now", style="Secondary.TButton", command=self._on_monitor_check_now).pack(side="left", padx=(0, 6))
        self.btn_start_mon = ttk.Button(
            row2, text="Start Monitoring", style="Primary.TButton", command=self._on_start_monitoring
        )
        self.btn_start_mon.pack(side="left", padx=(0, 6))
        self.btn_stop_mon = ttk.Button(
            row2, text="Stop Monitoring", style="Danger.TButton", command=self._on_stop_monitoring, state="disabled"
        )
        self.btn_stop_mon.pack(side="left")

        status_row = tk.Frame(ctrl, bg=CARD_BG)
        status_row.pack(fill="x")
        self.mon_status_var = tk.StringVar(value="STATUS: IDLE")
        self.mon_status_badge = tk.Label(
            status_row,
            textvariable=self.mon_status_var,
            bg="#e2e8f0",
            fg=TEXT_PRIMARY,
            font=("Segoe UI", 10, "bold"),
            padx=12,
            pady=5,
        )
        self.mon_status_badge.pack(side="left")
        tk.Label(
            status_row,
            text="History persisted to output/monitor_history.json (min 10s interval for remote URLs)",
            bg=CARD_BG,
            fg=TEXT_MUTED,
            font=("Segoe UI", 9),
        ).pack(side="right")

        hist_card = self._create_card(parent, title="Monitoring History", pad=10)
        hist_card.pack(fill="both", expand=True)
        wrap = tk.Frame(hist_card, bg=CARD_BG)
        wrap.pack(fill="both", expand=True)
        wrap.grid_rowconfigure(0, weight=1)
        wrap.grid_columnconfigure(0, weight=1)

        self.mon_tree = ttk.Treeview(
            wrap,
            columns=("Timestamp", "Status", "Selector", "URL", "Preview"),
            show="headings",
        )
        for col, width in (
            ("Timestamp", 150),
            ("Status", 170),
            ("Selector", 140),
            ("URL", 260),
            ("Preview", 360),
        ):
            self.mon_tree.heading(col, text=col)
            self.mon_tree.column(col, width=width, stretch=(col == "Preview"))

        vsb = ttk.Scrollbar(wrap, orient="vertical", command=self.mon_tree.yview)
        self.mon_tree.configure(yscrollcommand=vsb.set)
        self.mon_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")

    def _apply_monitor_result(self, res: Any) -> None:
        self.mon_status_var.set(res.status)
        if res.status == "NEW CHANGE DETECTED":
            self.mon_status_badge.configure(bg="#fee2e2", fg=ACCENT_RED)
        elif res.status == "NO CHANGES":
            self.mon_status_badge.configure(bg="#dcfce7", fg=ACCENT_GREEN)
        else:
            self.mon_status_badge.configure(bg="#dbeafe", fg=ACCENT_BLUE)
        self._refresh_monitor_history_table()
        self._set_global_status(f"Monitor: {res.status}")

    def _refresh_monitor_history_table(self) -> None:
        if not hasattr(self, "mon_tree"):
            return
        self.mon_tree.delete(*self.mon_tree.get_children())
        for entry in reversed(self.monitor.get_history()[-50:]):
            self.mon_tree.insert(
                "",
                "end",
                values=(
                    entry.get("timestamp", ""),
                    entry.get("status", ""),
                    entry.get("selector", ""),
                    entry.get("url", ""),
                    entry.get("content_preview", ""),
                ),
            )

    def _on_monitor_check_now(self) -> None:
        url = self.mon_url_var.get()
        sel = self.mon_selector_var.get()
        timeout = self._get_timeout_setting()
        self._set_global_status("Checking website for changes...", busy=True)

        def worker() -> None:
            try:
                self.monitor.timeout = timeout
                res = self.monitor.check_once(url, sel)
                self.post_ui(lambda r=res: self._apply_monitor_result(r))
            except Exception as exc:
                self.post_ui(
                    lambda err=exc: (
                        self._set_global_status("Monitor error"),
                        messagebox.showerror("Monitor Error", str(err)),
                    )
                )

        threading.Thread(target=worker, daemon=True).start()

    def _on_start_monitoring(self) -> None:
        try:
            interval = int(self.mon_interval_var.get())
        except ValueError:
            messagebox.showerror("Invalid Interval", "Interval must be a whole number of seconds.")
            return

        url = self.mon_url_var.get()
        sel = self.mon_selector_var.get()
        try:
            self.monitor.timeout = self._get_timeout_setting()
            effective = self.monitor.start_monitoring(
                url,
                sel,
                interval,
                on_result=lambda res: self.post_ui(lambda r=res: self._apply_monitor_result(r)),
                on_error=lambda exc: self.post_ui(
                    lambda e=exc: (
                        self.mon_status_var.set(f"ERROR: {e}"),
                        self.mon_status_badge.configure(bg="#fee2e2", fg=ACCENT_RED),
                    )
                ),
            )
            self.mon_interval_var.set(str(effective))
            self.btn_start_mon.configure(state="disabled")
            self.btn_stop_mon.configure(state="normal")
            self._set_global_status(f"Monitoring active every {effective}s")
        except Exception as exc:
            messagebox.showerror("Monitor Error", str(exc))

    def _on_stop_monitoring(self) -> None:
        self.monitor.stop_monitoring()
        self.btn_start_mon.configure(state="normal")
        self.btn_stop_mon.configure(state="disabled")
        self.mon_status_var.set("MONITORING STOPPED")
        self.mon_status_badge.configure(bg="#e2e8f0", fg=TEXT_PRIMARY)
        self._set_global_status("Monitoring stopped")

    # ------------------------------------------------------------------
    # Page 6: Task Scheduler (Task 09)
    # ------------------------------------------------------------------
    def _register_scheduled_tasks(self) -> None:
        def task_scrape_single() -> str:
            url = self._cached_default_url or DEFAULT_SCRAPE_URL
            self.scraper.timeout = self._cached_timeout
            recs = self.scraper.scrape_single_page(url)

            def sync_ui() -> None:
                self.scraped_records = recs
                self._populate_quotes_tree(recs)
                self._refresh_home_dashboard()
                self._refresh_analytics()

            self.post_ui(sync_ui)
            return f"Scraped {len(recs)} quotes from {url}"

        def task_scrape_all() -> str:
            url = self._cached_default_url or DEFAULT_SCRAPE_URL
            self.scraper.timeout = self._cached_timeout
            recs, pages, _ = self.scraper.scrape_all_pages(
                start_url=url, delay_seconds=self._cached_delay
            )

            def sync_ui() -> None:
                self.scraped_records = recs
                self._populate_quotes_tree(recs)
                self._refresh_home_dashboard()
                self._refresh_analytics()

            self.post_ui(sync_ui)
            return f"Scraped {len(recs)} quotes across {pages} pages"

        def task_scrape_export_csv() -> str:
            url = self._cached_default_url or DEFAULT_SCRAPE_URL
            self.scraper.timeout = self._cached_timeout
            recs = self.scraper.scrape_single_page(url)
            out_path = export_records(recs, "csv")

            def sync_ui() -> None:
                self.scraped_records = recs
                self._populate_quotes_tree(recs)
                self._refresh_home_dashboard()
                self._refresh_analytics()

            self.post_ui(sync_ui)
            return f"Scraped {len(recs)} quotes & exported to {out_path.name}"

        def task_monitor_sample() -> str:
            res = self.monitor.check_once(str(SAMPLE_MONITOR_HTML), "#monitored-content")
            self.post_ui(lambda r=res: self._apply_monitor_result(r))
            return f"Sample monitor status: {res.status}"

        self.scheduler.register_task("Scrape Quotes (Single Page)", task_scrape_single)
        self.scheduler.register_task("Scrape All Quotes (Pagination)", task_scrape_all)
        self.scheduler.register_task("Scrape Quotes & Auto-Export CSV", task_scrape_export_csv)
        self.scheduler.register_task("Run Local Website Monitor Check", task_monitor_sample)

    def _build_scheduler_page(self, parent: tk.Frame) -> None:
        ctrl = self._create_card(parent, title="Task Scheduler Configuration (Task 09)", pad=12)
        ctrl.pack(fill="x", pady=(0, 10))

        row1 = tk.Frame(ctrl, bg=CARD_BG)
        row1.pack(fill="x", pady=(0, 8))
        tk.Label(row1, text="Select Task:", bg=CARD_BG, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 8))
        task_names = self.scheduler.available_tasks()
        self.sched_task_var = tk.StringVar(value=task_names[0] if task_names else "")
        ttk.Combobox(
            row1, textvariable=self.sched_task_var, values=task_names, state="readonly", width=34
        ).pack(side="left", padx=(0, 14))

        tk.Label(row1, text="Interval (minutes):", bg=CARD_BG, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 6))
        self.sched_interval_var = tk.StringVar(value="1")
        ttk.Entry(row1, textvariable=self.sched_interval_var, width=8).pack(side="left", padx=(0, 10))

        self.sched_run_now_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(row1, text="Run immediately", variable=self.sched_run_now_var).pack(side="left", padx=(0, 10))

        self.btn_start_sched = ttk.Button(
            row1, text="Start Scheduler", style="Primary.TButton", command=self._on_start_scheduler
        )
        self.btn_start_sched.pack(side="left", padx=(0, 6))
        self.btn_stop_sched = ttk.Button(
            row1, text="Stop Scheduler", style="Danger.TButton", command=self._on_stop_scheduler, state="disabled"
        )
        self.btn_stop_sched.pack(side="left")

        info_row = tk.Frame(ctrl, bg=CARD_BG)
        info_row.pack(fill="x")
        self.sched_status_var = tk.StringVar(value="Scheduler Status: Stopped")
        self.sched_latest_var = tk.StringVar(value="Latest Execution: Never")
        tk.Label(info_row, textvariable=self.sched_status_var, bg="#e2e8f0", font=("Segoe UI", 9, "bold"), padx=10, pady=4).pack(side="left", padx=(0, 10))
        tk.Label(info_row, textvariable=self.sched_latest_var, bg="#f8fafc", fg=ACCENT_BLUE, font=("Segoe UI", 9, "bold"), padx=10, pady=4).pack(side="left")
        tk.Label(info_row, text=f"Logs directory: {LOGS_DIR}", bg=CARD_BG, fg=TEXT_MUTED, font=("Segoe UI", 9)).pack(side="right")

        hist_card = self._create_card(parent, title="Scheduler Execution History", pad=10)
        hist_card.pack(fill="both", expand=True)
        wrap = tk.Frame(hist_card, bg=CARD_BG)
        wrap.pack(fill="both", expand=True)
        wrap.grid_rowconfigure(0, weight=1)
        wrap.grid_columnconfigure(0, weight=1)

        self.sched_tree = ttk.Treeview(
            wrap, columns=("Timestamp", "Task", "Status", "Details"), show="headings"
        )
        for col, width in (("Timestamp", 160), ("Task", 240), ("Status", 100), ("Details", 520)):
            self.sched_tree.heading(col, text=col)
            self.sched_tree.column(col, width=width, stretch=(col == "Details"))

        vsb = ttk.Scrollbar(wrap, orient="vertical", command=self.sched_tree.yview)
        self.sched_tree.configure(yscrollcommand=vsb.set)
        self.sched_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")

    def _on_start_scheduler(self) -> None:
        try:
            interval_min = float(self.sched_interval_var.get())
            if interval_min <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid Interval", "Interval in minutes must be greater than 0.")
            return

        task_name = self.sched_task_var.get()

        def on_exec(record: Any) -> None:
            def ui() -> None:
                self.sched_latest_var.set(f"Latest Execution: {record.timestamp}")
                self.sched_tree.insert(
                    "",
                    0,
                    values=(record.timestamp, record.task_name, record.status, record.details),
                )
                self._refresh_home_dashboard()

            self.post_ui(ui)

        try:
            self.scheduler.start(
                task_name=task_name,
                interval_minutes=interval_min,
                run_immediately=self.sched_run_now_var.get(),
                on_execution=on_exec,
            )
            self.btn_start_sched.configure(state="disabled")
            self.btn_stop_sched.configure(state="normal")
            self.sched_status_var.set(f"Scheduler Status: Running ({interval_min:g} min)")
            self._set_global_status(f"Scheduler running: {task_name}")
            self._refresh_home_dashboard()
        except Exception as exc:
            messagebox.showerror("Scheduler Error", str(exc))

    def _on_stop_scheduler(self) -> None:
        self.scheduler.stop()
        self.btn_start_sched.configure(state="normal")
        self.btn_stop_sched.configure(state="disabled")
        self.sched_status_var.set("Scheduler Status: Stopped")
        self._set_global_status("Scheduler stopped")
        self._refresh_home_dashboard()

    # ------------------------------------------------------------------
    # Page 7: Groq AI Analysis (Task 10)
    # ------------------------------------------------------------------
    def _build_ai_page(self, parent: tk.Frame) -> None:
        ctrl = self._create_card(parent, title="Groq AI Dataset Analyzer (Task 10)", pad=12)
        ctrl.pack(fill="x", pady=(0, 10))

        top = tk.Frame(ctrl, bg=CARD_BG)
        top.pack(fill="x", pady=(0, 8))
        tk.Label(top, text="Groq Model:", bg=CARD_BG, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 8))
        ttk.Combobox(
            top,
            textvariable=self.setting_groq_model_var,
            values=DEFAULT_GROQ_MODELS,
            width=28,
        ).pack(side="left", padx=(0, 12))

        self.btn_analyze_ai = ttk.Button(
            top, text="Analyze Scraped Data", style="Primary.TButton", command=self._on_analyze_ai
        )
        self.btn_analyze_ai.pack(side="left", padx=(0, 10))

        self.ai_loading_var = tk.StringVar(value="Idle")
        tk.Label(top, textvariable=self.ai_loading_var, bg=CARD_BG, fg=ACCENT_BLUE, font=("Segoe UI", 9, "bold")).pack(side="left")

        self.ai_key_status_var = tk.StringVar(value=self.ai_analyzer.get_key_status_text())
        tk.Label(
            top,
            textvariable=self.ai_key_status_var,
            bg="#f8fafc",
            fg=TEXT_MUTED,
            font=("Segoe UI", 8, "bold"),
            padx=8,
            pady=4,
        ).pack(side="right")

        ask_row = tk.Frame(ctrl, bg=CARD_BG)
        ask_row.pack(fill="x")
        tk.Label(ask_row, text="Ask AI:", bg=CARD_BG, font=("Segoe UI", 10, "bold")).pack(side="left", padx=(0, 8))
        self.ai_question_var = tk.StringVar()
        ask_entry = ttk.Entry(ask_row, textvariable=self.ai_question_var)
        ask_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ask_entry.bind("<Return>", lambda _e: self._on_ask_ai())
        self.btn_ask_ai = ttk.Button(
            ask_row, text="Send Question", style="Success.TButton", command=self._on_ask_ai
        )
        self.btn_ask_ai.pack(side="left")

        out_card = self._create_card(parent, title="AI Analysis & Responses", pad=12)
        out_card.pack(fill="both", expand=True)
        self.ai_output_area = scrolledtext.ScrolledText(
            out_card, font=("Segoe UI", 10), bg="#f8fafc", wrap="word"
        )
        self.ai_output_area.pack(fill="both", expand=True)

    def _set_ai_busy(self, busy: bool, label: str = "Idle") -> None:
        state = "disabled" if busy else "normal"
        self.btn_analyze_ai.configure(state=state)
        self.btn_ask_ai.configure(state=state)
        self.ai_loading_var.set(label)
        self._set_global_status(label if busy else "Ready", busy=busy)

    def _on_analyze_ai(self) -> None:
        records = list(self.scraped_records)
        model = self.setting_groq_model_var.get()
        self._set_ai_busy(True, "Analyzing dataset with Groq AI...")

        def worker() -> None:
            try:
                answer = self.ai_analyzer.analyze_scraped_data(records, model=model)

                def apply() -> None:
                    self.ai_output_area.delete("1.0", tk.END)
                    self.ai_output_area.insert("1.0", answer)
                    self._set_ai_busy(False)
                    self._set_global_status("Groq AI analysis complete")

                self.post_ui(apply)
            except Exception as exc:
                self.post_ui(
                    lambda err=exc: (
                        self._set_ai_busy(False),
                        messagebox.showerror("Groq AI Error", str(err)),
                    )
                )

        threading.Thread(target=worker, daemon=True).start()

    def _on_ask_ai(self) -> None:
        question = self.ai_question_var.get()
        records = list(self.scraped_records)
        model = self.setting_groq_model_var.get()
        self._set_ai_busy(True, "Querying Groq AI...")

        def worker() -> None:
            try:
                answer = self.ai_analyzer.ask_ai(question, records, model=model)

                def apply() -> None:
                    self.ai_output_area.delete("1.0", tk.END)
                    self.ai_output_area.insert(
                        "1.0", f"Question: {question}\n\n{answer}"
                    )
                    self._set_ai_busy(False)
                    self._set_global_status("AI response ready")

                self.post_ui(apply)
            except Exception as exc:
                self.post_ui(
                    lambda err=exc: (
                        self._set_ai_busy(False),
                        messagebox.showerror("Groq AI Error", str(err)),
                    )
                )

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------------
    # Page 8: Data Analytics Dashboard (Task 11)
    # ------------------------------------------------------------------
    def _build_analytics_page(self, parent: tk.Frame) -> None:
        top_bar = self._create_card(parent, pad=12)
        top_bar.pack(fill="x", pady=(0, 10))

        self.an_total_var = tk.StringVar(value="Total Scraped Records: 0")
        self.an_authors_var = tk.StringVar(value="Unique Authors: 0")
        self.an_top_tag_var = tk.StringVar(value="Most Common Tag: N/A")

        for var, col in (
            (self.an_total_var, ACCENT_BLUE),
            (self.an_authors_var, ACCENT_TEAL),
            (self.an_top_tag_var, ACCENT_GREEN),
        ):
            tk.Label(
                top_bar,
                textvariable=var,
                bg="#f8fafc",
                fg=col,
                font=("Segoe UI", 10, "bold"),
                padx=12,
                pady=6,
            ).pack(side="left", padx=(0, 10))

        ttk.Button(
            top_bar,
            text="Refresh Analytics",
            style="Primary.TButton",
            command=self._refresh_analytics,
        ).pack(side="right")

        self.analytics_chart_card = self._create_card(
            parent, title="Tag & Author Distribution (Pandas + Matplotlib)", pad=10
        )
        self.analytics_chart_card.pack(fill="both", expand=True)

    def _refresh_analytics(self) -> None:
        if not hasattr(self, "analytics_chart_card"):
            return
        summary = compute_analytics(self.scraped_records)
        self.an_total_var.set(f"Total Scraped Records: {summary.total_records}")
        self.an_authors_var.set(f"Unique Authors: {summary.unique_authors}")
        self.an_top_tag_var.set(f"Most Common Tag: {summary.most_common_tag}")

        fig = build_analytics_figure(summary)
        if self.analytics_canvas is not None:
            self.analytics_canvas.get_tk_widget().destroy()
            self.analytics_canvas = None

        self.analytics_canvas = FigureCanvasTkAgg(fig, master=self.analytics_chart_card)
        self.analytics_canvas.draw()
        self.analytics_canvas.get_tk_widget().pack(fill="both", expand=True)

    # ------------------------------------------------------------------
    # Page 9: Activity Logs (Task 12)
    # ------------------------------------------------------------------
    def _build_logs_page(self, parent: tk.Frame) -> None:
        ctrl = self._create_card(parent, title="Application Activity Logs", pad=12)
        ctrl.pack(fill="both", expand=True)

        bar = tk.Frame(ctrl, bg=CARD_BG)
        bar.pack(fill="x", pady=(0, 8))
        tk.Label(bar, text=f"Log Files: {LOGS_DIR}", bg=CARD_BG, fg=TEXT_MUTED, font=("Segoe UI", 9)).pack(side="left")
        ttk.Button(
            bar, text="Clear Display", style="Secondary.TButton", command=self._clear_logs_view
        ).pack(side="right")

        self.activity_logs_text = scrolledtext.ScrolledText(
            ctrl,
            font=("Consolas", 9),
            bg="#0f172a",
            fg="#e2e8f0",
            relief="flat",
            state="disabled",
        )
        self.activity_logs_text.pack(fill="both", expand=True)

    def _append_logs_to_views(self, lines: list[str]) -> None:
        chunk = "\n".join(lines) + "\n"
        for widget_name in ("activity_logs_text", "home_logs_text"):
            widget = getattr(self, widget_name, None)
            if widget is not None:
                widget.configure(state="normal")
                widget.insert(tk.END, chunk)
                widget.see(tk.END)
                widget.configure(state="disabled")

    def _clear_logs_view(self) -> None:
        for widget_name in ("activity_logs_text", "home_logs_text"):
            widget = getattr(self, widget_name, None)
            if widget is not None:
                widget.configure(state="normal")
                widget.delete("1.0", tk.END)
                widget.configure(state="disabled")

    # ------------------------------------------------------------------
    # Page 10: Application Settings (Task 12)
    # ------------------------------------------------------------------
    def _build_settings_page(self, parent: tk.Frame) -> None:
        card = self._create_card(parent, title="Studio Preferences & Environment", pad=16)
        card.pack(fill="x", pady=(0, 12))

        form_frame = tk.Frame(card, bg=CARD_BG)
        form_frame.pack(fill="x")
        form_frame.grid_columnconfigure(1, weight=1)

        rows = [
            ("Default Target URL:", self.setting_default_url_var),
            ("Pagination Delay (seconds):", self.setting_delay_var),
            ("HTTP Request Timeout (seconds):", self.setting_timeout_var),
            ("Default Groq Model:", self.setting_groq_model_var),
        ]
        for idx, (label, var) in enumerate(rows):
            tk.Label(form_frame, text=label, bg=CARD_BG, font=("Segoe UI", 10, "bold")).grid(
                row=idx, column=0, sticky="w", pady=6, padx=(0, 14)
            )
            ttk.Entry(form_frame, textvariable=var).grid(row=idx, column=1, sticky="ew", pady=6)

        ttk.Checkbutton(
            form_frame,
            text="Run Playwright Chromium in Headless Mode by default",
            variable=self.setting_headless_var,
        ).grid(row=len(rows), column=0, columnspan=2, sticky="w", pady=(8, 4))

        env_card = self._create_card(parent, title="Security & Environment Status", pad=16)
        env_card.pack(fill="x")
        tk.Label(
            env_card,
            text=(
                f"• .env Security: {self.ai_analyzer.get_key_status_text()}\n"
                f"• Screenshots Folder: {SCREENSHOTS_DIR}\n"
                f"• Output Exports Folder: {OUTPUT_DIR}\n"
                f"• Logs Folder: {LOGS_DIR}\n\n"
                f"{CHROMIUM_INSTALL_INSTRUCTIONS}"
            ),
            bg=CARD_BG,
            fg=TEXT_MUTED,
            font=("Segoe UI", 9),
            justify="left",
            anchor="w",
        ).pack(fill="x")

    # ------------------------------------------------------------------
    # Helpers & Shutdown
    # ------------------------------------------------------------------
    def _sync_cached_settings(self) -> None:
        self._cached_default_url = (
            self.setting_default_url_var.get().strip() or DEFAULT_SCRAPE_URL
        )
        self._cached_delay = self._get_delay_setting()
        self._cached_timeout = self._get_timeout_setting()

    def _get_timeout_setting(self) -> int:
        try:
            return max(3, int(self.setting_timeout_var.get()))
        except ValueError:
            return 15

    def _get_delay_setting(self) -> float:
        try:
            return max(0.0, float(self.setting_delay_var.get()))
        except ValueError:
            return 0.35

    def _on_close(self) -> None:
        self.scrape_stop_event.set()
        self.monitor.stop_monitoring()
        self.scheduler.stop()
        self.browser_ctrl.shutdown()
        self.logger.info("Web Scraping & AI Automation Studio closed cleanly.")
        self.root.destroy()


def main() -> None:
    """Launch Web Scraping & AI Automation Studio."""
    root = tk.Tk()
    WebScrapingStudioApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
