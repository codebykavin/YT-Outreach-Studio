# YT Outreach Studio

A free, local-first YouTube creator finder, lead CRM, customizable email template editor, and rate-limited SMTP campaign sender. Runs 100% on your own machine with **zero hosting costs** and **no Node.js required**.

## Features

1. **Find Creators (`01`)**: Search YouTube by keyword using **YouTube Data API v3** (fast mode) or **`yt-dlp`** (free no-key mode). Filter by subscriber count, video views, and upload recency.
2. **Manage Leads (`02`)**: SQLite-backed CRM with status tracking (`Idea`, `New`, `Queued`, `Sent`, `Replied`, `Bounced`, `Do Not Contact`), automatic deduplication, CSV import/export, and custom fields.
3. **Email Validation**: Automatic syntax check, common domain typo detection (e.g. `gmial.com` → `gmail.com` with 1-click fix), and DNS MX record verification.
4. **Write Email (`03`)**: Visual rich-text editor + raw HTML toggle, clickable `{{Placeholder}}` chips, blank-field fallbacks (`{{Creator Name | there}}`), and live inbox preview.
5. **Send Emails (`04`)**: Dry-run preview before sending, Gmail SMTP & Custom SMTP support, randomized send delays (default `30–90s`), daily send cap (`40/day`), and pause/stop controls.

---

## Requirements

- **Python 3.10 or newer** (with `pip` and `venv`)
- Internet connection (for YouTube search, DNS MX checks, and SMTP sending)
- **No Node.js / npm / database server required**

---

## How to Run

### Windows

**Option A — One-Click Launcher (Recommended)**
Double-click `start.bat`, or run in PowerShell / Command Prompt:
```powershell
.\start.bat
```

**Option B — Manual Setup**
```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

---

### macOS

**Option A — Launcher Script**
```bash
chmod +x start.sh
./start.sh
```

**Option B — Manual Setup**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

> **Note for macOS:** If `python3` is not installed, install it via [python.org](https://www.python.org/downloads/) or `brew install python`.

---

### Linux (Ubuntu / Debian / Fedora / Arch)

**Option A — Launcher Script**
```bash
chmod +x start.sh
./start.sh
```

**Option B — Manual Setup**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

> **Note for Debian/Ubuntu:** If `python3 -m venv` fails, install the venv package first:
> ```bash
> sudo apt update && sudo apt install -y python3-venv python3-pip
> ```

---

Once started, the app opens automatically in your browser at:
`http://127.0.0.1:8765` (or the next free port if `8765` is in use).

---

## Optional Configuration

### 1. YouTube Data API v3 Key (Faster Search)
- You can use **Free No-Key Mode** (`yt-dlp`) out of the box with zero setup.
- For faster searches and exact subscriber filtering, create a free key in [Google Cloud Console](https://console.cloud.google.com/) → Enable **YouTube Data API v3** → Create API Key → Paste it in **Settings**.

### 2. Gmail App Password (For Sending)
- Enable **2-Step Verification** on your Google Account.
- Go to **Google Account → Security → App passwords** and generate a 16-character password.
- Enter it in the **Send now** modal when launching a campaign (it is kept in memory only for that session and never saved to disk).

### 3. Deliverability & Spam-Safety Tips
- Keep cold outreach under **30–50 emails/day** on a standard Gmail account.
- Keep **30–90 second random delays** enabled between sends.
- Always run **Preview emails** (Dry Run) before sending and keep the opt-out footer enabled.

---

## Running Tests

```bash
# Windows
.\.venv\Scripts\python.exe -m pytest -v

# macOS / Linux
.venv/bin/python -m pytest -v
```

---

## Project Structure

```text
yt-outreach-studio/
├── app/
│   ├── main.py              # FastAPI app & static UI serving
│   ├── database.py          # SQLite schema & default settings
│   ├── models.py            # Pydantic request/response schemas
│   ├── routers/             # REST endpoints (scrape, leads, templates, campaigns, settings)
│   └── services/            # Scraper, email validator, template engine, SMTP mailer
├── static/                  # Browser UI (HTML, CSS, modular ES6 JS)
├── tests/                   # Pytest unit tests
├── run.py                   # Local server launcher
├── start.bat                # Windows launcher
├── start.sh                 # macOS / Linux launcher
└── requirements.txt
```
