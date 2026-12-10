# BriefReady: Interactive Visual Fork

Let clients see and tap the exact version of the project they mean, before you quote or write code.

**Repository:** https://github.com/Siddharth-Goutham/BriefReady.git  
**Team:** ShuGo (Solo Participant: Siddharth Goutham)  
**Tracks:** Agentic AI Engineering, Full-Stack Development  

---

## The Idea in 30 Seconds

Paste a short client message. BriefReady locks every confirmed fact to an exact quote from the message. Three AI builder agents then plan the same request independently across fixed decision slots. Wherever their plans split, BriefReady turns each split into a live, clickable side-by-side mini preview filled with the client's own business details, alongside the hours and cost difference. You send one link on WhatsApp. The client taps Option A or Option B, watches the estimate update live, and locks the brief in one click.

---

## 1. Understanding the Problem Statement

Most freelance and small-studio projects start as a two-line WhatsApp message or email. Pages, features, content ownership, deadlines, and the definition of done are almost always left out. The developer fills in the blanks quietly, the client pictures something else, and the gap only shows up after the work is done.

Spotting that a word like "modern" is vague is easy. The harder problem is knowing which gaps actually change the build—and getting a non-technical client to understand them. Even when a developer asks a clean text question like *"Do you want an enquiry form or an e-commerce checkout with an admin panel?"*, a shop owner often picks the bigger option without realizing what it involves, then pushes back when the quote arrives.

**The part we solve:** The exact gap between receiving a web or app request and agreeing on scope. BriefReady turns one pasted message into an honest, quote-backed brief and an interactive visual choice link for the client. We do not build project management, invoicing, or contracts.

### Evidence That the Problem Is Real

| Finding | Source | What It Does and Does Not Show |
|---|---|---|
| 52% of projects completed in the previous 12 months had scope creep, up from 43% five years earlier. | PMI Pulse of the Profession, 2018 | Covers organisational projects broadly, not only independent freelancers. |
| 47% of unsuccessful projects fail to meet goals due to inaccurate requirements management. | PMI requirements management study | Links unclear upfront requirements directly to failed delivery. |
| India had 7.7 million gig workers in 2020-21, projected to reach 23.5 million by 2029-30. | NITI Aayog, 2022 | Shows rapid growth of independent work, though not all are software or design freelancers. |

*Primary validation is still to be done: short interviews and timed tests with freelancers and small agencies will be run and reported with actual numbers in Round 2.*

---

## 2. Users Affected by the Problem

| User | How It Hurts Them | What They Need |
|---|---|---|
| Freelance developer or designer (primary) | Unpaid rework, awkward price talks, underquoting on vague requests. | A fast way to show clients what costs extra without sounding defensive. |
| Small studio or agency, 2–10 people (primary) | Sales agrees to one idea; delivery builds another. | A shared written brief tied to exact client quotes and confirmed choices. |
| Student teams and first-time freelancers | Do not know which missing details will blow up their timeline. | Clear, ranked forks that surface the highest-effort decisions first. |
| Clients, e.g. a local shop owner (indirect) | Receive a site or app that does not match what they imagined. | Visual A/B choices they can tap on a phone with zero technical jargon. |

**Setting:** Used on a laptop or phone right after a request lands on WhatsApp or email, before a quote is sent. No installation and no integrations required.

---

## 3. Proposed Solution: Interactive Visual Fork

BriefReady is a minimal web app built around one hero feature: **Interactive Visual Fork**. Instead of sending a client a wall of clarifying questions, the freelancer sends a single link showing two clickable mini-UI previews for each major ambiguity, customized with the client's own business name and items.

### Worked Example

Client message: *"Build a modern website for our bakery quickly. Customers should be able to order cakes."*

| Label | Extracted Point | Source Evidence (Quote Lock) |
|---|---|---|
| `[Confirmed]` | A website for a bakery | `"website for our bakery"` |
| `[Confirmed]` | Customers can order cakes | `"Customers should be able to order cakes"` |
| `[Unclear]` | Visual style; delivery deadline | `"modern"`; `"quickly"` |
| `[Missing]` | Page count, content owner, budget, definition of done | Not stated in message |

### What the Client Sees on Their Phone (Fork 1 of 3 — Ordering Flow)

| Option A — Enquiry Form (Est. 6 hrs) | Option B — Online Store (Est. 30 hrs) | Impact |
|---|---|---|
| **INTERACTIVE MINI-PREVIEW A**<br>`[ Cake Name: Chocolate Truffle ]`<br>`[ Pickup Date: 14 Dec ]`<br>`[ Button: Send Request on WhatsApp ]`<br>Bakery confirms by phone; customer pays in person. | **INTERACTIVE MINI-PREVIEW B**<br>`[ Cake Catalog + Price + Add to Cart ]`<br>`[ Checkout: UPI / Card Payment ]`<br>`[ Order Status + Bakery Admin Panel ]`<br>Full online checkout, tracking, and stock control. | **Swing:** +24 hours<br>Client taps A or B; top price & days bar updates live. |

*Hour numbers above are examples. In the app, they come from an editable effort table in code—never guessed by an LLM.*  
*When the client taps **"Confirm My Choices"**, every selection is timestamped and locked into the brief.*

### What Makes This Approach Different

Basic brief-checkers already paste text and list vague words or questions. BriefReady treats quote-backed extraction as the baseline and adds a concrete visual decision layer:

| Usual AI Brief Tool | BriefReady: Interactive Visual Fork |
|---|---|
| Asks one model "what is unclear?" and prints a list. | Runs three builder agents independently and measures where their structured plans split. |
| Sends technical text questions that clients misread. | Sends a live visual A/B link hydrated with the client's own business details. |
| Ranks questions by the model's gut feel. | Ranks forks by hours and cost at stake, calculated deterministically in code. |
| Relies on a prompt to avoid hallucinated scope. | Assembles the final brief in code from verified quotes and timestamped client taps only. |

*Prior work: using disagreement across multiple generated solutions to detect ambiguity has been studied for code generation (Clarify GPT, 2023). Our contribution is applying multi-agent disagreement to client scoping, pricing each gap in code, and rendering each split as a clickable client-facing visual choice.*

---

## 4. Complete Product Workflow

| Step | What the User or Client Sees | What the System Does |
|---|---|---|
| 1. Paste | One text box and one button: "Review request". | Masks phone numbers and email addresses before any AI call. |
| 2. Review | Original message on the left with highlighted quotes; Confirmed / Unclear / Missing list on the right. | Extracts points and runs Quote Gate in code to verify every quote exists word-for-word. |
| 3. Fork View | Up to three visual forks, highest-cost swing first, with editable hours. | Three builder agents plan independently; Fork Engine compares slots and hydrates preview widgets. |
| 4. Share Link | "Copy Client Link" or QR code to send on WhatsApp or email. | Generates a clean, mobile-first configurator page with a live estimate bar. |
| 5. Client Tap | Client taps Option A, Option B, or "Something else" on each fork and hits Confirm. | Records each choice with a timestamp and updates the brief automatically. |
| 6. Brief | Editable, locked brief and checklist ready to copy or share. | Unresolved items stay marked "To be confirmed". No AI guesses enter the brief. |

Only three minimal views exist: **Paste**, **Review** (with Brief and Fork tabs), and the **Client Tap Link**. No sign-up is required for the first use.

---

## 5. Main Features to Build

| Feature | What It Does | Priority |
|---|---|---|
| Interactive Visual Fork (hero) | Turns top multi-agent splits into clickable side-by-side mini-UI previews with a live hours/cost meter and 1-tap client confirmation. | Core |
| Quote Lock | Labels every item Confirmed, Unclear, or Missing; highlights exact source phrases in the pasted message. | Core |
| Editable brief & checklist | Built strictly from verified quotes and confirmed client taps; one-click copy. | Core |
| Fallback text questions | Short, polite WhatsApp message for clients who prefer replying in text instead of opening a link. | Core |

*Deliberately left out: chat interfaces, analytics dashboards, CRM, invoicing, payment gateways, and team workspaces. Keeping them out protects the core workflow.*

---

## 6. Technology Stack and Technical Plan

| Layer | Choice | Why |
|---|---|---|
| Frontend | HTML, CSS, vanilla JavaScript, Jinja templates | Three lightweight views do not need a heavy framework; loads fast on budget phones. |
| Backend | Python, Flask | Small API surface; one language for web routes, validation, and agent orchestration. |
| Agent orchestration | LangGraph | Runs parallel builder agents, Quote Gate checks, and partial re-runs after client confirmation. |
| Data contracts | Pydantic schemas, structured JSON | Malformed model output is caught and retried automatically. |
| LLM | Open-weight model (7B–70B class, e.g., Llama or Qwen) via OpenRouter / Groq free tier behind an OpenAI-compatible adapter, plus one fallback provider | Free-tier hosted inference with no GPU costs, strong JSON/schema adherence for Quote Gate and parallel builders, and automatic failover if rate-limited. |
| Database | SQLite locally, PostgreSQL on deploy | Stores shared client links, timestamped selections, and saved briefs. |
| Testing | pytest, Playwright, 30 labelled sample requests | Measures quote accuracy and fork stability instead of guessing. |
| Delivery | GitHub, GitHub Actions, Render, `.xyz` domain | Public repo and live judge-accessible link with QR demo support. |

### System Architecture

```text
[1. Input Guard (code)]
Length limit, PII masking, strict text sanitization
        |
        v
[2. Extractor Agent (AI)]
Extracts Confirmed / Unclear / Missing points with exact quotes
        |
        v
[3. Quote Gate (code) + Verifier Agent (AI)]
Verbatim quote check and source string validation
        |
        +-----------------------+-----------------------+
        v                       v                       v
[Lean Builder (AI)]     [Typical Builder (AI)]   [Thorough Builder (AI)]
Smallest valid build    Common market build      Fullest valid build
        |                       |                       |
        +-----------------------+-----------------------+
                                |
                                v
[4. Fork Engine (code)]
Compares decision slots, ranks top 3 forks by hours/cost swing
        |
        v
[5. Widget Hydrator (AI JSON -> UI)]
Fills pre-built interactive visual fork cards with client data
        |
        v
[6. Composer (code)]
Generates Review screen & Client Tap Link -> Client locks choices -> Final Brief
