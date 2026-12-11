# Web Scraping & AI Automation Studio

A modular Python desktop application built with **Tkinter / ttk**, **Requests**, **BeautifulSoup**, **Pandas**, **openpyxl**, **Playwright (Chromium)**, **Matplotlib**, **schedule**, and the **Groq Python SDK**.

## Features Implemented (Tasks 01–12)

1. **Task 01 – Basic Web Fetching:** Fetch any URL via `requests` in a background thread, inspect HTTP status code, `<title>`, and the first 1,000 characters of HTML with thread-safe `after()` / queue updates.
2. **Task 02 – BeautifulSoup Quote Extraction:** Extract quotes, authors, and tags into structured dictionaries and display them in a scrollable `ttk.Treeview` (`Quote`, `Author`, `Tags`) with record counters and loading indicators.
3. **Task 03 – Automatic Pagination:** Crawl multi-page sites using `requests.Session()`, automatic `Next` link detection, polite delays, live page/record counters, progress bar, and thread-safe cancellation (`Stop Scraping`).
4. **Task 04 – Data Export:** Export scraped datasets via Pandas and `openpyxl` to timestamped **CSV**, **Excel (`.xlsx`)**, and **JSON** files inside `output/` using native file dialogs with empty-dataset validation.
5. **Task 05 – HTML Element Inspector (`html_inspector.py`):** Test CSS selectors (`h1`, `.quote`, `.author`, etc.) via `BeautifulSoup.select()`, displaying total matches, extracted text, and formatted HTML side by side.
6. **Task 06 – Playwright Browser Automation (`browser_automation.py`):** Control Chromium from a dedicated background worker thread — Launch/Close Browser, Open Website, Extract Page Title, and save full-page screenshots to `assets/screenshots/`.
7. **Task 07 – Automated Form Interaction:** Automate form submission on `https://www.selenium.dev/selenium/web/web-form.html` using dummy test credentials, dropdown selection, confirmation extraction, and screenshot capture.
8. **Task 08 – Website Change Monitoring (`monitor.py`):** Periodically monitor live URLs or the local `assets/sample_monitor.html` test page via CSS selectors, compare content hashes, report `NEW CHANGE DETECTED` / `NO CHANGES`, and persist history in `output/monitor_history.json`.
9. **Task 09 – Task Scheduler (`scheduler.py`):** Schedule existing scraping and monitoring tasks in minutes using `schedule`, with background execution, execution history, and Python file logging to `output/logs/`.
10. **Task 10 – Groq AI Integration (`ai_analyzer.py`):** Securely load `GROQ_API_KEY` via `python-dotenv` (without printing or modifying `.env`), batch large datasets, summarize/categorize scraped quotes, answer custom Q&A prompts, and configure Groq models.
11. **Task 11 – Data Analytics Dashboard (`analytics.py`):** Compute metrics with Pandas (total records, unique authors, most common tags) and render embedded **Top 10 Tags** and **Records by Author** Matplotlib charts via `FigureCanvasTkAgg`.
12. **Task 12 – Polished Studio UI (`main.py`):** Modern sidebar navigation, Home Dashboard, Activity Logs, Application Settings, status badges, progress indicators, and clean shutdown lifecycle.

## Project Structure

```text
WebScrapingStudio/
├── main.py                  # Main desktop application & Task 12 Studio UI
├── scraper.py               # Tasks 01–04: Fetching, BeautifulSoup, pagination, export
├── html_inspector.py        # Task 05: CSS selector inspection
├── browser_automation.py    # Tasks 06–07: Playwright Chromium & form automation
├── monitor.py               # Task 08: Website change monitoring
├── scheduler.py             # Task 09: Automated task scheduler
├── ai_analyzer.py           # Task 10: Groq AI dataset analysis & Q&A
├── analytics.py             # Task 11: Pandas & Matplotlib embedded charts
├── studio_logger.py         # Centralized thread-safe file & UI logging
├── assets/
│   ├── sample_monitor.html  # Local HTML target for change monitoring tests
│   └── screenshots/         # Playwright screenshots output
├── output/
│   ├── logs/                # Daily application & scheduler logs
│   └── monitor_history.json # Website monitoring history
├── .env.example             # Sample environment variables template
├── .gitignore
├── requirements.txt
└── README.md
```

## Installation

1. Ensure **Python 3.10+** (with built-in Tkinter) is installed.
2. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Install the Playwright Chromium browser engine:
   ```bash
   python -m playwright install chromium
   ```
4. Configure Groq AI (Task 10) by copying `.env.example` to `.env` and adding your key:
   ```env
   GROQ_API_KEY=your_actual_groq_api_key
   GROQ_MODEL=llama-3.3-70b-versatile
   ```
   *(Never commit `.env` or share your API key.)*

## Running the Application

```bash
python main.py
```
