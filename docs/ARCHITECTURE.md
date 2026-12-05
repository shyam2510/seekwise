# Architecture (planned)

Status: the **frontend prototype exists** and runs on demo data. The backend below is the plan for the next step.

## Shape

```
 Browser (frontend/)  <--HTTP JSON-->  Local Python server (backend/, planned)
                                         |-- SQLite file (all user data, on the user's machine)
                                         |-- Scheduler (runs the agent daily)
                                         |-- Source adapters (web search, career portals, ...)
                                         '-- AI connector  -->  OpenAI | Gemini | Claude | Ollama / LM Studio
```

Local-first: one person, one laptop, one SQLite file. Every user brings their own AI key, so there is no shared server cost. The same code can later switch SQLite for Postgres and run in Docker for many users.

## Who does what

| Job | Done by | Tokens |
|---|---|---|
| Fetch jobs on a schedule | Python | none |
| Remove duplicates and expired postings | Python | none |
| First filter: keywords, city, experience band, CTC | Python | none |
| Store profile, jobs, applications, activity log | SQLite | none |
| Count behaviour for drift detection | Python | none |
| All dashboard charts and stats | Python + frontend | none |
| Read the resume once, build the profile | AI | one time |
| Score and explain matches (shortlist only, cached) | AI | per new shortlisted job |
| Tailor a resume | AI, on click | per request |
| Draft an outreach message | AI, on click | per request |
| Word the drift suggestion | AI | small |

## AI connector

One small interface, many providers:

```python
class AIProvider:
    def complete(self, system: str, prompt: str, schema: dict | None = None) -> AIResult: ...
# AIResult carries text, parsed JSON, tokens_in, tokens_out, model, cost_estimate
```

Every call writes a row to `ai_calls (ts, feature, provider, model, tokens_in, tokens_out, cost, job_id)`. The AI usage screen reads from that table. Before each call the connector checks the daily budget and stops if it is spent.

Weak local models: every structured answer is validated against a JSON schema and retried once; if it still fails, the job is marked "needs a stronger model" instead of guessing.

## Source adapters

```python
class JobSource:
    name: str
    needs_login: bool  # must be False for anything the agent runs on its own
    def search(self, profile, prefs) -> list[RawJob]: ...
    def normalize(self, raw) -> Job: ...
```

Planned adapters: web search (like the existing daily agent), company career pages, optional read-only job-alert email. Adding a site such as StepStone means one new file. Sites whose terms ban automation (LinkedIn, Naukri) are never searched by the agent.

## Planned tables

`profile`, `profile_facts` (each fact with its source), `preferences`, `jobs`, `job_scores`, `applications`, `resumes`, `resume_questions`, `outreach`, `activity_log`, `ai_calls`, `settings`.

API keys live in the OS keychain (or a local `.env` excluded from git), never in the browser and never in the database.
