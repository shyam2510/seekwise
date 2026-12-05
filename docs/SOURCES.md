# Job sources

## Company career pages

Many companies publish their openings through a hiring system with a public job-board API. Seekwise reads those directly, so you always apply on the company's own site.

In **Settings, Where to look, Companies to watch**, add one line per company:

| Hiring system | How to recognise it | Line to add |
|---|---|---|
| Greenhouse | Jobs page at `boards.greenhouse.io/NAME` or `job-boards.greenhouse.io/NAME` | `greenhouse:NAME` |
| Lever | Jobs page at `jobs.lever.co/NAME` | `lever:NAME` |
| Ashby | Jobs page at `jobs.ashbyhq.com/NAME` | `ashby:NAME` |
| SmartRecruiters | Jobs page at `jobs.smartrecruiters.com/NAME` | `smartrecruiters:NAME` |

To find out which one a company uses: open its careers page, click any job, and look at the address of the job page or of the Apply button.

If a company's name is wrong, the agent log says so after the next run ("answered 404"), and nothing else breaks.

Companies with their own in-house careers site (common for large Indian IT services firms) don't have a public API. Use Adzuna or paste the posting.

## Adzuna

A job-search engine with an official, free API that covers India (and Germany, the UK and more).

1. Create a free account at developer.adzuna.com and copy the **App ID** and **App key**.
2. In Settings, switch Adzuna on and paste both.
3. Set **Job market** under "What you're looking for" (India is `in`, Germany `de`).

Seekwise searches your first three roles in your first three cities, newest 21 days.

## Pasting a link

Works for any posting. For sites that don't allow automatic reading (LinkedIn, Naukri, Indeed, Glassdoor, foundit, Instahyre), open the posting, copy the description and paste it with the link. Seekwise never logs into these sites.

## Job emails (optional)

Read-only IMAP. For Gmail: turn on 2-step verification, create an app password (Google Account, Security, App passwords) and use it in Settings. The inbox is opened read-only, messages are fetched with PEEK so they stay unread, and only job-related emails are looked at.

## Writing a new adapter

Add a function to `backend/seekwise/sources/__init__.py` that returns a list of `RawJob`, and register it in `ATS` (for career pages) or call it from `pipeline.run`. Rules:

- Official or public APIs, or pages meant to be read. No logins.
- Never for sites whose terms forbid automated access.
- Add a test with a fake response in `backend/tests/`.
