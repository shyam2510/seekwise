"""Resume rules in code: the checkable parts of skills/resume_rules.md.

  * check_text      flags AI-sounding words and recruiter cliches, with a plain swap
  * detect_profile  guesses Germany / India service / India product from the job
  * number_questions  asks the user for a real number where a bullet has none
  * checklist       what must pass before the Word file is made

Nothing here rewrites the resume on its own. The user decides every swap.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

RULES_FILE = Path(__file__).parent / "skills" / "resume_rules.md"

# word (all forms listed) -> plain replacement ("" means: just cut it)
AI_WORDS: dict[str, str] = {
    "delve": "look at", "delved": "looked at", "delving": "looking at", "delves": "looks at",
    "leverage": "use", "leveraged": "used", "leveraging": "using", "leverages": "uses",
    "utilize": "use", "utilized": "used", "utilizing": "using", "utilise": "use", "utilised": "used", "utilising": "using",
    "pivotal": "important", "crucial": "important",
    "showcase": "show", "showcased": "showed", "showcasing": "showing",
    "foster": "build", "fostered": "built", "fostering": "building",
    "enhance": "improve", "enhanced": "improved", "enhancing": "improving",
    "underscore": "show", "underscores": "shows", "underscored": "showed",
    "garner": "get", "garnered": "got",
    "intricate": "complex", "intricacies": "details",
    "interplay": "link",
    "tapestry": "", "testament": "", "vibrant": "", "enduring": "",
    "seamless": "smooth", "seamlessly": "smoothly",
    "robust": "reliable",
    "spearheaded": "led", "spearheading": "leading",
    "realm": "field", "ever-evolving": "",
    "meticulous": "careful", "meticulously": "carefully",
    "streamline": "simplify", "streamlined": "simplified", "streamlining": "simplifying",
    "orchestrated": "ran", "orchestrating": "running",
    "cutting-edge": "new", "synergy": "",
    "moreover": "also", "furthermore": "also", "additionally": "also",
}

CLICHES: dict[str, str] = {
    "results-driven": "", "results-oriented": "", "team player": "", "hard worker": "", "hardworking": "",
    "hard-working": "", "self-starter": "", "self-motivated": "", "go-getter": "", "detail-oriented": "",
    "proactive": "", "passionate": "", "dynamic": "", "dedicated": "", "strategic thinker": "",
    "think outside the box": "", "proven track record": "", "track record": "", "strong work ethic": "",
    "value add": "", "go-to person": "", "responsible for": "did", "highly qualified": "", "seasoned": "",
}

_PATTERNS = [(w, s, "ai") for w, s in AI_WORDS.items()] + [(w, s, "cliche") for w, s in CLICHES.items()]
_RX = [(re.compile(r"(?<![\w-])" + re.escape(w).replace(r"\ ", r"\s+") + r"(?![\w-])", re.I), w, s, k) for w, s, k in _PATTERNS]


def check_text(text: str, keep: list[str] | None = None) -> list[dict[str, Any]]:
    """Words to look at in one line. `keep` holds words the user chose to keep."""
    kept = {k.lower() for k in keep or []}
    out, seen = [], set()
    for rx, word, swap, kind in _RX:
        m = rx.search(text or "")
        if m and word not in kept and word not in seen:
            seen.add(word)
            out.append({"word": m.group(0), "key": word, "swap": swap, "kind": kind,
                        "why": "Reads as AI-written" if kind == "ai" else "Recruiters skip this; show the proof instead"})
    return out


def swap_word(text: str, word: str, replacement: str) -> str:
    """Replace one flagged word, keep the capital letter, tidy the spaces."""
    rx = re.compile(r"(?<![\w-])" + re.escape(word).replace(r"\ ", r"\s+") + r"(?![\w-])", re.I)

    def repl(m):
        r = replacement
        if r and m.group(0)[0].isupper():
            r = r[0].upper() + r[1:]
        return r

    out = rx.sub(repl, text, count=1)
    out = re.sub(r"\s{2,}", " ", out).replace(" ,", ",").replace(" .", ".").strip()
    out = re.sub(r"^[,;:]\s*", "", out)
    return out[:1].upper() + out[1:] if out else out


# ---------- country / company profiles ----------

PROFILES: dict[str, dict[str, Any]] = {
    "de": {
        "label": "Germany", "pages": 2, "photo": "No photo by default. Add one yourself only for traditional German firms.",
        "summary": "Tabular, factual, modest. Same language as the job ad. Languages with levels.",
        "prompt": ("German employer: factual, modest tone, no selling words. Reverse-chronological. "
                   "Keep it to about two pages. Mention languages only if the facts state them."),
    },
    "in_service": {
        "label": "India, service company", "pages": 2, "photo": "No photo.",
        "summary": "Tool keywords first: domain, tools, client work, onsite experience.",
        "prompt": ("Indian IT/engineering services company: recruiters search by tool name, so name every tool from the "
                   "facts that the job asks for. Lead with domain, tools and client work."),
    },
    "in_product": {
        "label": "India, product company", "pages": 1, "photo": "No photo.",
        "summary": "Impact first: what you built, what changed, numbers, growth in scope.",
        "prompt": ("Product company: lead with impact and ownership: what the candidate built and what changed because of it. "
                   "Put numbers from the facts first. Fewer tool lists. Aim for one page."),
    },
}

GERMAN_PLACES = {
    "germany", "deutschland", "berlin", "munich", "münchen", "muenchen", "hamburg", "frankfurt", "stuttgart", "cologne", "köln",
    "düsseldorf", "duesseldorf", "ingolstadt", "wolfsburg", "regensburg", "nuremberg", "nürnberg", "karlsruhe", "hannover",
    "hanover", "leipzig", "dresden", "bremen", "essen", "bonn", "mannheim", "ulm", "erlangen", "heilbronn", "augsburg",
    "braunschweig", "sindelfingen", "böblingen", "boeblingen", "garching", "unterschleißheim", "darmstadt", "aachen",
}

SERVICE_COMPANIES = [
    "tcs", "tata consultancy", "infosys", "wipro", "hcl", "tech mahindra", "cognizant", "accenture", "capgemini",
    "l&t technology", "ltts", "ltimindtree", "mindtree", "mphasis", "hexaware", "tata elxsi", "kpit", "cyient",
    "quest global", "persistent", "zensar", "birlasoft", "ust", "virtusa", "ibm", "deloitte", "kpmg", "pwc", "ey ",
    "altran", "akkodis", "expleo", "alten", "bertrandt", "sasken", "happiest minds", "coforge", "nagarro", "genpact",
    "mastek", "sonata", "lti", "ness", "igate", "ltts", "tata technologies", "acsia", "visteon technical services",
]


def detect_profile(job: dict) -> tuple[str, str]:
    """Best guess, with the reason shown to the user. The user can always change it."""
    where = f"{job.get('city') or ''} {job.get('title') or ''}".lower()
    words = set(re.findall(r"[a-zäöüß]+", where))
    company = f" {(job.get('company') or '').lower()} "
    desc = (job.get("description") or "").lower()[:3000]
    place = next((p for p in GERMAN_PLACES if p in words), None)
    if place:
        return "de", f"The job is in {place.title()}"
    if re.search(r"\b(gmbh|ag|se)\b", company) or re.search(r"\b(germany|deutschland)\b", desc[:600]):
        return "de", "The company or the ad points to Germany"
    kind = (job.get("company_kind") or "").lower()
    if "service" in kind or "consult" in kind:
        return "in_service", f"{job.get('company')} is listed as a service company"
    if "product" in kind:
        return "in_product", f"{job.get('company')} is listed as a product company"
    hit = next((s for s in SERVICE_COMPANIES if re.search(r"(?<![a-z])" + re.escape(s.strip()) + r"(?![a-z])", company)), None)
    if hit:
        return "in_service", f"{job.get('company')} is a known IT or engineering services company"
    if re.search(r"\b(our clients?|client location|deployed at client|for a leading (oem|client))\b", desc):
        return "in_service", "The ad talks about working for clients"
    return "in_product", "Not a known services company, so I treated it as a product company"


def profile_for(db, job: dict) -> dict[str, Any]:
    chosen = db.get_setting(f"resume_profile_{job['id']}")
    guess, reason = detect_profile(job)
    key = chosen if chosen in PROFILES else guess
    return {"key": key, "guess": guess, "reason": reason if key == guess else "You picked this", **PROFILES[key],
            "options": [{"key": k, "label": v["label"]} for k, v in PROFILES.items()]}


def prompt_rules(profile_key: str) -> str:
    banned = ", ".join(sorted({w for w in AI_WORDS if " " not in w and not w.endswith(("ed", "ing", "s"))} | {"results-driven", "team player", "passionate", "responsible for"}))
    return (f"{PROFILES[profile_key]['prompt']}\n"
            "Write in plain, everyday words, as the candidate would say it. Start lines with a simple past-tense verb "
            "(built, wrote, tested, cut, fixed, ran, set up). One idea per line. "
            "Where the facts give a number, put the result and the number first. Never add a number that is not in the facts. "
            f"Do not use these words: {banned}. Do not describe the candidate with adjectives; show what they did.")


# ---------- numbers ----------

_HAS_NUMBER = re.compile(r"\d|\b(one|two|three|four|five|six|seven|eight|nine|ten|twice|half|dozen|hundred|thousand)\b", re.I)


def number_question(line: dict) -> str | None:
    """A plain question when an experience/project line has no number at all."""
    if line.get("section") not in ("Experience", "Projects"):
        return None
    text = line.get("text") or ""
    if _HAS_NUMBER.search(text) or len(text.split()) < 6:
        return None
    short = text if len(text) <= 90 else text[:87].rsplit(" ", 1)[0] + "..."
    return (f"\"{short}\" has no number. Can you add one? For example how many, how often, or how much time it saved. "
            "Rough is fine, e.g. \"about 40 test cases\". Say no if you don't know; I won't guess.")


# ---------- checklist ----------

def estimate_pages(lines: list[dict]) -> float:
    words = sum(len((l.get("text") or "").split()) for l in lines)
    headings = len({l.get("section") for l in lines})
    return round((words + 60 + headings * 12) / 480, 1)   # about 480 words per A4 page incl. header


def checklist(lines: list[dict], profile: dict, open_questions: int) -> list[dict[str, Any]]:
    flagged = sum(len(l.get("flags") or []) for l in lines)
    untraced = sum(1 for l in lines if not l.get("fact_ids"))
    pages = estimate_pages(lines)
    has_summary = any(l.get("section") == "Summary" for l in lines)
    items = [
        {"item": "Every line comes from your facts", "ok": bool(lines) and untraced == 0,
         "detail": "Each line cites where it came from." if untraced == 0 else f"{untraced} line(s) without a source."},
        {"item": "No AI-sounding words or cliches", "ok": flagged == 0,
         "detail": "Clean." if flagged == 0 else f"{flagged} word(s) underlined below. Swap or keep each one."},
        {"item": "Summary at the top", "ok": has_summary,
         "detail": "Recruiters read the top third first." if has_summary else "Add a summary fact to your profile."},
        {"item": f"Fits {profile['pages']} page{'s' if profile['pages'] > 1 else ''} ({profile['label']})", "ok": pages <= profile["pages"],
         "detail": f"About {pages} page(s)."},
        {"item": "Your questions are answered", "ok": open_questions == 0,
         "detail": "Nothing waiting." if open_questions == 0 else f"{open_questions} question(s) above."},
    ]
    return items
