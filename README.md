# BriefReady — Interactive Visual Fork

Turn messy client WhatsApp threads, emails, and call notes into a **quote-locked scope brief** and a **tap-to-confirm visual client decision link** in seconds—no login wall required.

---

## Overview

When a client sends an ambiguous request, BriefReady prevents silent scope assumptions and underquoting:

1. **Input Guard & Quote-Locked Extraction**: Enforces length bounds, masks phone numbers (including Indian `+91` mobile numbers) and email addresses before any LLM call, extracts `Confirmed`, `Unclear`, and `Missing` items, and verifies every Confirmed/Unclear quote verbatim via a deterministic **Quote Gate**.
2. **Parallel Builder Agents & Fork Engine**: Runs **Lean**, **Typical**, and **Thorough** LangGraph builders concurrently (`temperature=0`, staggered with 429 exponential backoff and automatic deterministic fallback), detects slot disagreements, and ranks the top scope forks by hours and `₹` (INR) cost swing.
3. **Interactive Visual Fork & Client Tap Link**: Hydrates live clickable mini-UI previews for Option A vs. Option B inside every fork card and generates a mobile-first `/share/<slug>` client link where clients tap choices, see totals update live in `₹`, and lock the scope.

---

## Local Setup

```bash
git clone https://github.com/Siddharth-Goutham/BriefReady.git
cd BriefReady

python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# Add your OPENROUTER_API_KEY (or PRIMARY_LLM_API_KEY) inside .env

python app.py
```

Open `http://127.0.0.1:5000` (or check `/health`).

Run the test suite:

```bash
py -m unittest discover -s tests -v
```

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `OPENROUTER_API_KEY` | Yes (or `PRIMARY_LLM_API_KEY`) | OpenRouter API key used when `PRIMARY_LLM_API_KEY` is unset (defaults to `https://openrouter.ai/api/v1` and `google/gemma-4-31b-it:free`). |
| `PRIMARY_LLM_BASE_URL` | Optional | Override primary OpenAI-compatible base URL. |
| `PRIMARY_LLM_API_KEY` | Optional | Override primary API key. |
| `PRIMARY_LLM_MODEL` | Optional | Override primary model ID. |
| `FALLBACK_LLM_BASE_URL` | Optional | Secondary OpenAI-compatible failover URL (e.g., Groq). |
| `FALLBACK_LLM_API_KEY` | Optional | Secondary provider API key for automatic failover. |
| `FALLBACK_LLM_MODEL` | Optional | Secondary provider model ID. |
| `DATABASE_URL` | Optional | Defaults locally to `sqlite:///briefready.db`. On Railway, accepts PostgreSQL (`postgresql://...`) or a mounted volume SQLite path (e.g., `sqlite:////data/briefready.db`). Also auto-detects `RAILWAY_VOLUME_MOUNT_PATH`. |
| `SECRET_KEY` | Recommended in prod | Flask session secret key. |
| `PORT` | Managed by Railway | Server listening port (defaults to `5000` locally). |

### Railway Deployment
Public URL: https://briefready-production-98d3caa0.up.railway.app

`Procfile` launches Gunicorn bound dynamically to `$PORT`:

```text
web: gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120
```

Attach a **PostgreSQL** service (sets `DATABASE_URL`) or mount a persistent **Railway Volume** (e.g., at `/data`) so shared client links and request caches persist across redeploys.

---

## 4-Step Incognito Demo Walkthrough

1. **Generate Brief**: In the main workspace, click **Sample: Cake Order** (or **Sample: Website**) and click **Generate Brief**. Review the masked PII badge (`[PHONE_REDACTED]`), verified quotes in **Quotes**, categorized gaps in **Scope Items**, and the editable plain-text **Brief Draft**.
2. **Inspect Forks**: Switch to the **Forks** tab to view the top ranked Option A vs. Option B cards with live clickable mini-UI previews, editable `Hrs`, and `₹/hr` rate calculation.
3. **Share Client Tap Link**: Click **Share Client Link** in the **Scope Brief** header (copies `/share/<slug>` to your clipboard). Open that URL in a new **Incognito** browser window—no login required.
4. **Lock Choices**: On the shared client page, tap **Option A** or **Option B** on each card (watching the live hours and `₹` total bar update), optionally add a client note, and click **Confirm & Lock Choices**. Return to the freelancer workspace: it syncs to the read-only **Choices Locked** state automatically.
