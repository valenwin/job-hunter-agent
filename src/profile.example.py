# ══════════════════════════════════════════════════════════════════════════════
#  CANDIDATE PROFILE TEMPLATE
#  This file is a blank template — it is NOT used by the agent directly.
#
#  To use:
#    1. Copy this file to profile.py  (overwrite the existing one)
#    2. Fill in your own details
#    3. Done — main.py imports from profile.py automatically
# ══════════════════════════════════════════════════════════════════════════════
# ══════════════════════════════════════════════════════════════════════════════

# ── Your profile ──────────────────────────────────────────────────────────────
# Replace every line with your own details.
# The more specific you are, the better Claude can score jobs for you.
#
# Tips:
#   - List your primary tech stack (languages, frameworks, databases, cloud)
#   - Mention domains you WANT and any you want to EXCLUDE (e.g. NOT cybersecurity)
#   - State your seniority level (Junior / Mid / Senior / Lead / Staff)
#   - State your location and work preference (remote / hybrid / on-site)
CANDIDATE_PROFILE = """
Name: <Your Full Name>
Title: <Your Current / Target Job Title>
Experience: <X years in primary language/platform>

Stack:
  Languages:   <e.g. Python 3.12+, TypeScript>
  Frameworks:  <e.g. FastAPI, Django, React>
  Databases:   <e.g. PostgreSQL, Redis, MongoDB>
  Cloud/Infra: <e.g. AWS (Lambda, S3), Docker, Kubernetes>
  Other:       <e.g. Kafka, Celery, pytest, CI/CD>

Domains preferred: <e.g. Healthtech, Edtech, E-commerce>
Domains to avoid:  <e.g. Cybersecurity, Gambling, AdTech>

Seniority: <e.g. Junior, Middle, Senior / Lead>
Location:  <e.g. Kyiv, Ukraine — remote only>
"""

# ── Scoring prompt sent to Claude ─────────────────────────────────────────────
# {candidate_profile} and {jobs_text} are filled in automatically at runtime.
# Adjust the scoring criteria below to match what matters most to you.
SCORING_PROMPT = """You are a job-matching assistant. Below is the candidate's resume profile.
Find the most relevant job opportunities based on their skills, experience, and seniority.

CANDIDATE PROFILE:
{candidate_profile}

FOCUS:
- Worldwide remote roles (primary focus)
- Optionally include roles in <your city / country> if relevant
- All jobs below were posted within the last 24 hours from multiple sources (LinkedIn, Google Jobs, DOU)

YOUR TASK:
For each job listed below, evaluate fit across:
  1. Responsibilities match — do the day-to-day duties align with the candidate's experience?
  2. Skills match — does the required tech stack overlap with the candidate's stack?
  3. Seniority match — is the level consistent with the candidate's seniority?
  4. Domain fit — preferred domains get a boost; domains to avoid get penalised

SCORING RULES:
- Assign a realistic score from 1 to 10
- Be STRICT: only score ≥ 7 if it is genuinely a strong match
- Prioritise: 1) best fit, 2) most recent posting
- Max 10 results to return (highest scores only)
- Exclude any job with score < 7

JOBS TO EVALUATE:
{jobs_text}

Respond ONLY with a JSON array — no explanation, no markdown, no extra text:
[{{"job_index": 1, "score": 8, "reason": "short reason here"}}, ...]

Include ALL jobs in the array even if score < 7 (so they can be filtered correctly)."""
