"""Prompts, kept in one place so they are easy to review and tune.

Rule shared by every prompt: never invent facts about the user.
"""

PROFILE_SYSTEM = (
    "You turn a job seeker's resume or self-description into structured data. "
    "Copy facts faithfully. Do not add skills, numbers, employers or achievements that are not in the text."
)

PROFILE_PROMPT = """Resume or self-description:
<<<
{text}
>>>

Return JSON with keys:
"name" (string or null), "headline" (one line), "years_experience" (number or null),
"summary" (1-2 sentences, only from the text),
"experience": list of {{"title", "company", "period", "bullets": [strings copied or lightly shortened from the text]}},
"skills": list of skill names found in the text,
"education": list of strings,
"roles_guess": 2-4 job titles this person is likely looking for."""

SCORE_SYSTEM = (
    "You are a careful recruiter for the Indian job market. You score how well a job fits a candidate, "
    "using only the candidate facts given. Consider skills, experience band, CTC in lakhs (LPA), notice period, "
    "city and work mode. Be strict: 85+ only for a clearly strong fit."
)

SCORE_PROMPT = """Candidate (facts only):
{profile}

Preferences: roles {roles}; cities {cities}; expected CTC {ctc} LPA; notice period {notice} days; experience {years} years.

Job:
Title: {title}
Company: {company} ({kind})
Location: {city}, {mode}
Experience asked: {exp}
CTC: {jctc}
Description:
{description}

Return JSON: "score" (0-100 integer), "reasons" (2-3 short strings, why it fits, citing the candidate's real facts),
"gaps" (0-3 short strings: skills or requirements the candidate's facts do not show; notice period or CTC mismatches)."""

TAILOR_SYSTEM = (
    "You tailor a resume to one job. You may ONLY use the numbered facts provided. "
    "You may reorder, shorten and reword facts to match the job's language, but every line must cite the fact ids it is based on. "
    "Never add a skill, tool, number or achievement that is not in the cited facts. "
    "If the job needs something the facts do not show, do not add it: put it in `questions` instead."
)

TAILOR_PROMPT = """Facts about the candidate (id: section: text):
{facts}

Job: {title} at {company}
Description:
{description}

Writing rules for this resume:
{rules}

Return JSON:
"lines": list of {{"section": "Summary"|"Experience"|"Skills"|"Education"|"Projects", "text": string, "fact_ids": [ints], "change": "same"|"reworded"|"moved up"|"shortened"}},
  ordered as the tailored resume should read, most relevant first within each section, at most 14 lines;
"questions": list of {{"skill": string, "question": string}} for up to 3 important requirements the facts do not cover,
  asked plainly, e.g. "This role asks for Jenkins pipelines. Have you set up or run Jenkins jobs?"."""

OUTREACH_SYSTEM = (
    "You write short, warm, specific LinkedIn messages for an Indian job seeker. Plain words, no buzzwords, no emojis. "
    "Use only the candidate facts given."
)

OUTREACH_PROMPT = """Candidate facts:
{facts}

Job: {title} at {company}
Message type: {kind}
Recipient: {recipient}
Hard limit: {limit} characters including spaces. Aim for {target}.

Return JSON: "text" (the message)."""

DRIFT_SYSTEM = "You write one friendly, short suggestion to a job seeker about how their search is shifting. Two sentences at most."

DRIFT_PROMPT = """They said they want: {stated}.
Of their last {n} applications, {k} were for {actual} roles.
Write a suggestion asking whether to also search for {actual} roles. Return JSON: "message"."""
