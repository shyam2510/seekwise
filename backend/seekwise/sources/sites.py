"""Job sites the user can choose to search, and what Seekwise may do with each.

  rule "open": Seekwise opens the posting to check it is real and read the full text (company career pages).
  rule "link": job boards whose terms forbid bots. The AI's web search may find their postings, but Seekwise
               never opens or crawls their pages: it keeps the search result's short summary and the link,
               and the user opens it themselves.

Anything the user types that isn't in the list is treated as "link", the safe choice.
"""
from __future__ import annotations

import re
from typing import Any

CAREER_PAGES = "Company career pages"

SITES: list[dict[str, Any]] = [
    {"name": CAREER_PAGES, "domain": None, "rule": "open", "region": "all"},
    {"name": "LinkedIn", "domain": "linkedin.com", "rule": "link", "region": "all"},
    {"name": "Indeed", "domain": "indeed.", "rule": "link", "region": "all"},
    {"name": "Glassdoor", "domain": "glassdoor.", "rule": "link", "region": "all"},
    {"name": "Naukri", "domain": "naukri.com", "rule": "link", "region": "in"},
    {"name": "foundit (Monster India)", "domain": "foundit.in", "rule": "link", "region": "in"},
    {"name": "Instahyre", "domain": "instahyre.com", "rule": "link", "region": "in"},
    {"name": "Shine", "domain": "shine.com", "rule": "link", "region": "in"},
    {"name": "Hirist", "domain": "hirist.", "rule": "link", "region": "in"},
    {"name": "Cutshort", "domain": "cutshort.io", "rule": "link", "region": "in"},
    {"name": "Internshala", "domain": "internshala.com", "rule": "link", "region": "in"},
    {"name": "Wellfound (AngelList)", "domain": "wellfound.com", "rule": "link", "region": "all"},
    {"name": "StepStone", "domain": "stepstone.", "rule": "link", "region": "de"},
    {"name": "XING", "domain": "xing.com", "rule": "link", "region": "de"},
    {"name": "Arbeitsagentur Jobbörse", "domain": "arbeitsagentur.de", "rule": "link", "region": "de"},
    {"name": "Monster", "domain": "monster.", "rule": "link", "region": "all"},
    {"name": "Totaljobs", "domain": "totaljobs.com", "rule": "link", "region": "gb"},
]
_BY_NAME = {s["name"].lower(): s for s in SITES}

# every known job board: never opened, whether or not the user picked it
BOARD_HOSTS: tuple[str, ...] = tuple(s["domain"] for s in SITES if s["domain"])

DOMAIN_RX = re.compile(r"^(?:https?://)?(?:www\.)?([a-z0-9-]+(?:\.[a-z0-9-]+)+)/?$", re.I)


def describe(name: str) -> dict[str, Any]:
    """Catalog entry for a chosen site, or a link-only entry for something the user typed."""
    name = (name or "").strip()
    known = _BY_NAME.get(name.lower())
    if known:
        return dict(known)
    m = DOMAIN_RX.match(name)
    return {"name": name, "domain": m.group(1).lower() if m else None, "rule": "link", "region": "all", "custom": True}


def chosen(prefs: dict[str, Any]) -> list[dict[str, Any]]:
    return [describe(n) for n in (prefs.get("job_sites") or [CAREER_PAGES]) if str(n).strip()]


def link_only_hosts(prefs: dict[str, Any]) -> tuple[str, ...]:
    """Hosts Seekwise must not open: all known boards plus any site the user typed in."""
    extra = tuple(s["domain"] for s in chosen(prefs) if s["rule"] == "link" and s.get("domain"))
    return BOARD_HOSTS + extra


def is_link_only(url: str | None, prefs: dict[str, Any]) -> bool:
    u = (url or "").lower()
    return any(h in u for h in link_only_hosts(prefs))


def prompt_lines(prefs: dict[str, Any]) -> str:
    """The 'where to search' part of the web-search prompt."""
    sites = chosen(prefs)
    boards = [s for s in sites if s["name"] != CAREER_PAGES]
    careers = any(s["name"] == CAREER_PAGES for s in sites)
    parts = []
    if boards:
        names = ", ".join(f"{s['name']} ({s['domain'].rstrip('.')})" if s.get("domain") else s["name"] for s in boards)
        parts.append(f"Look on these job sites: {names}. Use only what the search results show about their postings.")
    if careers or not boards:
        parts.append("Also look for the same jobs on the company's own careers page or its official job-board link "
                     "(Workday, Greenhouse, Lever, SuccessFactors, iCIMS and similar), and prefer that link when it exists.")
    return "\n".join(parts)


def catalog(country: str | None = None) -> list[dict[str, Any]]:
    """Sites to suggest, the user's market first."""
    c = (country or "in").lower()
    return sorted(SITES, key=lambda s: (s["name"] != CAREER_PAGES, s["region"] not in (c, "all"), s["region"] != c))
