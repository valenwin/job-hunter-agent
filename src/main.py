"""
Job Hunter Agent for Valentyna Lysenok
Apify Actor — runs daily, scrapes LinkedIn + DOU + Google Jobs,
scores jobs via Claude API, sends results to Gmail.
"""

import asyncio
import json
import re
import smtplib
import os
from datetime import datetime, timezone, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

_TEMPLATES = Path(__file__).parent.parent / "templates"

SOURCE_ICONS = {
    "LinkedIn": "💼",
    "DOU":      "🇺🇦",
}

_EMPTY_TEMPLATE = (
    "<html><body style='font-family:Arial,sans-serif;color:#333;padding:20px;'>"
    "<h2>🔍 Вакансії — {date_str}</h2>"
    "<p>На жаль, сьогодні не знайдено вакансій зі score ≥ {score_threshold}. Спробуємо завтра! 💪</p>"
    "</body></html>"
)

import httpx
from apify_client import ApifyClient
from apify import Actor

from .profile import CANDIDATE_PROFILE, SCORING_PROMPT

# ── LinkedIn search URLs (last 24h, remote) ───────────────────────────────────
LINKEDIN_URLS = [
    "https://www.linkedin.com/jobs/search/?keywords=Senior%20Python%20Backend%20Engineer&f_WT=2&f_TPR=r86400",
    "https://www.linkedin.com/jobs/search/?keywords=Senior%20Python%20Developer&location=Ukraine&f_TPR=r86400",
    "https://www.linkedin.com/jobs/search/?keywords=Lead%20Python%20Developer&location=Ukraine&f_TPR=r86400",
]

# ── DOU search URL ─────────────────────────────────────────────────────────────
DOU_URL = "https://jobs.dou.ua/vacancies/?search=Python&remote&exp=5plus"

SCORE_THRESHOLD = 7
MAX_RESULTS = 10
HOURS_CUTOFF = 24


async def scrape_linkedin(client: ApifyClient, urls: list[str]) -> list[dict]:
    """Scrape LinkedIn jobs via Apify Actor."""
    Actor.log.info("Scraping LinkedIn...")
    try:
        run = await asyncio.to_thread(
            lambda: client.actor("curious_coder/linkedin-jobs-scraper").call(
                run_input={"urls": urls, "count": 30, "scrapeCompany": False}
            )
        )
        items = list(client.dataset(run["defaultDatasetId"]).iterate_items())
        Actor.log.info(f"LinkedIn: {len(items)} jobs found")
        return items
    except Exception as e:
        Actor.log.warning(f"LinkedIn scraping failed: {e}")
        return []


async def scrape_google_jobs(client: ApifyClient, queries: list[str]) -> list[dict]:
    """Scrape Google Jobs via Apify bebity/google-jobs-scraper."""
    Actor.log.info("Scraping Google Jobs...")
    try:
        run = await asyncio.to_thread(
            lambda: client.actor("bebity/google-jobs-scraper").call(
                run_input={
                    "queries": queries,
                    "maxJobsPerQuery": 10,
                    "datePosted": "today",
                    "countryCode": "us",
                    "languageCode": "en",
                }
            )
        )
        items = list(client.dataset(run["defaultDatasetId"]).iterate_items())
        Actor.log.info(f"Google Jobs: {len(items)} jobs found")
        return items
    except Exception as e:
        Actor.log.warning(f"Google Jobs scraping failed: {e}")
        return []


async def scrape_dou() -> list[dict]:
    """Scrape DOU directly via httpx — no Apify actor needed."""
    Actor.log.info("Scraping DOU...")
    try:
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as http:
            response = await http.get(
                DOU_URL,
                headers={"User-Agent": "Mozilla/5.0 (compatible; JobHunterBot/1.0)"},
            )
        return parse_dou_html(response.text)
    except Exception as e:
        Actor.log.warning(f"DOU scraping failed: {e}")
        return []


def parse_dou_html(html: str) -> list[dict]:
    """Extract job listings from DOU HTML page."""
    jobs = []
    # Each vacancy block: <li class="l-vacancy">...</li>
    blocks = re.findall(r'<li[^>]+class="l-vacancy"[^>]*>(.*?)</li>', html, re.DOTALL)
    for block in blocks:
        title_m = re.search(r'<a[^>]+class="vt"[^>]+href="([^"]+)"[^>]*>([^<]+)</a>', block)
        company_m = re.search(r'<a[^>]+class="company"[^>]*>([^<]+)</a>', block)
        salary_m = re.search(r'<span[^>]+class="salary"[^>]*>([^<]+)</span>', block)
        if not title_m:
            continue
        url = title_m.group(1)
        if not url.startswith("http"):
            url = "https://jobs.dou.ua" + url
        jobs.append({
            "title": title_m.group(2).strip(),
            "companyName": company_m.group(1).strip() if company_m else "Unknown",
            "link": url,
            "salary": salary_m.group(1).strip() if salary_m else "",
            "location": "Ukraine (remote)",
            "postedAt": datetime.now(timezone.utc).isoformat(),
        })
    Actor.log.info(f"DOU: {len(jobs)} jobs parsed")
    return jobs


def _parse_dt(value) -> datetime | None:
    """Parse a datetime from a timestamp (ms int) or ISO string."""
    if not value:
        return None
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value / 1000, tz=timezone.utc)
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except Exception:
        return None


def normalize_jobs(
    linkedin_items: list[dict],
    google_items: list[dict],
    dou_items: list[dict],
) -> list[dict]:
    """Normalize all jobs to a common schema, deduplicating by title+company."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=HOURS_CUTOFF)
    jobs = []
    seen: set[str] = set()

    def _add(title: str, company: str, location: str, link: str,
             description: str, salary: str, source: str, posted_at: str) -> None:
        key = f"{title.lower().strip()}|{company.lower().strip()}"
        if key in seen:
            return
        seen.add(key)
        jobs.append({
            "title": title,
            "company": company,
            "location": location,
            "link": link,
            "description": description[:1500],
            "salary": salary,
            "source": source,
            "postedAt": posted_at,
        })

    for item in linkedin_items:
        dt = _parse_dt(item.get("postedAt") or item.get("postedAtTimestamp"))
        if dt and dt < cutoff:
            continue
        _add(
            title=item.get("title", ""),
            company=item.get("companyName", ""),
            location=item.get("location", ""),
            link=item.get("applyUrl") or item.get("link", ""),
            description=item.get("descriptionText", ""),
            salary=item.get("salary", ""),
            source="LinkedIn",
            posted_at=item.get("postedAt", ""),
        )

    for item in google_items:
        dt = _parse_dt(item.get("datePosted") or item.get("postedAt"))
        if dt and dt < cutoff:
            continue
        _add(
            title=item.get("title", ""),
            company=item.get("companyName", "") or item.get("company", ""),
            location=item.get("location", ""),
            link=item.get("applyLink") or item.get("link", ""),
            description=item.get("description", ""),
            salary=item.get("salary", ""),
            source="Google Jobs",
            posted_at=item.get("datePosted") or item.get("postedAt", ""),
        )

    for item in dou_items:
        _add(
            title=item.get("title", ""),
            company=item.get("companyName", ""),
            location=item.get("location", "Ukraine"),
            link=item.get("link", ""),
            description=item.get("descriptionText", ""),
            salary=item.get("salary", ""),
            source="DOU",
            posted_at=item.get("postedAt", ""),
        )

    Actor.log.info(f"Total normalized jobs: {len(jobs)}")
    return jobs


async def score_jobs(jobs: list[dict], api_key: str) -> list[dict]:
    """Score jobs using Claude API."""
    if not jobs:
        return []

    Actor.log.info(f"Scoring {len(jobs)} jobs with Claude...")

    jobs_text = "\n\n".join([
        f"JOB #{i+1}\nTitle: {j['title']}\nCompany: {j['company']}\n"
        f"Location: {j['location']}\nSalary: {j['salary']}\n"
        f"Description: {j['description'][:800]}"
        for i, j in enumerate(jobs)
    ])

    prompt = SCORING_PROMPT.format(
        candidate_profile=CANDIDATE_PROFILE,
        jobs_text=jobs_text,
    )

    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": "claude-sonnet-4-6",
                "max_tokens": 2000,
                "messages": [{"role": "user", "content": prompt}],
            },
        )
        data = response.json()

    if "error" in data:
        Actor.log.warning(f"Claude API error: {data['error']}")
        return []
    raw = data["content"][0]["text"]
    json_match = re.search(r'\[.*\]', raw, re.DOTALL)
    if not json_match:
        Actor.log.warning("Could not parse scores from Claude response")
        return []

    scores = json.loads(json_match.group(0))
    scored_jobs = []
    for s in scores:
        idx = s["job_index"] - 1
        if 0 <= idx < len(jobs) and s["score"] >= SCORE_THRESHOLD:
            job = jobs[idx].copy()
            job["score"] = s["score"]
            job["reason"] = s.get("reason", "")
            scored_jobs.append(job)

    scored_jobs.sort(key=lambda x: x["score"], reverse=True)
    result = scored_jobs[:MAX_RESULTS]
    Actor.log.info(f"Jobs with score ≥{SCORE_THRESHOLD}: {len(result)}")
    return result


def _format_posted_at(raw: str) -> str:
    """Return a human-readable date string like '19.04.2026' or 'today'."""
    if not raw:
        return "—"
    dt = _parse_dt(raw)
    if not dt:
        return raw[:10] if len(raw) >= 10 else raw
    today = datetime.now(timezone.utc).date()
    if dt.date() == today:
        return "today"
    return dt.strftime("%d.%m.%Y")


_SOURCE_COLORS: dict[str, tuple[str, str]] = {
    "LinkedIn":    ("#e8f0fe", "#1a73e8"),
    "Google Jobs": ("#e6f4ea", "#34a853"),
    "DOU":         ("#fff4e6", "#e36b00"),
}

_SCORE_COLORS: dict[int, tuple[str, str]] = {
    10: ("#d4edda", "#155724"),
    9:  ("#d4edda", "#155724"),
    8:  ("#cce5ff", "#004085"),
    7:  ("#fff3cd", "#856404"),
}


def _build_rows(jobs: list[dict], accent_color: str = "") -> str:
    rows = ""
    for j in jobs:
        score = j.get("score", 0)
        score_bg, score_tc = _SCORE_COLORS.get(score, ("#f8f9fa", "#333"))
        src_bg, src_tc = _SOURCE_COLORS.get(j.get("source", ""), ("#f8f9fa", "#333"))
        salary = f" · {j['salary']}" if j.get("salary") else ""
        posted = _format_posted_at(j.get("postedAt", ""))
        rows += (
            f"<tr>"
            f"<td style='padding:12px 16px;border-bottom:1px solid #f0f0f0;'>"
            f"<strong style='font-size:14px;'>{j['title']}</strong><br>"
            f"<span style='color:#666;font-size:12px;'>{j['company']}{salary}</span><br>"
            f"<a href='{j['link']}' style='color:#4361ee;font-size:12px;'>Apply →</a></td>"
            f"<td style='padding:12px 16px;border-bottom:1px solid #f0f0f0;font-size:12px;color:#888;white-space:nowrap;'>{posted}</td>"
            f"<td style='padding:12px 16px;border-bottom:1px solid #f0f0f0;font-size:12px;white-space:nowrap;'>"
            f"<span style='background:{src_bg};color:{src_tc};padding:3px 8px;border-radius:12px;font-weight:500;'>{j.get('source','')}</span></td>"
            f"<td style='padding:12px 16px;border-bottom:1px solid #f0f0f0;text-align:center;'>"
            f"<span style='background:{score_bg};color:{score_tc};padding:4px 10px;border-radius:20px;font-weight:bold;font-size:14px;'>{score}</span></td>"
            f"<td style='padding:12px 16px;border-bottom:1px solid #f0f0f0;font-size:12px;color:#666;'>{j.get('reason','')}</td>"
            f"</tr>"
        )
    return rows


def _load(filename: str) -> str:
    return (_TEMPLATES / filename).read_text(encoding="utf-8")


def build_email_html(jobs: list[dict], source: str, date_str: str) -> str:
    icon = SOURCE_ICONS.get(source, "📋")

    if not jobs:
        return _load("email_empty.html").format(
            header_icon=icon,
            source=source,
            date_str=date_str,
            score_threshold=SCORE_THRESHOLD,
            hours_cutoff=HOURS_CUTOFF,
        )

    template_file = "email_linkedin.html" if source == "LinkedIn" else "email_dou.html"
    return _load(template_file).format(
        date_str=date_str,
        job_count=len(jobs),
        rows=_build_rows(jobs, "#0077b5" if source == "LinkedIn" else "#e86a33"),
        score_threshold=SCORE_THRESHOLD,
        hours_cutoff=HOURS_CUTOFF,
    )


def send_email(html: str, subject: str, to_email: str,
               smtp_user: str, smtp_password: str) -> None:
    """Send email via Gmail SMTP."""
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = smtp_user
    msg["To"] = to_email
    msg.attach(MIMEText(html, "html"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(smtp_user, smtp_password)
        server.sendmail(smtp_user, to_email, msg.as_string())
    Actor.log.info(f"Email sent to {to_email}")


async def main():
    async with Actor:
        # ── Read input ────────────────────────────────────────────────────────
        inp = await Actor.get_input() or {}
        anthropic_api_key = inp.get("anthropicApiKey") or os.environ.get("ANTHROPIC_API_KEY", "")
        gmail_user = inp.get("gmailUser") or os.environ.get("GMAIL_USER", "")
        gmail_password = inp.get("gmailPassword") or os.environ.get("GMAIL_APP_PASSWORD", "")
        recipient_email = inp.get("recipientEmail", "tina.lysenok@gmail.com")
        apify_token = inp.get("apifyToken") or os.environ.get("APIFY_TOKEN", "")

        if not all([anthropic_api_key, gmail_user, gmail_password]):
            raise ValueError("Missing required inputs: anthropicApiKey, gmailUser, gmailPassword")

        client = ApifyClient(apify_token or Actor.config.token)
        date_str = datetime.now().strftime("%d.%m.%Y")

        # ── Scrape all sources concurrently ───────────────────────────────────
        linkedin_items, dou_items = await asyncio.gather(
            scrape_linkedin(client, LINKEDIN_URLS),
            scrape_dou(),
        )

        # ── Normalize & deduplicate ────────────────────────────────────────────
        all_jobs = normalize_jobs(linkedin_items, [], dou_items)

        # ── Score with Claude ─────────────────────────────────────────────────
        scored = await score_jobs(all_jobs, anthropic_api_key)

        # ── Save to dataset ───────────────────────────────────────────────────
        await Actor.push_data(scored)

        # ── Send email per source ─────────────────────────────────────────────
        for source in ("LinkedIn", "DOU"):
            source_jobs = [j for j in scored if j.get("source") == source]
            html = build_email_html(source_jobs, source, date_str)
            subject = f"🔍 {source} вакансії — {date_str} ({len(source_jobs)} знайдено)"
            send_email(html, subject, recipient_email, gmail_user, gmail_password)

        Actor.log.info("✅ Job Hunter Agent completed successfully!")


if __name__ == "__main__":
    asyncio.run(main())
