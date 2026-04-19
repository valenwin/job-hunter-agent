"""
Unit tests for src/main.py — pure functions only (no network, no Apify).
"""
import sys
import pytest
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Make sure src/ is importable as a package
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.main import (
    _parse_dt,
    _format_posted_at,
    parse_dou_html,
    normalize_jobs,
    build_email_html,
    SCORE_THRESHOLD,
    HOURS_CUTOFF,
)


# ── _parse_dt ─────────────────────────────────────────────────────────────────

class TestParseDt:
    def test_none_returns_none(self):
        assert _parse_dt(None) is None

    def test_empty_string_returns_none(self):
        assert _parse_dt("") is None

    def test_iso_string(self):
        dt = _parse_dt("2026-04-19T10:00:00+00:00")
        assert dt == datetime(2026, 4, 19, 10, 0, 0, tzinfo=timezone.utc)

    def test_iso_string_with_z(self):
        dt = _parse_dt("2026-04-19T10:00:00Z")
        assert dt == datetime(2026, 4, 19, 10, 0, 0, tzinfo=timezone.utc)

    def test_millisecond_timestamp(self):
        ts = datetime(2026, 4, 19, 10, 0, 0, tzinfo=timezone.utc).timestamp() * 1000
        dt = _parse_dt(int(ts))
        assert dt == datetime(2026, 4, 19, 10, 0, 0, tzinfo=timezone.utc)

    def test_invalid_string_returns_none(self):
        assert _parse_dt("not-a-date") is None


# ── _format_posted_at ─────────────────────────────────────────────────────────

class TestFormatPostedAt:
    def test_empty_returns_dash(self):
        assert _format_posted_at("") == "—"

    def test_today_returns_today(self):
        now = datetime.now(timezone.utc).isoformat()
        assert _format_posted_at(now) == "today"

    def test_past_date_returns_formatted(self):
        past = "2026-01-15T10:00:00Z"
        assert _format_posted_at(past) == "15.01.2026"

    def test_invalid_string_returns_truncated(self):
        assert _format_posted_at("2026-04-19 garbage") == "2026-04-19"


# ── parse_dou_html ────────────────────────────────────────────────────────────

DOU_SAMPLE_HTML = """
<ul class="lt">
  <li class="l-vacancy">
    <a class="vt" href="/vacancies/123456/">Senior Python Developer</a>
    <a class="company" href="/company/acme/">ACME Corp</a>
    <span class="salary">$4000–6000</span>
  </li>
  <li class="l-vacancy">
    <a class="vt" href="https://jobs.dou.ua/vacancies/999/">Lead Backend Engineer</a>
    <a class="company" href="/company/globex/">Globex</a>
  </li>
  <li class="l-vacancy">
    <!-- no title link — should be skipped -->
    <a class="company" href="/company/bad/">Bad Co</a>
  </li>
</ul>
"""


class TestParseDOUHtml:
    def test_parses_job_count(self):
        jobs = parse_dou_html(DOU_SAMPLE_HTML)
        assert len(jobs) == 2

    def test_title_extracted(self):
        jobs = parse_dou_html(DOU_SAMPLE_HTML)
        assert jobs[0]["title"] == "Senior Python Developer"

    def test_company_extracted(self):
        jobs = parse_dou_html(DOU_SAMPLE_HTML)
        assert jobs[0]["companyName"] == "ACME Corp"

    def test_salary_extracted(self):
        jobs = parse_dou_html(DOU_SAMPLE_HTML)
        assert jobs[0]["salary"] == "$4000–6000"

    def test_salary_missing_is_empty(self):
        jobs = parse_dou_html(DOU_SAMPLE_HTML)
        assert jobs[1]["salary"] == ""

    def test_relative_url_prefixed(self):
        jobs = parse_dou_html(DOU_SAMPLE_HTML)
        assert jobs[0]["link"].startswith("https://jobs.dou.ua")

    def test_absolute_url_unchanged(self):
        jobs = parse_dou_html(DOU_SAMPLE_HTML)
        assert jobs[1]["link"] == "https://jobs.dou.ua/vacancies/999/"

    def test_empty_html_returns_empty_list(self):
        assert parse_dou_html("") == []

    def test_block_without_title_skipped(self):
        jobs = parse_dou_html(DOU_SAMPLE_HTML)
        companies = [j["companyName"] for j in jobs]
        assert "Bad Co" not in companies


# ── normalize_jobs ────────────────────────────────────────────────────────────

def _make_linkedin_item(**kwargs) -> dict:
    base = {
        "title": "Senior Python Dev",
        "companyName": "TestCo",
        "location": "Remote",
        "applyUrl": "https://linkedin.com/jobs/1",
        "descriptionText": "Python job",
        "salary": "$5000",
        "postedAt": datetime.now(timezone.utc).isoformat(),
    }
    base.update(kwargs)
    return base


def _make_dou_item(**kwargs) -> dict:
    base = {
        "title": "Lead Python Engineer",
        "companyName": "DOU Co",
        "link": "https://jobs.dou.ua/vacancies/1/",
        "salary": "",
        "location": "Ukraine (remote)",
        "postedAt": datetime.now(timezone.utc).isoformat(),
    }
    base.update(kwargs)
    return base


class TestNormalizeJobs:
    def test_linkedin_item_gets_source(self):
        jobs = normalize_jobs([_make_linkedin_item()], [], [])
        assert jobs[0]["source"] == "LinkedIn"

    def test_dou_item_gets_source(self):
        jobs = normalize_jobs([], [], [_make_dou_item()])
        assert jobs[0]["source"] == "DOU"

    def test_deduplication_by_title_and_company(self):
        item = _make_linkedin_item()
        jobs = normalize_jobs([item, item], [], [])
        assert len(jobs) == 1

    def test_deduplication_case_insensitive(self):
        a = _make_linkedin_item(title="Senior Python Dev", companyName="TestCo")
        b = _make_linkedin_item(title="SENIOR PYTHON DEV", companyName="TESTCO")
        jobs = normalize_jobs([a, b], [], [])
        assert len(jobs) == 1

    def test_old_linkedin_items_filtered_out(self):
        old_ts = (datetime.now(timezone.utc) - timedelta(hours=HOURS_CUTOFF + 1)).isoformat()
        item = _make_linkedin_item(postedAt=old_ts)
        jobs = normalize_jobs([item], [], [])
        assert len(jobs) == 0

    def test_recent_linkedin_items_kept(self):
        item = _make_linkedin_item()
        jobs = normalize_jobs([item], [], [])
        assert len(jobs) == 1

    def test_description_truncated_to_1500(self):
        item = _make_linkedin_item(descriptionText="x" * 2000)
        jobs = normalize_jobs([item], [], [])
        assert len(jobs[0]["description"]) == 1500

    def test_empty_inputs_return_empty(self):
        assert normalize_jobs([], [], []) == []

    def test_cross_source_deduplication(self):
        li = _make_linkedin_item(title="Python Dev", companyName="ACME")
        dou = _make_dou_item(title="Python Dev", companyName="ACME")
        jobs = normalize_jobs([li], [], [dou])
        assert len(jobs) == 1


# ── build_email_html ──────────────────────────────────────────────────────────

class TestBuildEmailHtml:
    def test_empty_jobs_returns_html(self):
        html = build_email_html([], "LinkedIn", "19.04.2026")
        assert "<html" in html

    def test_empty_jobs_mentions_score_threshold(self):
        html = build_email_html([], "LinkedIn", "19.04.2026")
        assert str(SCORE_THRESHOLD) in html

    def test_with_jobs_contains_title(self):
        jobs = [{
            "title": "Senior Python Dev",
            "company": "TestCo",
            "link": "https://example.com",
            "salary": "$5000",
            "source": "LinkedIn",
            "score": 8,
            "reason": "Great match",
            "postedAt": datetime.now(timezone.utc).isoformat(),
        }]
        html = build_email_html(jobs, "LinkedIn", "19.04.2026")
        assert "Senior Python Dev" in html
        assert "TestCo" in html

    def test_with_jobs_contains_apply_link(self):
        jobs = [{
            "title": "Dev",
            "company": "Co",
            "link": "https://apply.example.com",
            "salary": "",
            "source": "DOU",
            "score": 7,
            "reason": "",
            "postedAt": "",
        }]
        html = build_email_html(jobs, "DOU", "19.04.2026")
        assert "https://apply.example.com" in html
