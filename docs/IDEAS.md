# Idea tracker

Every idea from the planning conversations, in one place, so nothing gets lost.
Status: **Built** (working in the app), **Later** (agreed, not built yet), **Open** (still to discuss).

## The product

| # | Idea | Status |
|---|------|--------|
| 1 | Portfolio AI project for job interviews (India and Germany), built from the existing daily job-search agent | Built |
| 2 | A good-looking dashboard that tracks everything the agent does: searches, matches, applications | Built |
| 3 | The user gives their old resume or a text about themselves **once**; the agent does the rest | Built |
| 4 | Runs in the browser, works anywhere, not tied to one cloud | Built |
| 5 | Bring your own AI: ChatGPT/OpenAI, Gemini, Claude, or local models (Ollama, LM Studio), picked in Settings | Built |
| 6 | Main audience: Indian job seekers and Indian companies (CTC in lakhs, notice period, Indian cities, service vs product companies) | Built |

## Understanding the user (the core AI part)

| # | Idea | Status |
|---|------|--------|
| 7 | The agent understands what the user is *really* looking for, not just what the resume says | Built |
| 8 | Drift detection: "You started with testing, but most of your applications are automation roles. Should I widen the search?" | Built |
| 9 | Python detects the drift from behaviour (cheap maths); the AI only words the suggestion | Built |
| 10 | Nudges need a threshold and a "don't ask again", so they never nag | Built |

## Tailored resumes

| # | Idea | Status |
|---|------|--------|
| 11 | Tailor the resume for each matching role, using only what the user provided | Built |
| 12 | No padding, no invented skills. If a role needs something the resume lacks, the agent **asks** the user, and adds it only if they confirm | Built |
| 13 | Every line in a tailored resume traces back to the user's own data (hallucination check) | Built |

## Daily routine and user needs

| # | Idea | Status |
|---|------|--------|
| 14 | User-controlled daily goal: "pick 5 jobs a day", "help me apply to 10 today", "only exceptional matches" | Built |
| 15 | Application tracker from saved to applied, interview, offer or rejected | Built |
| 16 | LinkedIn outreach / referral messages, under LinkedIn's character limit | Built |
| 17 | Interview prep per job, company insights, follow-up reminders, company blacklist, CTC sanity check, weekly summary | Partly built: blacklist, CTC filter, follow-up hint on the board. Rest later |

## Sources, logins and safety

| # | Idea | Status |
|---|------|--------|
| 18 | Apply only through company career portals | Built |
| 19 | Search the web for postings through the user's AI, preferring company career pages | Built |
| 20 | Each job site is a plug-in "adapter" (same interface), so new sites like StepStone can be added | Replaced by web search (#44) |
| 21 | **Rule: no bot or automation anywhere it is banned or risks the user's account.** No LinkedIn/Naukri auto-search, no stored login sessions, never ask for passwords | Built |
| 22 | LinkedIn reach without bots: a small browser extension that sends the jobs the user is already viewing to the dashboard | Later |
| 23 | Human in the loop: the agent prepares everything, the user presses Submit | Built |
| 24 | Optional email access, offered in first-time setup with its benefits; read-only, job-related emails only; can be disconnected any time in Settings | Built |
| 25 | Email lets the tracker update itself (application received, interview invite) | Built |
| 26 | Full transparency: warn before any risky step, log everything, document it in the README | Built |

## Tokens and cost

| # | Idea | Status |
|---|------|--------|
| 27 | Python/SQLite does everything deterministic; AI only where understanding is needed | Built |
| 28 | Cheap keyword filter first, AI scoring only on the shortlist; cache scores | Built |
| 29 | Every AI call logged (feature, model, tokens, cost) and shown on the dashboard | Built |
| 30 | Daily token budget in Settings; the agent pauses when it is reached | Built |
| 31 | Optionally a cheap model for scoring and a stronger one for resume writing | Built |

## Running it

| # | Idea | Status |
|---|------|--------|
| 32 | Local-first: runs on the user's own laptop, data in a local SQLite file | Built |
| 33 | Designed so it can later move to a server (Postgres, Docker, many users) | Later |
| 34 | README, screenshots and a demo video for interviewers | Later |

## Added while building

**Name:** Seekwise, "search wisely": Python does the cheap work, the AI only what needs judgement, and you make the decisions.

| # | Idea | Status |
|---|------|--------|
| 35 | Demo mode: the whole app works with no AI key (rule-based), so anyone can try it | Built |
| 36 | "My profile" page: every fact with its source; remove wrong ones, add missing ones | Built |
| 37 | Score cache tied to a profile version: change your profile and jobs are re-scored, otherwise never twice | Built |
| 38 | Price per million tokens is a setting, so the rupee estimate stays right for any model | Built |
| 39 | Job market setting (India, Germany, UK, US) used by the web search | Built |
| 40 | Roles and cities: type a few letters, pick from suggestions, selected ones show as removable tags | Built |
| 42 | Automatic runs are off until the user picks a schedule (days and time); setup asks, Settings changes it; optional desktop notification after a run | Built |
| 43 | No model fields: Seekwise asks the provider which models exist and picks a fast one for scoring and a stronger one for writing; a retired model is replaced automatically | Built |
| 44 | One job source: web search through the user's AI (no company lists, no Adzuna); career-page and Adzuna sources removed | Built |
| 45 | Setting: only jobs posted in the last 24 hours, 7 days or 30 days (default 30) | Built |
| 46 | Resume rules file (`backend/seekwise/skills/resume_rules.md`): truth first, ATS-safe format, the 7-second scan, the X-Y-Z bullet, Germany / India service / India product profiles | Built |
| 47 | AI-word and cliche check: flagged words are underlined in the studio with a plain swap or Keep; the rules are also given to the AI when tailoring | Built |
| 48 | "Written for" picker per job: Germany, India service company or India product company, guessed from the city and company, changeable | Built |
| 49 | Ask for a real number when a bullet has none; the answer is saved to that fact, never guessed | Built |
| 50 | Checklist before the Word file: sourced lines, clean words, summary on top, page limit for the profile, questions answered ("Download anyway" stays possible) | Built |
| 51 | MCP version: the user's AI app (Claude Desktop, VS Code, Gemini CLI) searches and writes with their subscription; Seekwise provides 19 tools, same database and dashboard | Built |
| 52 | MCP guards: resume lines must be in the resume text, chat facts need the user's words, banned sites refused, job text marked as untrusted, readable tool errors | Built |
| 53 | MCP setup: `setup-mcp.bat` installs, checks the server and prints the block; the user pastes it via Claude's Edit config (README flowchart). Auto-editing Claude's config was dropped: the file lives in different places per install | Built |
| 54 | Job sites to search: pick from a list or type your own (StepStone, Naukri, XING ...). Career pages are opened; job boards and typed sites are link-only. Same setting in the MCP search plan | Built |
| 55 | Security pass: localhost-only + CSRF header, SSRF guard on job links, only http(s) links, MCP file-read limits | Built |
| 56 | AI mode choice (API key vs AI app/MCP) in setup and Settings; MCP mode hides key fields and pauses Seekwise's schedule; runs are scheduled in the AI app | Built |
| 57 | Fix: uploading a new resume on My profile updates facts in place instead of restarting setup | Built |
| 41 | Make connecting email simpler than creating a Gmail app password (e.g. "Sign in with Google", read-only) | Open: discuss later |

## Open questions

- Browser extension for LinkedIn, or keep paste-a-link only?
- PDF export of tailored resumes (Word export works now).
