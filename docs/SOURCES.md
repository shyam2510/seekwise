# Where jobs come from

## Web search (the main source)

Seekwise asks the AI you connected to search the web, once per role (up to three roles), for your cities:

- **Gemini** uses Google Search grounding. No extra key; the free tier includes a daily number of searches.
- **OpenAI** uses its `web_search` tool through the Responses API.
- **Claude** uses its server-side web search tool.

The prompt asks for postings from the last 24 hours, 7 days or 30 days (Settings, Where to look; default 30 days), prefers the company's own careers page or official job board, and asks for real links only.

Then Python checks every result:

1. Postings older than your window are dropped.
2. Each link is opened once. A link that doesn't open is dropped, which catches made-up results. The page text becomes the job description used for scoring.
3. Links to job boards (LinkedIn, Naukri, Indeed, Glassdoor, foundit, Instahyre, StepStone, XING and the rest of `sources/sites.py`, plus any site you typed in yourself) are **never opened**. Those results keep the search summary, and you open them yourself.

**Choosing sites.** Settings → Where to look → *Job sites to search*: pick from the list or type your own. The AI is asked to search those sites first; "Company career pages" also asks it to find the same job on the company's own site and prefer that link. To add a site to the list, add one line to `SITES` in `sources/sites.py` with its domain and rule (`open` only for sites whose terms allow it).
4. Duplicates are removed, then the usual filter (city, experience, CTC, keywords) runs before any scoring.

Each search is logged under AI usage as "Job search (web)".

With a local model (Ollama, LM Studio) or in demo mode there is no web search; paste links instead.

## Pasting a link

Works for any posting. For sites that don't allow automatic reading, open the posting, copy the description and paste it with the link.

## Job emails (optional)

Read-only IMAP: your email address and an app password (for Gmail, Google's app password page; 2-Step Verification must be on). The inbox is opened read-only, messages stay unread, and only job-related emails are looked at.
