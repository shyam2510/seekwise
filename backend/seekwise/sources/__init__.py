"""Job sources as small plug-in adapters.

Every adapter turns a site's data into `RawJob`s. Rules for adding one:
  * It must use an official/public API or public listing meant to be read.
  * `needs_login` must be False for anything the agent runs on its own.
  * Sites whose terms forbid bots (LinkedIn, Naukri, ...) never get an adapter;
    users bring those jobs in with "Paste a link" instead.
"""
from __future__ import annotations

import hashlib
import html
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Iterable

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
    extra: dict[str, Any] = field(default_factory=dict)


def strip_html(s: str | None) -> str:
    s = html.unescape(s or "")
    s = re.sub(r"<(br|/p|/li|/h\d)\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"<li[^>]*>", "\n- ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t\r\f\v]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n", s).strip()


def iso_from_ms(ms: Any) -> str | None:
    try:
        return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).date().isoformat()
    except Exception:
        return None


def http_client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(timeout=httpx.Timeout(25.0, connect=10.0), headers={"User-Agent": USER_AGENT}, follow_redirects=True, transport=transport)


# ---------------- company career pages (public ATS job-board APIs) ----------------

def greenhouse(c: httpx.Client, slug: str) -> list[RawJob]:
    r = c.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", params={"content": "true"})
    r.raise_for_status()
    d = r.json()
    company = d.get("company_name") or slug.replace("-", " ").title()
    out = []
    for j in d.get("jobs", []):
        loc = (j.get("location") or {}).get("name")
        out.append(RawJob("Company career page", f"gh:{slug}:{j.get('id')}", j.get("title", ""), company, loc, None,
                          j.get("absolute_url"), j.get("absolute_url"), strip_html(j.get("content")), (j.get("updated_at") or "")[:10] or None))
    return out


def lever(c: httpx.Client, slug: str) -> list[RawJob]:
    r = c.get(f"https://api.lever.co/v0/postings/{slug}", params={"mode": "json"})
    r.raise_for_status()
    out = []
    for j in r.json():
        cat = j.get("categories") or {}
        wt = (j.get("workplaceType") or "").lower()
        mode = {"remote": "Remote", "hybrid": "Hybrid", "onsite": "Onsite", "on-site": "Onsite"}.get(wt)
        desc = (j.get("descriptionPlain") or "") + "\n" + "\n".join(
            f"{l.get('text', '')}: {strip_html(l.get('content'))}" for l in j.get("lists") or [])
        out.append(RawJob("Company career page", f"lv:{slug}:{j.get('id')}", j.get("text", ""), slug.replace("-", " ").title(),
                          cat.get("location"), mode, j.get("hostedUrl"), j.get("applyUrl"), desc.strip(), iso_from_ms(j.get("createdAt"))))
    return out


def ashby(c: httpx.Client, slug: str) -> list[RawJob]:
    r = c.get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}", params={"includeCompensation": "true"})
    r.raise_for_status()
    out = []
    for j in r.json().get("jobs", []):
        mode = "Remote" if j.get("isRemote") else {"Hybrid": "Hybrid", "OnSite": "Onsite", "Remote": "Remote"}.get(j.get("workplaceType") or "")
        out.append(RawJob("Company career page", f"ab:{slug}:{j.get('id')}", j.get("title", ""), slug.replace("-", " ").title(),
                          j.get("location"), mode, j.get("jobUrl"), j.get("applyUrl"), j.get("descriptionPlain") or strip_html(j.get("descriptionHtml")),
                          (j.get("publishedAt") or "")[:10] or None))
    return out


def smartrecruiters(c: httpx.Client, slug: str) -> list[RawJob]:
    r = c.get(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings", params={"limit": 100})
    r.raise_for_status()
    out = []
    for j in r.json().get("content", []):
        loc = j.get("location") or {}
        mode = "Remote" if loc.get("remote") else None
        url = f"https://jobs.smartrecruiters.com/{slug}/{j.get('id')}"
        dept = (j.get("department") or {}).get("label") or ""
        out.append(RawJob("Company career page", f"sr:{slug}:{j.get('id')}", j.get("name", ""), (j.get("company") or {}).get("name") or slug,
                          loc.get("city"), mode, url, url, f"{dept}. {(j.get('function') or {}).get('label') or ''}",
                          (j.get("releasedDate") or "")[:10] or None))
    return out


ATS: dict[str, Callable[[httpx.Client, str], list[RawJob]]] = {
    "greenhouse": greenhouse, "lever": lever, "ashby": ashby, "smartrecruiters": smartrecruiters,
}


def career_pages(c: httpx.Client, companies: Iterable[str], log: Callable[[str], None]) -> list[RawJob]:
    out: list[RawJob] = []
    for entry in companies:
        entry = entry.strip()
        if not entry or ":" not in entry:
            continue
        kind, slug = [x.strip() for x in entry.split(":", 1)]
        fn = ATS.get(kind.lower())
        if not fn:
            log(f"Skipped '{entry}': unknown career-page type. Use greenhouse:, lever:, ashby: or smartrecruiters:.")
            continue
        try:
            jobs = fn(c, slug)
            out.extend(jobs)
        except httpx.HTTPStatusError as e:
            log(f"Career page '{entry}' answered {e.response.status_code}. Check the company name in Settings.")
        except Exception as e:  # network, JSON
            log(f"Could not read career page '{entry}': {e}")
    return out


# ---------------- Adzuna: official job-search API with India coverage ----------------

def adzuna(c: httpx.Client, app_id: str, app_key: str, country: str, roles: list[str], cities: list[str], log: Callable[[str], None]) -> list[RawJob]:
    out: list[RawJob] = []
    roles = [r for r in roles if r][:3] or ["software"]
    wheres = [w for w in cities if w and w.lower() != "remote"][:3] or [""]
    for what in roles:
        for where in wheres:
            params = {"app_id": app_id, "app_key": app_key, "what": what, "results_per_page": 50, "max_days_old": 21, "content-type": "application/json"}
            if where:
                params["where"] = where
            try:
                r = c.get(f"https://api.adzuna.com/v1/api/jobs/{country}/search/1", params=params)
                r.raise_for_status()
            except Exception as e:
                log(f"Adzuna search '{what}' in {where or 'all cities'} failed: {e}")
                continue
            for j in r.json().get("results", []):
                smin, smax = j.get("salary_min"), j.get("salary_max")
                to_lpa = (lambda v: round(v / 1e5, 1)) if country == "in" else (lambda v: None)
                out.append(RawJob("Adzuna", f"az:{j.get('id')}", strip_html(j.get("title")), (j.get("company") or {}).get("display_name") or "Unknown company",
                                  (j.get("location") or {}).get("display_name"), None, j.get("redirect_url"), j.get("redirect_url"),
                                  strip_html(j.get("description")), (j.get("created") or "")[:10] or None,
                                  to_lpa(smin) if smin else None, to_lpa(smax) if smax else None))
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
