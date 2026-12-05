# Seekwise: your job-search agent, on your own laptop

Seekwise is a local-first, bring-your-own-AI job-search agent with a dashboard. You give it your resume once. It finds roles that fit, explains why, tailors your resume for each role without inventing anything, drafts outreach messages, and tracks every application. You stay in control: **the agent prepares, you press Submit.**

Built for job seekers in India first (CTC in lakhs, notice periods, Indian cities), and usable anywhere.

## Status

| Part | State |
|---|---|
| Dashboard frontend | Prototype, runs on demo data |
| Python backend, agent, AI connector | Planned, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Idea tracker | [docs/IDEAS.md](docs/IDEAS.md) |

## Run the prototype

No install needed. Open `frontend/index.html` in any modern browser.

Or serve it locally:

```bash
python3 -m http.server 8000 --directory frontend
# then open http://localhost:8000
```

## Screens

- **Overview**: today's goal, the search funnel, activity, match quality, top cities, and a nudge when your applications drift from your stated goal.
- **Job feed**: matches with a score, the reasons, missing skills, CTC, notice period and source.
- **Resume studio**: your master profile next to a version tailored to one role. Every line shows where it came from. Gaps become questions, never invented lines.
- **Applications**: a board from saved to offer.
- **Outreach**: LinkedIn notes kept under 200 characters, for you to send yourself.
- **Agent log**: everything the agent did, with time and token cost.
- **AI usage**: tokens and estimated cost by feature and by day, against your daily budget.
- **Settings**: AI provider and model, daily goal, preferences, sources, optional email.

## What Seekwise will never do

Transparency is a feature, not a footnote.

- **It never asks for or stores your passwords**, and never stores login sessions for job sites.
- **It never runs bots on sites that forbid them.** LinkedIn and Naukri are not searched automatically, because their terms ban it and your account could be restricted. You can still bring those jobs in yourself (paste a link; a browser extension is planned).
- **It never submits an application for you.** It fills in what it can on the company's own career portal and stops at Submit.
- **It never adds a skill or experience you did not confirm.** If a role asks for something your resume lacks, it asks you.
- **Email access is optional**, read-only, limited to job-related emails, and can be disconnected at any time in Settings.
- **Your data stays on your machine** in a local SQLite file. The only thing that leaves it is what is sent to the AI provider you choose. With a local model, nothing leaves at all.

## Bring your own AI

OpenAI, Google Gemini, Anthropic Claude, or a local model through Ollama or LM Studio. You add the key or the local address in Settings. Every AI call is logged with its token count, and a daily budget stops the agent when it is reached.

## Licence

Code: MIT. Bundled fonts (Bricolage Grotesque, Figtree): SIL Open Font License 1.1.
