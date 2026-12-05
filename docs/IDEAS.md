# Idea tracker

Every idea from the planning conversations, in one place, so nothing gets lost.
Status: **Decided** (agreed, will build) · **Prototype** (visible in the frontend with demo data) · **Later** (agreed but not in v1) · **Open** (still to discuss).

## The product

| # | Idea | Status |
|---|------|--------|
| 1 | Portfolio AI project for job interviews (India and Germany), built from the existing daily job-search agent | Decided |
| 2 | A good-looking dashboard that tracks everything the agent does: searches, matches, applications | Prototype |
| 3 | The user gives their old resume or a text about themselves **once**; the agent does the rest | Prototype (setup screen) |
| 4 | Runs in the browser, works anywhere, not tied to one cloud | Decided |
| 5 | Bring your own AI: ChatGPT/OpenAI, Gemini, Claude, or local models (Ollama, LM Studio), picked in Settings | Prototype (settings screen) |
| 6 | Main audience: Indian job seekers and Indian companies (CTC in lakhs, notice period, Indian cities, service vs product companies) | Decided |

## Understanding the user (the core AI part)

| # | Idea | Status |
|---|------|--------|
| 7 | The agent understands what the user is *really* looking for, not just what the resume says | Decided |
| 8 | Drift detection: "You started with testing, but most of your applications are automation roles. Should I widen the search?" | Prototype (overview banner) |
| 9 | Python detects the drift from behaviour (cheap maths); the AI only words the suggestion | Decided |
| 10 | Nudges need a threshold and a "don't ask again", so they never nag | Decided |

## Tailored resumes

| # | Idea | Status |
|---|------|--------|
| 11 | Tailor the resume for each matching role, using only what the user provided | Prototype (resume studio) |
| 12 | No padding, no invented skills. If a role needs something the resume lacks, the agent **asks** the user, and adds it only if they confirm | Prototype |
| 13 | Every line in a tailored resume traces back to the user's own data (hallucination check) | Prototype (source tags) |

## Daily routine and user needs

| # | Idea | Status |
|---|------|--------|
| 14 | User-controlled daily goal: "pick 5 jobs a day", "help me apply to 10 today", "only exceptional matches" | Prototype |
| 15 | Application tracker from saved to applied, interview, offer or rejected | Prototype |
| 16 | LinkedIn outreach / referral messages, under LinkedIn's character limit | Prototype |
| 17 | Interview prep per job, company insights, follow-up reminders, company blacklist, CTC sanity check, weekly summary | Later |

## Sources, logins and safety

| # | Idea | Status |
|---|------|--------|
| 18 | Apply only through company career portals | Decided |
| 19 | Search through web search and public listings, like the existing daily agent | Decided |
| 20 | Each job site is a plug-in "adapter" (same interface), so new sites like StepStone can be added | Decided |
| 21 | **Rule: no bot or automation anywhere it is banned or risks the user's account.** No LinkedIn/Naukri auto-search, no stored login sessions, never ask for passwords | Decided |
| 22 | LinkedIn reach without bots: a small browser extension that sends the jobs the user is already viewing to the dashboard | Later |
| 23 | Human in the loop: the agent prepares everything, the user presses Submit | Decided |
| 24 | Optional email access, offered in first-time setup with its benefits; read-only, job-related emails only; can be disconnected any time in Settings | Prototype |
| 25 | Email lets the tracker update itself (application received, interview invite) | Later |
| 26 | Full transparency: warn before any risky step, log everything, document it in the README | Decided |

## Tokens and cost

| # | Idea | Status |
|---|------|--------|
| 27 | Python/SQLite does everything deterministic; AI only where understanding is needed | Decided |
| 28 | Cheap keyword filter first, AI scoring only on the shortlist; cache scores | Decided |
| 29 | Every AI call logged (feature, model, tokens, cost) and shown on the dashboard | Prototype (AI usage screen) |
| 30 | Daily token budget in Settings; the agent pauses when it is reached | Prototype |
| 31 | Optionally a cheap model for scoring and a stronger one for resume writing | Prototype (settings) |

## Running it

| # | Idea | Status |
|---|------|--------|
| 32 | Local-first: runs on the user's own laptop, data in a local SQLite file | Decided |
| 33 | Designed so it can later move to a server (Postgres, Docker, many users) | Later |
| 34 | README, screenshots and a demo video for interviewers | Later |

## Open questions

- Final product name (working name: **Seekwise**).
- Which job sources go into v1 (two at most).
- Backend stack confirmation: Python + FastAPI + SQLite is the proposal.
