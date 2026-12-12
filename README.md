# Seekwise: search wisely for your next job

Seekwise is a local-first, bring-your-own-AI job-search agent with a dashboard. You give it your resume once. Every day it looks for roles that fit, filters them without spending a single token, scores the shortlist with the AI you choose, tailors your resume for a role **without inventing anything**, drafts LinkedIn notes, and keeps an application board up to date. It also notices when what you apply to drifts from what you said you wanted, and asks you before changing course.

You stay in control: **the agent prepares, you press Submit.**

Built for job seekers in India first (CTC in lakhs, notice periods, Indian cities and spellings), and usable anywhere (the job market is a setting).

![Overview](docs/screenshot-overview.png)

## Run it

You need **Python 3.10 or newer**.

**Windows:** double-click `start.bat`. The first time it creates a private Python environment and installs what it needs; after that it just starts. Your browser opens at http://localhost:8000.

**macOS / Linux:**

```bash
./start.sh
```

**By hand, anywhere:**

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

The first screen is a five-step setup: your resume, what you're looking for, your AI, optional email, and your daily goal. Then press **Run the agent now**. Automatic runs are off until you choose days and a time (in setup or Settings); they happen while the Seekwise window is open.

**Just want to look?** Open `frontend/index.html` directly in a browser. With no backend it shows fictional demo data.


## Two ways to run it

| File | What it does | How often |
|---|---|---|
| `start.bat` (`start.sh` on macOS/Linux) | Opens the dashboard: tracker board, charts, resume studio, settings. In the dashboard version it also runs the agent with your API key. | Whenever you want to look or act |
| `setup-mcp.bat` | One-time setup for the MCP version: installs, checks the server, prints the block to paste into your AI app. Changes no settings. | Once |

With the MCP version you still use the dashboard to see and act on everything. It doesn't need to stay open: your AI app starts the Seekwise server by itself when it needs it, and both use the same data.


- **Dashboard version** (`start.bat`): Seekwise calls the AI through your API key (Gemini, OpenAI, Claude or a local model) and you work in the dashboard.
- **MCP version** (`setup-mcp.bat`): your AI app (Claude Desktop, VS Code, Gemini CLI) does the searching and writing with your normal subscription, and calls Seekwise's tools for storage, filtering, the fact check and the resume rules. Same data, so the dashboard shows it all. See [docs/MCP.md](docs/MCP.md).

## Connect the MCP version

```mermaid
flowchart LR
  A["1. Double-click<br/>setup-mcp.bat"] --> B["2. Copy the block<br/>it prints"]
  B --> C["3. Claude: Settings → Desktop app<br/>→ Extensions → Edit config"]
  C --> D["4. Paste, save,<br/>quit Claude fully"]
  D --> E["5. Reopen Claude:<br/>seekwise is listed"]
```

1. **Install.** Double-click `setup-mcp.bat`. It installs what Seekwise needs, checks the server (`Seekwise MCP is ready: 19 tools`) and prints the block to paste, with your folder's paths filled in. It does not change any settings.
2. **Copy** the Claude Desktop block. It looks like this (your paths may differ):

   ```json
   {
     "mcpServers": {
       "seekwise": {
         "command": "D:\\Seekwise\\.venv\\Scripts\\python.exe",
         "args": ["D:\\Seekwise\\run_mcp.py"]
       }
     }
   }
   ```
3. **Quit Claude fully first** (right-click the Claude icon in the system tray → Quit). Claude rewrites this file while it runs, so an edit made while it is open can be lost. Then **open the config file:** in Claude it is Settings → Desktop app → Extensions → **Edit config**, so note the file it shows you, quit Claude, and open that file in Notepad. On the Microsoft Store build it is `%LOCALAPPDATA%\Packages\Claude_<letters>\LocalCache\Roaming\Claude\claude_desktop_config.json`.
4. **Paste and save.** If the file is empty or `{}`, replace everything with the block. If it has other settings, put the `"mcpServers": {...},` part right after the first `{` (note the comma at the end). If it already has an `"mcpServers"` section, add only the `"seekwise": {...}` part inside it.
5. **Open Claude again** and check **Local MCP servers** on the same Extensions page. Then ask: *"Use Seekwise and run my daily job search."*

VS Code and Gemini CLI: `setup-mcp.bat` prints their blocks too. macOS/Linux: `pip install -r requirements-mcp.txt`, then `python3 mcp_setup.py`. More in [docs/MCP.md](docs/MCP.md).

## Bring your own AI

| Provider | What you need |
|---|---|
| Demo mode | Nothing. Rule-based scoring and tailoring, zero tokens. Good for a first look. |
| OpenAI | API key |
| Google Gemini | API key |
| Anthropic Claude | API key |
| Ollama / LM Studio | The app running locally. Free, and nothing leaves your computer. |
| Any OpenAI-compatible endpoint | Its address (set provider to `custom` via the API) |

You don't pick models: when you save your key, Seekwise asks the provider which models exist and chooses a fast one for scoring and a stronger one for writing. If a model is retired, it switches by itself. API keys go into your operating system's keychain (Windows Credential Manager, macOS Keychain), never into the browser or the database.

## Where jobs come from

| Source | How | Login needed |
|---|---|---|
| Web search | Seekwise asks your AI to search the web (Gemini uses Google Search; OpenAI and Claude use their own web search) for your roles and cities, posted in the last 24 hours, 7 days or 30 days (you choose, default 30). It prefers the company's own careers page and opens each link to check the posting is real and read the full description. | No |
| Links you paste | Any posting you choose. For LinkedIn and Naukri, paste the description text with the link. | No |
| Job emails (optional) | Read-only. Updates the board when a company confirms an application or invites you to an interview. Your email address plus an app password. | App password, stored in the keychain |

Web search needs Gemini, OpenAI or Claude. With a local model or in demo mode, paste links instead.

## What Seekwise will never do

- **Never asks for or stores your passwords for job sites**, and never keeps login sessions for them.
- **Never runs bots on sites that forbid them.** LinkedIn and Naukri are not searched automatically, because their terms ban it and your account could be restricted. Paste links instead.
- **Never submits an application.** It tailors the resume, opens the company's own form, and you press Submit.
- **Never adds a skill or experience you didn't confirm.** Every tailored line cites the facts it came from; lines that can't be traced are dropped. Gaps become questions to you.
- **Email is optional and read-only**: the inbox is opened read-only, only job-related emails are looked at, nothing else is stored, and disconnecting deletes the access.
- **Your data stays on your machine** in `data/seekwise.db`. The only thing that leaves it is what is sent to the AI provider you pick. With a local model, nothing leaves at all. Export or delete everything from Settings.

## How it works

```
 Daily run (scheduler or "Run the agent now")
   1. Search     web search through your AI, links opened to check  AI + Python
   2. Clean      de-duplicate across sources, expire old postings  Python
   3. Filter     city, experience band, CTC, keywords, blacklist   Python   (no tokens)
   4. Score      shortlist only, cached per profile version        AI       (logged, budgeted)
   5. Direction  compare applications with stated goal             Python   (AI only words the nudge)
 On demand
   Tailor resume (fact-cited, validated) · Draft LinkedIn note (hard 200-char limit) · Read job emails
```

Every AI call is written to the `ai_calls` table with feature, model, tokens and estimated cost in rupees. A daily token budget stops the agent when it's reached. The **AI usage** page shows all of it.

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Every idea and decision from the planning: [docs/IDEAS.md](docs/IDEAS.md).

## Project layout

```
run.py                  start the app
start.bat / start.sh    one-click start
frontend/               dashboard (plain HTML/CSS/JS, no build step, works offline)
backend/seekwise/
  main.py               HTTP API + scheduler
  pipeline.py           the daily run
  matching.py           Python filter, skills, parsing for Indian postings
  ai/                   provider connector, token logging, budget, prompts
  sources/              web search, pasted links
  profile.py            resume -> facts with sources
  mcp_tools.py          the MCP version's tools (plain Python, tested)
  mcp_server.py         registers them for MCP clients (run_mcp.py starts it)
  resume_rules.py       AI-word check, Germany/India profiles, number questions, export checklist
  skills/resume_rules.md  the resume rule book the tailoring follows
  tailor.py             fact-cited tailoring, hallucination guard, Word export
  drift.py              direction-change detection
  outreach.py           LinkedIn notes
  emailwatch.py         optional read-only email
  dashboard.py          numbers for every chart
backend/tests/          pytest suite (fake AI and fake job boards, no network)
data/                   your database and settings (created on first run, git-ignored)
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest backend/tests -q
```

The tests cover the Python filter, de-duplication across sources, token logging and cost, the daily budget, JSON retry, all provider request shapes, the hallucination guard in tailoring, drift detection, the 200-character limit, the email classifier, and a full run through the API.

## Status and roadmap

Working now: everything above. Next ideas: a browser extension that sends a LinkedIn job you're viewing to Seekwise with one click, interview prep per job, PDF export, follow-up reminders, Docker and Postgres for a multi-user server.

## Licence

Code: MIT. Bundled fonts (Bricolage Grotesque, Figtree): SIL Open Font License 1.1.
