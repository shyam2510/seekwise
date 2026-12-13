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

Works with **Claude Desktop**, **VS Code (GitHub Copilot agent mode)** and **Gemini CLI**: any AI app that can start an MCP server on your computer.
ChatGPT can't be used yet: it only connects to MCP servers on the internet, and Seekwise runs on your computer.

```mermaid
flowchart LR
  A["1. Double-click<br/>setup-mcp.bat"] --> B["2. Pick your AI app<br/>(1, 2 or 3)"]
  B --> C["3. Close the app,<br/>open its config file"]
  C --> D["4. Paste the block,<br/>save"]
  D --> E["5. Open the app:<br/>seekwise is listed"]
```

1. **Run the setup.** Double-click `setup-mcp.bat` (macOS/Linux: `pip install -r requirements-mcp.txt`, then `python3 mcp_setup.py`). It installs what Seekwise needs, checks the server (`Seekwise MCP is ready: 19 tools`), asks which AI app you use, and prints the block to paste with your folder's paths filled in. **It changes no settings.**
2. **Pick your app** by typing 1, 2 or 3. You get only that app's block and steps.
3. **Close the app and open its config file.** Edit config files only while the app is closed; Claude in particular rewrites its file while it runs and can undo your edit.
4. **Paste the block and save.** If the file is empty, replace everything with the block. If it has other settings, keep them and add the Seekwise part next to them (see the example below).
5. **Open the app again**, check that seekwise is listed, start a new chat and ask: *"Use Seekwise and run my daily job search."*

### Where the config file is

| App | File | How to check it worked |
|---|---|---|
| Claude Desktop (Windows, Microsoft Store build) | `%LOCALAPPDATA%\Packages\Claude_<letters>\LocalCache\Roaming\Claude\claude_desktop_config.json` | Settings → Desktop app → Extensions → Local MCP servers |
| Claude Desktop (Windows, other installs) | `%APPDATA%\Claude\claude_desktop_config.json` | same |
| Claude Desktop (macOS) | `~/Library/Application Support/Claude/claude_desktop_config.json` | same |
| VS Code | `.vscode/mcp.json` in your project (or *MCP: Open User Configuration*) | Copilot Chat → Agent mode → tools button |
| Gemini CLI | `~/.gemini/settings.json` | run `gemini`, then `/mcp` |

Not sure which Claude file? In Claude open **Settings → Desktop app → Extensions → Edit config**: it shows you the file. Note it, quit Claude, then edit it.

### Example: adding Seekwise to a Claude file that already has settings

Paste the `"mcpServers"` part right after the first `{` and keep the comma after its closing `}`:

```json
{
  "mcpServers": {
    "seekwise": {
      "command": "D:\\Seekwise\\.venv\\Scripts\\python.exe",
      "args": ["D:\\Seekwise\\run_mcp.py"]
    }
  },
  "coworkUserFilesPath": "...the settings that were already there stay as they are..."
}
```

If the file already has an `"mcpServers"` section, add only the `"seekwise": {...}` part inside it.

### Daily runs in the MCP version

In first-time setup (step 3) or Settings → Your AI, pick **"Through my AI app"**. Seekwise then hides the API key fields and pauses its own schedule, because Seekwise can't start your AI app: the AI app calls Seekwise, not the other way round. To run every day, schedule the prompt *"Use Seekwise and run my daily job search."* in your AI app's scheduled tasks (Claude Desktop has them), or just ask when you sit down. Seekwise switches to this mode by itself the first time your AI app uses it.

### Usage limits

The AI work (searching, reading postings, scoring, writing) counts against your AI app's plan. A daily search reads many pages, so a free plan may run out after a run or two; Seekwise's Python filter and the per-run limit keep it as small as possible. More in [docs/MCP.md](docs/MCP.md).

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
| Job sites you pick | In Settings (and setup) you pick where to search from a list, or type any site. **Company career pages** are opened and checked. **Job boards** (LinkedIn, Naukri, Indeed, StepStone, XING, Glassdoor ...) are searched, but Seekwise never opens or logs into them: you get the search summary and the link, and open it yourself. Any site you type yourself is treated as a job board. The list is in `backend/seekwise/sources/sites.py`. | No |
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

## How Seekwise protects you

- **API keys and the email code** go into your system's keychain (Windows Credential Manager, macOS Keychain). Only if there is no keychain are they kept in `data/secrets.json`, readable only by your user. They are never written to the database, the logs or git (`data/` is in `.gitignore`).
- **The dashboard only answers on this computer.** It listens on `127.0.0.1`, refuses requests that don't name localhost (this blocks DNS-rebinding tricks), and refuses any change that doesn't come from its own page (another website open in your browser can't post to it).
- **Job links can't reach your own network.** Before Seekwise opens a posting, and on every redirect, it refuses links to localhost, your router or other private addresses, and anything that isn't `http(s)`. Only web links ever become buttons.
- **Text from job pages is treated as data.** The AI is told to ignore instructions inside postings, and Seekwise itself never acts on them: it can't apply, send, sign in or delete anything.
- **The MCP version only reads a resume from an ordinary folder.** It refuses hidden folders (`.ssh`, `.aws` ...) and app data, so a tricked AI can't make it read your private files.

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

The tests cover the Python filter, de-duplication across sources, token logging and cost, the daily budget, JSON retry, all provider request shapes, the hallucination guard in tailoring, drift detection, the 200-character limit, the email classifier, a full run through the API, the MCP tools over a real MCP connection, and the security guards (localhost-only, cross-site requests, private-network links, hidden folders).

## Status and roadmap

Working now: everything above. Next ideas: a browser extension that sends a LinkedIn job you're viewing to Seekwise with one click, interview prep per job, PDF export, follow-up reminders, Docker and Postgres for a multi-user server.

## Licence

Code: MIT. Bundled fonts (Bricolage Grotesque, Figtree): SIL Open Font License 1.1.
