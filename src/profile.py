# ══════════════════════════════════════════════════════════════════════════════
#  CANDIDATE PROFILE — Valentyna Lysenok
#  This is the active profile used by the agent.
#  See profile.example.py if you want to adapt this for a different candidate.
# ══════════════════════════════════════════════════════════════════════════════

CANDIDATE_PROFILE = """
Name: Valentyna Lysenok
Title: Senior Python Backend Engineer
Experience: 5.5+ years Python, 3.5 years Salesforce

Stack:
  Languages:   Python 3.12+
  Frameworks:  FastAPI, Flask, Django, Pydantic, SQLAlchemy
  Databases:   PostgreSQL, Redis, MongoDB
  Cloud/Infra: AWS (Lambda, S3, EMR, CloudWatch), Azure Sentinel/Logic Apps,
               Docker, Kubernetes, Jenkins, CircleCI
  Other:       Kafka, Celery, RabbitMQ, pytest

Domains preferred: Healthtech, Edtech, E-commerce
Domains to avoid:  Adult, Blockchain, Crypto

Seniority: Senior / Lead
Location:  Kyiv, Ukraine — remote only
"""

# ── Scoring prompt ────────────────────────────────────────────────────────────
# {candidate_profile} and {jobs_text} are filled in automatically at runtime.
SCORING_PROMPT = """You are a job-matching assistant. Below is the candidate's resume profile.
Find the most relevant job opportunities based on their skills, experience, and seniority.

CANDIDATE PROFILE:
{candidate_profile}

FOCUS:
- Worldwide remote roles (primary focus)
- Optionally include roles in Kyiv / Ukraine if relevant
- All jobs below were posted within the last 24 hours from multiple sources (LinkedIn, Google Jobs, DOU)

YOUR TASK:
For each job listed below, evaluate fit across:
  1. Responsibilities match — do the day-to-day duties align with the candidate's experience?
  2. Skills match — does the required tech stack overlap with the candidate's stack?
  3. Seniority match — is the level (Senior / Lead) consistent?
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
[{{"job_index": 1, "score": 8, "reason": "FastAPI + AWS + healthtech, Senior level, fully remote"}}, ...]

Include ALL jobs in the array even if score < 7 (so they can be filtered correctly)."""
