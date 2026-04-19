# 🔍 Job Hunter Agent

An Apify Actor that runs every morning, scrapes fresh job listings from **LinkedIn**, **Google Jobs**, and **DOU.ua**, scores them against your profile using **Claude AI**, and delivers a single email digest straight to your inbox.

---

## 📬 What You Get Every Morning

One email with up to **10 best-matching jobs** posted in the last 24 hours, including:
- Role title & company
- Salary (if available)
- Date posted
- Source (LinkedIn / Google Jobs / DOU)
- Fit score (1–10)
- Why it matches your profile
- Direct apply link

Only jobs with **score ≥ 7** are included.

---

## 🏗️ Project Structure

```
job-hunter-agent/
│
├── .actor/
│   ├── actor.json            # Actor name, version, Dockerfile reference
│   └── input_schema.json     # Input form definition for Apify Console
│
├── src/
│   ├── main.py               # All logic: scrape → score → email
│   ├── profile.py            # Your candidate profile + scoring prompt (not in git)
│   ├── profile.example.py    # Blank template — copy to profile.py to customise
│   └── email_template.html   # Email layout (edit to change the design)
│
├── .apifyignore              # Files excluded from Apify deployment
├── .dockerignore             # Files excluded from Docker build
├── .gitignore                # Files excluded from git
├── Dockerfile                # Python 3.12 Apify base image
└── requirements.txt          # Dependencies
```

---

## ⚙️ How It Works

```
Apify Scheduler (daily 09:00 Kyiv)
        │
        ▼
┌──────────────┐       ┌─────────┐
│   LinkedIn   │       │  DOU.ua │
│  (Apify      │       │ (httpx  │
│   scraper)   │       │  fetch) │
└──────┬───────┘       └────┬────┘
       │                    │
       └────────┬───────────┘
                ▼
   normalize + deduplicate
   (remote, last 24h)
                │
                ▼
       Claude API (Sonnet 4.6)
       scores each job 1–10
       against your profile
                │
                ▼
     filter score ≥ 7, top 10
                │
                ▼
       Email digest (Gmail SMTP)
```

---

## 🧰 Tech Stack

| Component | Tool |
|---|---|
| Platform | [Apify](https://apify.com) |
| LinkedIn scraping | `curious_coder/linkedin-jobs-scraper` |
| DOU scraping | `httpx` direct fetch (no actor needed) |
| AI scoring | Anthropic Claude `claude-sonnet-4-6` |
| Email sending | `smtplib` (Python stdlib) |
| Language | Python 3.12 |

> **Google Jobs** — `bebity/google-jobs-scraper` requires an Apify paid plan (Starter+).
> To enable it: upgrade your Apify plan, uncomment `scrape_google_jobs` in `src/main.py`, and add it back to the `asyncio.gather` call.

---

## 🚀 Deployment

### 1. Prerequisites

- [Apify account](https://apify.com) (free tier works)
- [Anthropic API key](https://console.anthropic.com)
- Gmail account + [App Password](https://myaccount.google.com/apppasswords)
- [Node.js](https://nodejs.org) (for Apify CLI)

### 2. Set up your profile

Copy the example profile and fill in your details:

```bash
cp src/profile.example.py src/profile.py
```

Edit `src/profile.py` — replace the `<placeholders>` with your name, stack, seniority, and preferred domains.

### 3. Deploy to Apify

```bash
npm install -g apify-cli
apify login
apify push
```

### 4. Configure input

In Apify Console → your Actor → **Input** tab, fill in:

| Field | Description |
|---|---|
| `anthropicApiKey` | Your Claude API key |
| `gmailUser` | Sender Gmail address |
| `gmailPassword` | Gmail App Password *(not your regular password)* |
| `recipientEmail` | Where to send the digest |

> ⚠️ **Gmail App Password** — generate at [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords). Enable 2FA first if you haven't already.

Click **Save input** and give it a name (e.g. `daily-run`).

### 5. Test manually

Click **Start** and watch the **Log** tab. A successful run looks like:

```
Scraping LinkedIn...
LinkedIn: 25 jobs found
Scraping Google Jobs...
Google Jobs: 18 jobs found
Scraping DOU...
DOU: 12 jobs parsed
Scoring 55 jobs with Claude...
Jobs with score ≥7: 8
Email sent to you@gmail.com
```

Check your inbox — the email should arrive within ~2 minutes.

### 6. Set up daily schedule

In Apify Console → left sidebar → **Schedules** → **+ New schedule**:

| Field | Value |
|---|---|
| Name | `job-hunter-daily` |
| Cron expression | `0 7 * * *` *(07:00 UTC = 09:00 Kyiv)* |
| Actor | `job-hunter-agent` |
| Input | select your saved `daily-run` preset |

Click **Save** → toggle the schedule **ON**.

The agent will now run automatically every morning.

---

## 🎯 Scoring Criteria

Claude scores each job 1–10 based on:

- Tech stack match (primary language + frameworks + cloud)
- Seniority match (must align with your level)
- Domain fit (preferred domains boosted; excluded domains penalised)
- Remote availability (must match your location preference)

Only jobs with **score ≥ 7** appear in the email. Maximum 10 per run.

---

## 🔧 Customisation

| What to change | Where |
|---|---|
| Your profile & scoring criteria | `src/profile.py` |
| Email layout | `src/email_template.html` |
| LinkedIn search URLs | `LINKEDIN_URLS` in `src/main.py` |
| Google Jobs queries | `GOOGLE_JOBS_QUERIES` in `src/main.py` |
| Score threshold | `SCORE_THRESHOLD` in `src/main.py` |
| Max results | `MAX_RESULTS` in `src/main.py` |
| Time window | `HOURS_CUTOFF` in `src/main.py` |

---

## 📦 Dependencies

```
apify>=1.7,<2.0   # Actor lifecycle, logging, input/output
httpx~=0.27       # Claude API calls + DOU direct fetch
```

`apify-client` is installed automatically as a dependency of `apify`.
All other modules (`smtplib`, `re`, `json`, `datetime`, `os`) are Python stdlib.

