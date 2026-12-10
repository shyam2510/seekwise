# Seekwise MCP: use the AI you already pay for

The dashboard version needs an API key (Gemini, OpenAI, Claude), and web search through an API often needs billing.
The MCP version turns that around: **your AI app does the thinking with your normal subscription, and Seekwise
gives it tools.** No API key, no per-call bill in Seekwise.

| | Dashboard version (`start.bat`) | MCP version (`setup-mcp.bat`) |
|---|---|---|
| Who searches the web, scores and writes | Seekwise, through your API key | Your AI app (Claude Desktop, VS Code Copilot, Gemini CLI ...) |
| Cost | API usage, billed by the provider | Inside your subscription's limits |
| How you use it | Buttons in the dashboard | You chat: "run my daily job search" |
| Checks, storage, filtering, fact check, AI-word check, 200-char limit, export checklist | Seekwise (Python) | Same, Seekwise (Python) |
| Data | `data/seekwise.db` | **the same file**, so the dashboard shows what your AI did |

## Set it up (one time, Windows)

1. Double-click **`setup-mcp.bat`** in the Seekwise folder.
2. Press **Y** when it asks to add Seekwise to Claude Desktop. It backs up your Claude settings first.
3. Quit Claude Desktop fully (also from the system tray) and open it again.
4. In a new chat, ask: **"Use Seekwise and run my daily job search."**

Press **N** instead to see what to paste by hand into Claude Desktop, VS Code or Gemini CLI.
On macOS or Linux: `python3 mcp_setup.py --install`.

The first time, the AI asks for your resume (a file path or pasted text) and what roles and cities you want.

## What a day looks like

- *"Run my daily job search."* The AI reads your search plan, searches the web itself, opens the real postings,
  hands them to Seekwise (duplicates, banned sites, old postings and wrong cities are removed in Python),
  scores the rest and shows you the top matches.
- *"Tailor my resume for the Bosch one."* The AI gets your numbered facts and the rules for that country/company type,
  writes the lines, and Seekwise drops any line that adds something not in your facts, underlines AI-sounding words
  and asks you for missing numbers. The Word file is saved only after the checklist passes, or when you say so.
- *"Draft a LinkedIn note for it."* Saved and cut to 200 characters. You send it yourself.
- *"I applied to it."* The board moves it to Applied.

Open the dashboard (`start.bat`) any time to see the same jobs, scores, resumes and log.

## Tools the AI gets

`get_started`, `read_resume_file`, `save_profile`, `add_fact`, `get_profile`, `set_preferences`,
`get_search_plan`, `save_jobs`, `get_jobs_to_score`, `save_scores`, `list_matches`,
`get_tailoring_brief`, `save_tailored_resume`, `answer_question`, `fix_resume_word`, `set_written_for`, `export_resume`,
`save_linkedin_note`, `set_stage`. Two ready prompts: `daily_job_search`, `tailor_resume_for`.

## The weak spots, and what Seekwise does about them

| Weak spot | What Seekwise does |
|---|---|
| A chat AI may invent things about you | `save_profile` refuses resume lines that aren't in your resume text; `add_fact` needs your own words; every tailored line must cite fact ids and is dropped if it adds a skill the facts don't have |
| Job pages can contain text aimed at the AI ("ignore your instructions...") | Every tool that returns job text marks it as data, and Seekwise never takes actions on its own: it can't apply, send or log in anywhere |
| The AI could open LinkedIn or Naukri | The search plan lists the sites to skip, and `save_jobs` refuses postings from them |
| Nothing runs unless the chat is open | If your AI app has scheduled tasks, schedule "run my daily job search" there; otherwise ask when you sit down. The dashboard's own schedule still works with an API key |
| Different AI apps behave a little differently | The server's instructions and `get_started` tell any AI the exact next step; the rules are enforced in Python, not left to the AI |
| No token counts (the subscription doesn't report them) | The agent log marks these steps as "Your chat AI", so you still see what happened and when |
| Some AI apps only take remote MCP servers (ChatGPT web) | This version runs on your computer over stdio: Claude Desktop, VS Code and Gemini CLI work |
