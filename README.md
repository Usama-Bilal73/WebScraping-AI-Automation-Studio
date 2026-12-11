
# 🚀 Web Scraping & AI Automation Studio

**A Modular Python Desktop Application for Intelligent Web Scraping, Browser Automation, Website Monitoring, and AI-Powered Data Analysis.**

Web Scraping & AI Automation Studio is a feature-rich desktop application developed using Python. It combines multiple web scraping, browser automation, data processing, monitoring, scheduling, and AI-powered analysis capabilities in one user-friendly desktop interface.

---

## 📌 Project Overview

| Information | Details |
|---|---|
| Project Name | Web Scraping & AI Automation Studio |
| Project Type | Python Desktop Application |
| Programming Language | Python 3.10+ |
| GUI Framework | Tkinter / ttk |
| Web Scraping | Requests, BeautifulSoup |
| Browser Automation | Playwright |
| Data Processing | Pandas, openpyxl |
| Data Visualization | Matplotlib |
| AI Integration | Groq Python SDK |
| Task Scheduling | Schedule |
| Configuration | Python-dotenv |

---

## ✨ Features Implemented (Tasks 01–12)

### 🌐 Task 01 – Basic Web Fetching
- Fetch website content using the Requests library.
- Display HTTP status codes and webpage titles.
- Preview the first 1,000 characters of HTML.
- Execute requests in background threads.
- Use thread-safe queue and `after()` updates.

### 🔎 Task 02 – BeautifulSoup Quote Extraction
- Extract quotes, authors, and tags.
- Convert extracted information into structured dictionaries.
- Display records in a scrollable `ttk.Treeview`.
- Show record counters and loading indicators.

### 📄 Task 03 – Automatic Pagination
- Crawl multi-page websites automatically.
- Detect and follow Next Page links.
- Use `requests.Session()` for efficient requests.
- Include polite request delays.
- Display live page and record counters.
- Provide progress indicators and scraping cancellation.

### 📁 Task 04 – Data Export
Export scraped datasets into:
- CSV (.csv)
- Excel (.xlsx)
- JSON (.json)

Additional features:
- Timestamp-based filenames.
- Automatic output directory management.
- Native file dialogs.
- Empty dataset validation.

### 🧩 Task 05 – HTML Element Inspector
- Inspect webpage elements using CSS selectors.
- Test selectors such as `h1`, `.quote`, and `.author`.
- Display total matching elements.
- Extract selected element text.
- View formatted HTML output.

### 🌍 Task 06 – Playwright Browser Automation
- Launch and close Chromium.
- Open websites automatically.
- Extract webpage titles.
- Capture full-page screenshots.
- Execute browser operations in background threads.

### 📝 Task 07 – Automated Form Interaction
Automate form submission using Playwright.

Features:
- Open a demonstration form.
- Enter dummy test credentials.
- Select dropdown options.
- Submit the form automatically.
- Extract confirmation messages.
- Capture screenshots.

Test Website: https://www.selenium.dev/selenium/web/web-form.html

### 🔔 Task 08 – Website Change Monitoring
- Monitor live website URLs.
- Monitor local HTML test pages.
- Select webpage elements using CSS selectors.
- Compare content using hashes.
- Detect new website changes.
- Display `NEW CHANGE DETECTED` or `NO CHANGES`.
- Store monitoring history in JSON format.

### ⏰ Task 09 – Task Scheduler
- Schedule scraping and monitoring tasks.
- Configure recurring tasks using minute-based intervals.
- Execute scheduled operations in background threads.
- Maintain task execution history.
- Generate application and scheduler logs.

### 🧠 Task 10 – Groq AI Integration
- Integrate the Groq Python SDK.
- Securely load API keys using `python-dotenv`.
- Summarize scraped datasets.
- Categorize extracted quotes.
- Process large datasets in batches.
- Answer custom questions using AI prompts.
- Configure supported Groq models.

### 📊 Task 11 – Data Analytics Dashboard
- Calculate total extracted records.
- Identify unique authors.
- Find the most common tags.
- Generate Top 10 Tags charts.
- Generate Records by Author charts.
- Display Matplotlib visualizations inside Tkinter.

### 🎨 Task 12 – Professional Desktop Interface
The application provides a centralized interface with:

- Home Dashboard
- Website Scraper
- HTML Inspector
- Browser Automation
- Website Change Monitor
- Task Scheduler
- Groq AI Analyzer
- Data Analytics
- Application Settings
- Activity Logs

Additional interface features include sidebar navigation, status indicators, progress updates, and clean application shutdown.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application development |
| Tkinter / ttk | Desktop graphical interface |
| Requests | HTTP requests |
| BeautifulSoup4 | HTML parsing and extraction |
| Pandas | Data processing and analysis |
| openpyxl | Excel file generation |
| Playwright | Browser automation |
| Chromium | Browser engine |
| Matplotlib | Data visualization |
| Schedule | Task scheduling |
| Groq Python SDK | AI-powered analysis |
| python-dotenv | Environment variable management |

---

## 📂 Project Structure

```text
WebScrapingStudio/
│
├── main.py
├── scraper.py
├── html_inspector.py
├── browser_automation.py
├── monitor.py
├── scheduler.py
├── ai_analyzer.py
├── analytics.py
├── studio_logger.py
│
├── assets/
│   ├── sample_monitor.html
│   └── screenshots/
│
├── output/
│   ├── logs/
│   └── monitor_history.json
│
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

### Main Modules

| File | Description |
|---|---|
| `main.py` | Main desktop application and navigation |
| `scraper.py` | Web fetching, scraping, pagination, and export |
| `html_inspector.py` | HTML element inspection |
| `browser_automation.py` | Browser and form automation |
| `monitor.py` | Website change monitoring |
| `scheduler.py` | Automated task scheduling |
| `ai_analyzer.py` | Groq AI integration |
| `analytics.py` | Data analysis and visualization |
| `studio_logger.py` | Centralized application logging |

---

## ⚙️ Installation & Setup

### Step 1 – Install Python

Install Python 3.10 or later.

Download: https://www.python.org/downloads/

Verify installation:

```bash
python --version
```

### Step 2 – Clone the Repository

```bash
git clone https://github.com/Usama-Bilal73/WebScraping-AI-Automation-Studio.git
```

Navigate to the project directory:

```bash
cd WebScraping-AI-Automation-Studio
```

### Step 3 – Create a Virtual Environment

```bash
python -m venv venv
```

Activate the environment on Windows:

```bash
venv\Scripts\activate
```

### Step 4 – Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 5 – Install Playwright Chromium

```bash
python -m playwright install chromium
```

### Step 6 – Configure Groq AI

1. Copy `.env.example`.
2. Rename the copied file to `.env`.
3. Open the `.env` file.
4. Add your valid Groq API key and supported model.

Example:

```env
GROQ_API_KEY=your_actual_groq_api_key
GROQ_MODEL=your_supported_groq_model
```

Get your API key from:

https://console.groq.com/

**Security:** Never upload your actual `.env` file or share your API key publicly.

---

## ▶️ Running the Application

After completing the installation, run:

```bash
python main.py
```

The Web Scraping & AI Automation Studio desktop application will launch.

---

## 🧪 Testing & Verification

| Module | Suggested Test |
|---|---|
| Web Scraper | Fetch a website and extract quotes |
| Pagination | Scrape multiple pages |
| Data Export | Export CSV, Excel, and JSON files |
| HTML Inspector | Test different CSS selectors |
| Browser Automation | Launch Chromium and open a website |
| Form Automation | Submit the Selenium demo form |
| Website Monitor | Modify the sample HTML and detect changes |
| Task Scheduler | Schedule a scraping task |
| Groq AI | Summarize or categorize scraped data |
| Data Analytics | Generate statistics and charts |
| Activity Logs | Review application logs |

---

## 🔐 Security & Best Practices

- Store API credentials in environment variables.
- Never commit `.env` files to GitHub.
- Use dummy credentials for demonstration forms.
- Avoid sending excessive requests to websites.
- Respect website terms of service and scraping restrictions.
- Use background threads for long-running operations.
- Keep generated datasets and logs organized.

---

## 🐛 Troubleshooting

**1. Missing Python packages**

```bash
pip install -r requirements.txt
```

**2. Playwright browser is missing**

```bash
python -m playwright install chromium
```

**3. Groq AI is not responding**

Check your API key, model configuration, internet connection, and Groq account availability.

**4. Tkinter is not available**

Make sure Python is installed with Tkinter support.

**5. Website scraping fails**

Check the URL, internet connection, HTTP response, and website access restrictions.

---

## 🎯 Project Objectives

1. Develop a centralized desktop application for web scraping and automation.
2. Extract structured information from websites efficiently.
3. Automate browser activities and form interactions.
4. Detect and track website content changes.
5. Schedule repetitive scraping and monitoring tasks.
6. Integrate AI for meaningful dataset analysis.
7. Present extracted information through charts and statistics.
8. Provide a user-friendly graphical interface.

---

## 👨‍💻 Developer

**Developer:** Usama Bilal

**Project:** Web Scraping & AI Automation Studio

**GitHub Repository:**

https://github.com/Usama-Bilal73/WebScraping-AI-Automation-Studio

---

## 📄 License

This project was developed for educational and academic purposes. Users should respect the terms of service of websites and third-party services used with this application.

---

**Web Scraping & AI Automation Studio**

*Bringing Web Scraping, Automation, Monitoring, and AI-Powered Analytics Together in One Desktop Application.*
