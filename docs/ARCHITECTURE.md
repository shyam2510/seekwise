# Architecture

## Shape

```
 Browser (frontend/)  <--HTTP JSON on localhost-->  Python server (backend/seekwise, FastAPI)
                                                       |-- SQLite file: data/seekwise.db
                                                       |-- Scheduler thread: daily run at your time
                                                       |-- Job search: web search through the AI, links checked by Python
                                                       |-- Email watcher (optional, read-only IMAP)
                                                       '-- AI connector --> OpenAI | Gemini | Claude | Ollama | LM Studio | demo rules
```

Local-first: one person, one laptop, one SQLite file, the server bound to 127.0.0.1. Every user brings their own AI, so there is no shared cost. The SQL is plain enough to move to Postgres, and the app to Docker, when a multi-user version is wanted.

The frontend has no build step. Opened through the server it is live; opened as a file it falls back to `data.js` demo data, which is also how the public preview works.

## Who does what

| Job | Done by | Tokens |
|---|---|---|
| Search the web for postings (once per role) | AI web search | small, per run |
| Open each link, drop broken ones and ones past the posted-within window | Python (`sources`) | none |
| Normalise: experience band, CTC in LPA, notice period, work mode, role family | Python (`matching`) | none |
| De-duplicate across sources (company, title, city fingerprint) and expire stale postings | Python + SQLite | none |
| First filter: city (with Bangalore/Bengaluru style aliases), experience, CTC, keywords, never-show list | Python | none |
| Count behaviour for drift detection | Python (`drift`) | none |
| All dashboard numbers | SQL (`dashboard`) | none |
| Read the resume once into facts | AI, or rules in demo mode | one time |
| Score and explain shortlisted jobs, cached per profile version | AI | per new shortlisted job |
| Tailor a resume | AI, on click | per request |
| Draft an outreach message | AI, on click | per request |
| Word the drift suggestion | AI | small |

## AI connector (`ai/__init__.py`)

One method, `AIClient.json(feature, system, prompt, required=[...], kind="fast"|"write", demo=fallback)`:

1. Demo mode: returns the feature's rule-based fallback, no network.
2. Otherwise checks the daily budget (`BudgetExceeded` stops the run and is logged).
3. Calls the provider: OpenAI-compatible `/chat/completions` (OpenAI, Ollama, LM Studio, custom), Gemini `generateContent`, or Claude `messages`.
4. Extracts JSON (tolerates code fences and chatter), checks required keys, retries once with the error.
5. Logs every attempt to `ai_calls` with tokens (estimated if the server reports none) and cost in INR from your price settings.

## Keeping the AI honest

- **Profile**: skills are only kept if the word literally appears in your resume text.
- **Tailoring**: the model sees numbered facts and must cite fact ids per line. Lines with no or unknown ids are dropped; lines that name a skill not in the cited facts or your skill list are dropped. Gaps become `resume_questions`. A "yes" answer becomes a new fact with source "Your answer, date"; a "no" is remembered and never asked again.
- **Outreach**: the character limit is enforced in code after the model answers.

## Drift detection

After at least 5 applications, if 60% or more fall in a role family you didn't ask for, an open suggestion is created. "Search both" adds the role, "Switch" replaces it, "Keep my goal" silences that suggestion for 30 days.

## Tables

`settings`, `profile_facts`, `jobs`, `job_scores`, `applications`, `resumes`, `resume_questions`, `outreach`, `activity_log`, `ai_calls`, `suggestions`, `email_seen`. See `db.py`.

## Secrets

`config.set_secret` uses the OS keychain through `keyring`. If no keychain exists (some Linux setups) it falls back to `data/secrets.json`, which is git-ignored, and the UI says so.

## API

FastAPI serves interactive docs at http://localhost:8000/api/docs.
