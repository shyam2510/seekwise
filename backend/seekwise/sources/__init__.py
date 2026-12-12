"""Job sources as small plug-in adapters.

Every adapter turns a site's data into `RawJob`s. Rules for adding one:
  * It must use an official API, the AI provider's own web search, or public pages meant to be read.
  * `needs_login` must be False for anything the agent runs on its own.
  * Sites whose terms forbid bots (LinkedIn, Naukri, ...) are never opened by Seekwise;
    a search result pointing there is kept with its summary, and the user opens it.
"""
from __future__ import annotations

import hashlib
import html
import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Callable

import httpx

USER_AGENT = "Seekwise/0.2 (personal job-search assistant; https://github.com/)"


@dataclass
class RawJob:
    source: str
    source_id: str
    title: str
    company: str
    city: str | None = None
    mode: str | None = None
    url: str | None = None
    apply_url: str | None = None
    description: str = ""
    posted_at: str | None = None
    ctc_min_lpa: float | None = None
    ctc_max_lpa: float | None = None
    company_kind: str | None = None


def strip_html(s: str | None) -> str:
    s = html.unescape(s or "")
    s = re.sub(r"<(br|/p|/li|/h\d)\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"<li[^>]*>", "\n- ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t\r\f\v]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n", s).strip()



class UnsafeURL(httpx.HTTPError):
    pass


def check_public_url(url: str) -> None:
    """Job links come from the web. Refuse anything that points into the user's own network
    (router pages, localhost services, cloud metadata) and anything that isn't http(s)."""
    import ipaddress
    import socket
    from urllib.parse import urlsplit

    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise UnsafeURL(f"Not a web link: {url[:80]}")
    host = parts.hostname
    try:
        infos = socket.getaddrinfo(host, parts.port or (443 if parts.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        return                                  # unknown name: the request itself will fail
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if not ip.is_global:
            raise UnsafeURL(f"Refused a link into a private network: {host}")


def http_client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    """Client for opening job pages. Every request and every redirect hop is checked with check_public_url."""
    hooks = {"request": [lambda req: check_public_url(str(req.url))]} if transport is None else {}
    return httpx.Client(timeout=httpx.Timeout(25.0, connect=10.0), headers={"User-Agent": USER_AGENT}, follow_redirects=True,
                        max_redirects=5, transport=transport, event_hooks=hooks)


# ---------------- web search through the user's AI ----------------

COUNTRY_NAMES = {"in": "India", "de": "Germany", "gb": "the United Kingdom", "us": "the United States"}

SEARCH_PROMPT = """Search the web for job openings that are open right now.

Role: {role}
Where: {where}
Posted: only postings published in the last {days} (today is {today}).

Prefer the company's own careers page or its official job-board link (Workday, Greenhouse, Lever, SuccessFactors, iCIMS and similar).
Use job sites such as LinkedIn, Naukri or Indeed only when no company link exists.
Only include real postings you found in the search results. Never guess a link.

Answer with a JSON array only, up to {limit} items, each:
{{"title": "...", "company": "...", "location": "...", "url": "link to the posting",
  "posted": "YYYY-MM-DD, or as shown, e.g. 3 days ago", "snippet": "1-2 sentences: experience asked, key skills, salary if shown"}}"""

_MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def parse_posted(text: str | None, today: date | None = None) -> str | None:
    """'2026-12-01', '3 days ago', 'yesterday', '2 weeks ago', 'Dec 1, 2026' -> ISO date, or None if unknown."""
    if not text:
        return None
    t = str(text).strip().lower()
    today = today or date.today()
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", t)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
        except ValueError:
            return None
    if "just now" in t or "today" in t or re.search(r"\d+\s*(hour|hr|minute|min)s?\s*ago", t):
        return today.isoformat()
    if "yesterday" in t:
        return (today - timedelta(days=1)).isoformat()
    m = re.search(r"(\d+)\+?\s*(day|week|month)s?\s*ago", t)
    if m:
        n, unit = int(m.group(1)), m.group(2)
        return (today - timedelta(days=n * {"day": 1, "week": 7, "month": 30}[unit])).isoformat()
    m = re.search(r"([a-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})", t) or re.search(r"(\d{1,2})\s+([a-z]{3})[a-z]*\.?,?\s+(\d{4})", t)
    if m:
        a, b, y = m.groups()
        mon, day = (a, b) if a.isalpha() else (b, a)
        if mon[:3] in _MONTHS:
            try:
                return date(int(y), _MONTHS[mon[:3]], int(day)).isoformat()
            except ValueError:
                return None
    return None


def _page_text(c: httpx.Client, url: str) -> tuple[str | None, str]:
    """Open one posting. Returns (final_url, text); final_url None means the link is broken."""
    try:
        r = c.get(url)
    except Exception:
        return None, ""
    if r.status_code >= 400:
        return None, ""
    body = re.sub(r"<(script|style|nav|footer|header)[^>]*>.*?</\1>", " ", r.text, flags=re.S | re.I)
    return str(r.url), strip_html(body)[:12000]


def web_jobs(c: httpx.Client, ai, prefs: dict[str, Any], log: Callable[[str], None]) -> list[RawJob]:
    """Find postings with the AI's web search, then open each link to check it and read the description."""
    days = int(prefs.get("posted_within_days") or 30)
    days_txt = "24 hours" if days <= 1 else f"{days} days"
    country = COUNTRY_NAMES.get(prefs.get("country") or "in", "India")
    cities = [x for x in prefs.get("cities") or [] if x and x.lower() != "remote"]
    remote = any((x or "").lower() == "remote" for x in prefs.get("cities") or [])
    where = (", ".join(cities) + f", {country}") if cities else country
    if remote:
        where += f" (remote roles in {country} too)"
    roles = [r for r in prefs.get("roles") or [] if r][:3]
    if not roles:
        log("Add the roles you want under Settings, What you're looking for, so I know what to search for.")
        return []
    cutoff = (date.today() - timedelta(days=days)).isoformat()
    out: list[RawJob] = []
    seen: set[str] = set()
    broken = old = 0
    for role in roles:
        prompt = SEARCH_PROMPT.format(role=role, where=where, days=days_txt, today=date.today().isoformat(), limit=15)
        try:
            text, _sources = ai.web_search_any("Job search (web)", prompt)
        except Exception as e:
            log(f"Web search for '{role}' failed: {e}")
            if e.__class__.__name__ == "QuotaError":
                break  # the same limit applies to the other roles; don't burn more requests
            continue
        try:
            from ..ai import extract_json
            items = extract_json(text)
        except Exception:
            log(f"Web search for '{role}' gave an answer I couldn't read. I'll try again next run.")
            continue
        if isinstance(items, dict):
            items = items.get("jobs") or items.get("results") or []
        found = 0
        for it in items if isinstance(items, list) else []:
            if not isinstance(it, dict):
                continue
            url = str(it.get("url") or "").strip()
            title = str(it.get("title") or "").strip()
            if not url.startswith("http") or not title or url in seen:
                continue
            seen.add(url)
            posted = parse_posted(it.get("posted"))
            if posted and posted < cutoff:
                old += 1
                continue
            desc = str(it.get("snippet") or "")
            final = url
            if not any(h in url for h in BLOCKED_HOSTS):   # never open LinkedIn, Naukri and similar
                final, page = _page_text(c, url)
                if final is None:
                    broken += 1
                    continue
                desc = f"{desc}\n{page}" if page else desc
            out.append(RawJob("Web search", f"web:{hashlib.sha1(url.encode()).hexdigest()[:16]}", title[:160],
                              str(it.get("company") or "Company not stated").strip()[:120], str(it.get("location") or "").strip() or None,
                              None, final, final, desc.strip(), posted))
            found += 1
        log(f"Web search for '{role}' in {where}: {found} postings from the last {days_txt}.")
    if broken or old:
        log(f"Skipped {broken} links that didn't open and {old} postings older than {days_txt}.")
    return out


# ---------------- a link (or text) the user pasted ----------------

BLOCKED_HOSTS = ("linkedin.com", "naukri.com", "indeed.", "glassdoor.", "instahyre.com", "foundit.in")


def pasted(c: httpx.Client, url: str | None, text: str | None) -> tuple[RawJob | None, str]:
    """Read one posting the user chose. Never logs in. If a site blocks reading, ask for the text."""
    body = (text or "").strip()
    page_title = ""
    if url and not body:
        if any(h in url for h in BLOCKED_HOSTS):
            return None, "That site doesn't allow reading its pages automatically. Open the posting, copy the job description and paste it here with the link."
        try:
            r = c.get(url)
            r.raise_for_status()
            m = re.search(r"<title[^>]*>(.*?)</title>", r.text, re.S | re.I)
            page_title = html.unescape(m.group(1)).strip() if m else ""
            body = strip_html(re.sub(r"<(script|style|nav|footer|header)[^>]*>.*?</\1>", " ", r.text, flags=re.S | re.I))[:12000]
        except Exception as e:
            return None, f"Couldn't read that page ({e.__class__.__name__}). Paste the job description text instead."
    if len(body) < 80:
        return None, "Paste the job description text (at least a few lines) so I can score it."
    first = page_title or next((l.strip() for l in body.splitlines() if 5 < len(l.strip()) < 120), "Pasted job")
    title, company = first, ""
    m = re.match(r"(.+?)\s+(?:at|@|-|–|\|)\s+(.+?)(?:\s*[|\-–].*)?$", first)
    if m:
        title, company = m.group(1).strip(), m.group(2).strip()
    return RawJob("Pasted by you", "paste:" + hashlib.sha1(((url or "") + body[:400]).encode()).hexdigest()[:16], title[:140], company or "Company not detected",
                  None, None, url, url, body), "ok"
