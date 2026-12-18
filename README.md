# BriefReady — Interactive Visual Fork

> **By Team ShuGo (Siddharth Goutham)**  
> Live Deployment: https://briefready-production-98d3caa0.up.railway.app

BriefReady turns messy client WhatsApp threads, emails, and call notes into a **quote-verified scope brief**, **parallel A/B scope forks with live INR (`₹`) pricing**, a **zero-login `/share/<slug>` client confirmation link**, and **client-ready PDF & WhatsApp exports**—in seconds.

---

## 1. Overview & Problem Solved

Freelancers, boutique studios, and custom-order creators regularly lose margin to **silent scope assumptions**: a client asks for *"a clean clinic website before next month"* or *"a birthday cake for ~25–30 guests"*, and neither side surfaces unspoken decisions (user logins, CMS access, live booking, payment gateways, add-on variants) until late in delivery.

BriefReady eliminates guesswork before work begins:
- **Zero-fabrication scoping:** Every confirmed claim and uncertainty is verified verbatim against the client's raw message before reaching the freelancer.
- **Visual scope pricing instead of wall-of-text quotes:** Ambiguous requirements become side-by-side **Option A vs. Option B** forks with live effort (`Hrs`) and `₹` (INR) pricing swings.
- **Frictionless client sign-off:** Clients open a public `/share/<slug>` link (no login required), tap their preferred options, watch the total update live in `₹`, and lock the agreed scope.

---

## 2. Features

### Security, Privacy & Deterministic Grounding
- **Input Guard (`services/input_guard.py`):** Enforces input bounds (`MAX_CLIENT_MESSAGE_CHARS=8000`), normalizes control characters, masks emails (`[EMAIL_REDACTED]`) and phone numbers including Indian `+91` mobile numbers (`[PHONE_REDACTED]`) before any external LLM call, and fences client text inside `<untrusted_client_message>` delimiters.
- **Quote-Locked Extraction & Deterministic Quote Gate (`services/extractor.py`, `services/quote_gate.py`):** Extracts `Confirmed`, `Unclear`, and `Missing` items validated by Pydantic (`services/schemas.py`), then verifies every `Confirmed` and `Unclear` quote verbatim against the sanitized message—automatically downgrading or rejecting unverified claims.
- **Source Highlights & Checklist Sync:** Cross-references verified quotes back to the masked source text and tracks deliverable completion (`checked_deliverables`) plus copyable client clarification questions.

### Parallel LangGraph Fork Engine & Client Tap Links
- **3 Concurrent LangGraph Builders (`services/builder_agents.py`, `services/fork_engine.py`):** Runs **Lean**, **Typical**, and **Thorough** scoping agents at `temperature=0` across 10 standardized decision slots (`services/decision_slots.py`) for `digital_web` and `product_order` domains, with staggered execution, `429` retry backoff, SQLite/memory caching (`services/scope_cache.py`), and deterministic fallback if external providers fail.
- **Live INR (`₹`) Pricing & Option Previews:** Adjusts costs dynamically by `Rate (₹/hr)` (default `₹1,000/hr`) and renders a clean **Live Option Preview** card directly beneath each Option A / Option B pair.
- **Zero-Login Client Decision Link (`/share/<slug>`):** Generates a public, mobile-first tap page (`templates/share.html`, `static/js/share.js`, `static/js/fork_previews.js`) where clients choose Option A/B, see live totals in `₹`, add an optional note, and click **Confirm & Lock Choices** (`POST /api/share/<slug>/lock`). Once locked, the freelancer workspace automatically syncs to read-only **Client Locked** state.

### Workspace Lifecycle, Auth & Plans
- **Dedicated Auth (`/login`), 1-Click Demo & Sliding Workspace Drawer:** Cookie-backed auth with **Sign In**, **Create Account** (`POST /api/auth/register`), **Auto-fill Demo Credentials** (`demo@briefready.in` / `DemoUser123`), and a 1-click **Open Demo Workspace** button starting completely fresh (`0` briefs). Includes a **Profile** modal (`GET/PUT /api/profile`, `POST /api/auth/change-password`) and a slide-out **Workspace & Clients** drawer (`+ New Client Brief`, `Manage Clients` list) tracking live brief states:
  - `Draft` → generated / edited locally
  - `Sent to Client` → `/share/<slug>` created, awaiting client lock
  - `Client Locked` → client confirmed & locked options on `/share/<slug>`
  - `Done` → marked complete (`POST /api/briefs/<brief_key>/complete`) in read-only archival mode (remains inspectable/exportable and still counts toward monthly Starter quota)
- **SaaS Plans & Monthly Quota Enforcement (`services/demo_store.py`):**
  - **Starter (`₹0/mo`):** Up to **3 briefs/month** (4th brief returns `402 QUOTA_EXCEEDED`), PII masking, Quote Gate, parallel A/B forks, and `/share/<slug>` client lock links.
  - **Pro (`₹199/mo`):** Unlimited briefs/month, multi-client history, **Branded PDF Export** (`GET /api/briefs/<id>/export/pdf` via `fpdf2`, including `Prepared by: <display_name>` when set in Profile), **WhatsApp Summary** (`GET /api/briefs/<id>/export/whatsapp` with one-click copy + `wa.me` link), and **Inline Custom Fork Editor**.
  - **Studio (`₹499/mo`):** Everything in Pro + **Domain Scoping Templates** + **Studio Company Name Branding** on exports.
- **Inline Custom Fork Editor (Pro & Studio, `PUT /api/briefs/<id>/forks`):** Default calm View Mode cards (`Include` + `Edit` in header); clicking `Edit` or `+ Add Fork` unlocks inline editing for fork titles, Option A/B labels, scope descriptions, and hours with live INR recalculation, `Delete`, and `Done` save—syncing directly to SQLite, `/share/<slug>`, and PDF/WhatsApp exports (strictly locked on `Done` / `Client Locked` briefs, `403` gated on Starter).
- **Domain Scoping Templates (Studio Only, `GET /api/templates`):** Displays **Web / App Development** (`₹1,200/hr`), **Design / Branding** (`₹1,500/hr`), **Custom Orders / Events** (`₹800/hr`), and **Consulting** (`₹2,000/hr`) in Step 1 exclusively when on `studio`. Selecting a template updates `Rate (₹/hr)`, placeholder copy, and passes `template_id` end-to-end into `/api/extract`, `/api/forks`, and `services/scope_cache.py` (with isolated cache keys per template) to shape domain-aware extraction hints, slot labels, and `product_order` pinning.
- **Studio Brand Header Popover (Studio Only, `POST /api/billing/company`):** Top-right `Studio Brand` button & popover (hidden on `starter` and `pro`) saves the agency/studio name in SQLite and renders it prominently as the issuer header/footer on PDF agreements (`<Company Name> | CLIENT SCOPE AGREEMENT`) and at the top of WhatsApp summaries (`*<Company Name> — Project Scope*`).
- **Test-Mode Billing & Plan Switching (`Pricing` Modal):** Supports Razorpay test keys (`RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` with HMAC verification) when configured, automatic simulated test checkout when unset, and instant plan switching / **Reset to Starter (`₹0`)** (`POST /api/billing/reset-plan`) preserving existing briefs so you can test and compare Starter vs. Pro vs. Studio on the same brief locally or in a demo environment.

---

## 3. System Architecture & Tech Stack

| Layer | Technology / Modules |
|---|---|
| **Backend & WSGI** | Python, Flask (`>=3.0,<4.0`), Gunicorn (`>=22.0,<24.0`), Werkzeug `ProxyFix` (`app.py`, `config.py`) |
| **AI & Agent Orchestration** | LangGraph (`>=1.0,<2.0`), OpenAI SDK (`>=1.40,<3.0`), OpenRouter + optional Groq/OpenAI-compatible failover (`services/llm_provider.py`, `services/extractor.py`, `services/builder_agents.py`) |
| **Validation & Guardrails** | Pydantic v2 (`services/schemas.py`), deterministic `InputGuard` (`services/input_guard.py`) & `QuoteGate` (`services/quote_gate.py`) |
| **Exports** | Pure-Python PDF generation with `fpdf2` (`services/export_service.py`) & formatted WhatsApp deep-links |
| **Persistence** | SQLite (local or mounted volume) / PostgreSQL adapter (`services/db_adapter.py`, `services/demo_store.py`, `services/share_store.py`, `services/scope_cache.py`) |
| **Frontend** | Vanilla HTML5, CSS3, ES6 JavaScript (`templates/login.html`, `templates/index.html`, `templates/share.html`, `static/js/app.js`, `static/js/login.js`, `static/js/share.js`, `static/js/fork_previews.js`, `static/css/styles.css`) |

### Database Persistence Targets
`services/db_adapter.py` (`resolve_database_target`) and `app.py` resolve the active store automatically in this priority:
1. `DATABASE_URL` (`postgresql://...`, `postgres://...`, `sqlite:///...`, or file path)
2. `BRIEFREADY_DB_PATH` (explicit SQLite file path, e.g., `/app/data/briefready.db`)
3. `RAILWAY_VOLUME_MOUNT_PATH` (writes `<mount>/briefready.db`)
4. Local default: `briefready.db` in the project root

Tables maintained automatically on startup: `workspace_accounts`, `workspace_briefs`, `shared_briefs`, `extraction_cache`, and `forks_cache`.

---

## 4. Quick Start (Local Setup & Run)

### Prerequisites
- Python **3.10+** (verified on Python 3.11/3.12)
- Node.js (optional, for running `node --check` JS syntax verification)
- An OpenRouter API key (`OPENROUTER_API_KEY`) or compatible `PRIMARY_LLM_API_KEY`

### 1. Clone & Create Virtual Environment
```bash
git clone https://github.com/Siddharth-Goutham/BriefReady.git
cd BriefReady

python -m venv .venv
```

Activate the virtual environment:
```powershell
# Windows PowerShell
.venv\Scripts\Activate.ps1
```
```bash
# macOS / Linux
source .venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables
Copy `.env.example` to `.env`:
```bash
# macOS / Linux
cp .env.example .env
```
```powershell
# Windows PowerShell
Copy-Item .env.example .env
```

Edit `.env` with your credentials:
```env
FLASK_ENV=development
SECRET_KEY=replace-with-a-random-secret
DATABASE_URL=sqlite:///briefready.db

# Option 1 (Quickstart via OpenRouter)
OPENROUTER_API_KEY=sk-or-v1-your-key

# Option 2 (Optional explicit primary & fallback endpoints)
PRIMARY_LLM_BASE_URL=https://openrouter.ai/api/v1
PRIMARY_LLM_API_KEY=your-primary-api-key
PRIMARY_LLM_MODEL=google/gemma-4-31b-it:free

FALLBACK_LLM_BASE_URL=https://api.groq.com/openai/v1
FALLBACK_LLM_API_KEY=your-fallback-api-key
FALLBACK_LLM_MODEL=openai/gpt-oss-120b

# Optional Razorpay Test Keys (omit to use simulated test checkout)
# RAZORPAY_KEY_ID=rzp_test_...
# RAZORPAY_KEY_SECRET=...
```

### 4. Start the Application
```bash
python app.py
```
Open **`http://127.0.0.1:5000`** in your browser (unauthenticated visits redirect to `/login`; health check is at `/health`).

### 5. Run Tests
```bash
python -m unittest discover -s tests -v
```

---

## 5. Demo Reset & Quick Walkthrough

### Reset to a Clean Slate
To reset the demo workspace to a clean slate, run:
```bash
python reset_demo.py
```
(Or pass an explicit database target: `python reset_demo.py --db sqlite:////app/data/briefready.db`.)

What `reset_demo.py` does safely without dropping schemas:
- Deletes all rows from `workspace_briefs`, `shared_briefs`, `extraction_cache`, and `forks_cache`.
- Resets the demo account (`demo-workspace-briefready` / `demo@briefready.in`) back to `plan_tier = 'starter'`, `0/3` monthly usage, and clears any saved `company_name` or Razorpay test IDs.
- Respects `DATABASE_URL`, `BRIEFREADY_DB_PATH`, `RAILWAY_VOLUME_MOUNT_PATH`, local `briefready.db`, and `/app/data/briefready.db` (if present).
- Starting or signing into the app afterward **never** auto-seeds sample briefs or pre-populates paid tiers.

### End-to-End Walkthrough
1. **Sign In (Clean Start):** Open `/`, arrive at `/login`, and click **Open Demo Workspace** (1-click instant sign-in) or **Auto-fill Demo Credentials** (`demo@briefready.in` / `DemoUser123`) → **Sign In**, or create an isolated account via **Create Account**. You start with `0` briefs in `Workspace`, `Starter (₹0/mo)` (`0/3` used), and **Domain Templates** / **Studio Brand** hidden.
2. **Generate a Scope Brief (Starter):** Click **Sample: Website** or **Sample: Cake Order** and click **Generate Brief**. Inspect:
   - Masked email/phone pills (`[EMAIL_REDACTED]`, `[PHONE_REDACTED]`)
   - **Quotes** tab (source text highlights)
   - **Scope Items** tab (`Confirmed (X)`, `Unclear (To Be Confirmed) (X)`, `Missing (X)`, deliverable checklist, and **Copy Questions**)
   - **Forks** tab (clean Option A / Option B cards + **Live Option Preview**)
3. **Test Quota & Plan Gating (Starter → Pro):**
   - On Starter, clicking **Export PDF**, **WhatsApp Summary**, or fork **Edit** opens the **Pricing** modal prompting **Pro (`₹199/mo`)**. Creating 3 briefs reaches `3/3` and blocks the 4th (`402 QUOTA_EXCEEDED`).
   - Open **Pricing** → **Upgrade to Pro (`₹199/mo`)** → confirm in test mode (simulated checkout, no real charge).
4. **Edit Forks Inline & Export (Pro):**
   - In **Forks**, click **Edit** on any card (or **+ Add Fork**), update option titles, descriptions, or hours (watching INR recalculate live), and click **Done** to persist to SQLite.
   - Click **Export PDF** to download the Branded Scope Agreement PDF, and **WhatsApp Summary** to copy formatted scope text (`WhatsApp summary copied!` + `Open in WhatsApp` link).
5. **Test Studio Templates & Custom Branding (Studio):**
   - Open **Pricing** → **Upgrade to Studio (`₹499/mo`)**.
   - **Domain Template** pills (`Web / App Development`, `Design / Branding`, `Custom Orders / Events`, `Consulting`) now appear in Step 1—select one to update default `Rate (₹/hr)`, helper guidance, and placeholder copy.
   - Click **Studio Brand** in the top-right header, enter an agency name (e.g., `PixelCraft Studio`), and click **Save**. Re-export **Export PDF** and **WhatsApp Summary** to verify your custom company name appears at the top instead of generic BriefReady headers.
   - Use **Pricing** → **Reset to Starter (`₹0`)** at any time to revert tiers while keeping saved briefs intact for comparison.
6. **Client Tap & Lock (`/share/<slug>`) + Mark as Done:**
   - Click **Share Client Link** in Step 2 (status moves to `Sent to Client` in `Workspace`). Open `/share/<slug>` in an **Incognito** window (no login required), tap Option A/B choices, optionally add a note, and click **Confirm & Lock Choices**.
   - Return to the freelancer tab: it automatically syncs to **Choices Locked** / `Client Locked`. Click **Mark as Done** to lock the brief into archival `Done` status (still viewable/exportable from `Workspace`).

---

## 6. Deployment (Railway)

`Procfile` launches Gunicorn dynamically on `$PORT`:
```text
web: gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120
```

### Recommended Railway Setup
1. Connect the GitHub repository to a Railway service.
2. **Persist Data Across Redeploys (choose one):**
   - **Option A — Railway Volume + SQLite (Recommended for simple single-instance deploys):**
     - Mount a Railway Volume at `/app/data` (or `/data`).
     - Set `BRIEFREADY_DB_PATH=/app/data/briefready.db` (or `RAILWAY_VOLUME_MOUNT_PATH=/app/data`, or `DATABASE_URL=sqlite:////app/data/briefready.db`).
   - **Option B — Railway PostgreSQL:**
     - Attach a PostgreSQL plugin so Railway injects `DATABASE_URL=postgresql://...` (`services/db_adapter.py` adapts queries automatically).
3. **Configure Environment Variables in Railway:**
   - `SECRET_KEY`: strong random secret string for Flask session cookies
   - `OPENROUTER_API_KEY` (or `PRIMARY_LLM_BASE_URL`, `PRIMARY_LLM_API_KEY`, `PRIMARY_LLM_MODEL`)
   - Optional failover: `FALLBACK_LLM_BASE_URL`, `FALLBACK_LLM_API_KEY`, `FALLBACK_LLM_MODEL`
   - Optional Razorpay test checkout: `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`
4. Verify deployment health at `GET /health` (`{"status": "ok", ...}`).
5. To reset the Railway volume demo data to a clean slate, run `python reset_demo.py` inside the Railway shell (`railway run python reset_demo.py` or service shell with `/app/data` mounted).

---

## 7. Testing & Troubleshooting

### Verification Commands
Run the full unit/integration test suite (uses isolated temporary SQLite databases and mocked LLM clients—no external API calls required):
```bash
python -m unittest discover -s tests -v
```
Current suite covers **63 tests** across:
- `tests/test_app.py` (routes, `/health`, `Config.llm_status()` whitespace stripping, auth redirect, ProxyFix HTTPS share URLs)
- `tests/test_guard_and_gate.py` (PII masking, untrusted block escaping, Quote Gate verification, cache persistence)
- `tests/test_forks.py` (10 slots, INR effort calculation, retries, fallback)
- `tests/test_share.py` (`/share/<slug>` creation, locking, DB resolution, Postgres adapter)
- `tests/test_demo.py` (dedicated `/login`, `Open Demo Workspace` shortcut, `Create Account` with required Full Name, `Profile` / password updates, fresh empty workspace)
- `tests/test_workspace_drawer.py` (drawer lifecycle, status transitions, `Mark as Done`)
- `tests/test_billing_and_quota.py` (Starter 3-brief cap, `Done` quota counting, Razorpay HMAC & simulated upgrade, test-mode plan reset)
- `tests/test_exports.py` (Starter `403` export gating, Pro/Studio PDF & WhatsApp exports, `Prepared by:` PDF line)
- `tests/test_phase3.py` (Domain templates gating & end-to-end `template_id` cache/routing isolation, inline fork editor + delete confirmation modal & `/share/<slug>` sync, loading spinners/shimmer states, Refine scope reconciliation, Studio brand header & export branding)
- `tests/test_reset_demo.py` (`reset_demo.py` wipe & `BRIEFREADY_DB_PATH` resolution)

Check client JavaScript syntax (with Node.js installed):
```bash
node --check static/js/login.js
node --check static/js/app.js
node --check static/js/share.js
node --check static/js/fork_previews.js
```

### Troubleshooting
- **"LLM provider not configured" or timeout errors:** Verify `OPENROUTER_API_KEY` (or `PRIMARY_LLM_BASE_URL` + `PRIMARY_LLM_API_KEY` + `PRIMARY_LLM_MODEL`) is set in `.env` or Railway variables, and confirm `/health` reports `configured: true`. Note that `/api/forks` automatically falls back to deterministic forks if upstream rate limits occur.
- **SQLite data disappears after Railway redeploy:** Ensure a Railway Volume is mounted and `BRIEFREADY_DB_PATH=/app/data/briefready.db` (or `DATABASE_URL` / `RAILWAY_VOLUME_MOUNT_PATH`) points to that mount rather than the ephemeral container filesystem.
- **Stale brief still visible after running `reset_demo.py`:** Refresh the browser tab (`/`): `initWorkspaceBriefs()` automatically clears stale `localStorage` drafts whose `brief_key` no longer exists in the database.
- **Port conflict locally:** Set `PORT=5001` in your environment before running `python app.py`.

---

## 8. Roadmap

BriefReady is currently a live freemium product (**Starter ₹0 → Pro ₹199/mo → Studio ₹499/mo**). Below is what we plan to build next, in order, who each step is for, and what it takes to ship.

### 1. Live Billing & Automated Renewals (Months 1–3)
- **Who it's for:** Solo freelancers and creators who hit the 3-brief limit on the free Starter plan and want to upgrade to Pro (`₹199/mo`) or Studio (`₹499/mo`).
- **What we'll build:** Switch from test-mode checkout to live recurring Razorpay subscriptions with automatic renewals and receipts, plus a clear upgrade prompt when a user reaches their monthly cap.
- **What it takes:** Live Razorpay business KYC approval, automated webhooks to keep plan statuses in sync, and basic billing emails.

### 2. One-Tap Client Sending via WhatsApp & Email (Months 1–3)
- **Who it's for:** Freelancers and small studios who send multiple quotes a week and want faster client replies.
- **What we'll build:** Send the client share link and the locked PDF agreement straight from BriefReady instead of copying and pasting links manually, plus simple alerts when a client opens or locks their choices.
- **What it takes:** WhatsApp Business Cloud API approval, an email delivery service (like Resend or Postmark), and client message templates.

### 3. Reusable Clause Library & Custom Templates (Months 4–6)
- **Who it's for:** Boutique design studios, dev shops, and event/custom-order businesses on the Studio plan who repeat the same terms on every project.
- **What we'll build:** Let users save their own payment terms, revision limits, and milestone notes to reuse across briefs, and create their own custom scoping templates beyond the 4 built-in presets.
- **What it takes:** Saving custom clauses and templates in the database, a simple template editor inside the workspace, and updating the PDF generator to insert selected terms automatically.

### 4. Multi-Person Team Accounts & Roles (Months 6–9)
- **Who it's for:** Small agencies with 2–10 people who need to collaborate on client briefs without sharing one login.
- **What we'll build:** Email invites, separate logins for each team member, and basic permissions (`Owner`, `Editor`, `Viewer`) inside a shared Studio workspace.
- **What it takes:** Expanding the account system to link multiple users to one workspace, adding invite emails, and checking permissions on edits and exports.

### 5. Scope-to-Advance Payment Links (Months 9–12)
- **Who it's for:** Freelancers and agencies who want to get paid faster as soon as a client approves a scope.
- **What we'll build:** Attach a UPI or Razorpay deposit link directly to the locked client approval page so clients can pay their starting advance right after locking in their choices.
- **What it takes:** Payment link generation via Razorpay, tracking deposit statuses inside the Workspace drawer, and updating the PDF agreement once a deposit is paid.
