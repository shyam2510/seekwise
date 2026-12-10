# Seekwise resume rules

The core rule file the agent follows whenever it writes or tailors a resume.
Python checks (planned) enforce the parts marked **[check]**; the AI follows the rest.

Order of priority when rules clash: **1. Truth → 2. Readable by ATS → 3. Readable by a human in 7 seconds → 4. Country / company fit → 5. Style.**

---

## 1. Truth (never broken)

- Every line must come from a fact the user gave. Each line cites its fact ID. **[check]**
- No invented numbers. If a bullet needs a metric and none exists, ask the user ("How many test cases? How much faster?"), or write the bullet without a number.
- No skill that is not in the cited facts. A skill the job wants but the user lacks becomes a question, not a line. **[check]**
- No title the user never held (e.g. "Senior" when they are "Engineer").
- Leave out what the user said to leave out (visa details, project dates, old roles).

## 2. ATS-safe format

- One column. No tables, text boxes, columns, icons, images, header/footer text.
- Standard section names: Summary, Skills, Experience, Projects, Education, Languages, Certifications.
- Keywords taken from the job ad, used in context, written the way the ad writes them (e.g. "CANoe", "UDS", "Python").
- File: .docx or a text-based PDF. Test: paste it into a plain text box; if the order breaks, the ATS will break it too.
- Dates in one consistent format.

## 3. The 7-second scan

Eye-tracking research (Ladders, 2018) shows a first look of about 7 seconds, spent on: name, current title and company, dates, previous title, education.
So:
- Top third must show: name, contact, target title, current role + company, 3-line summary.
- Bold job titles, short bullets (one or two lines), plenty of white space.
- Most relevant work first; older or unrelated work shrinks or goes.

## 4. How a bullet is written

Formula (Laszlo Bock, "XYZ"): **did X, measured by Y, by doing Z.**
- Good: "Cut test analysis time from 30–50 s to 10–15 s per test case by moving the analyzer to GitHub Copilot CLI."
- Weak: "Responsible for improving test analysis efficiency."
- Start with a plain past-tense verb: built, wrote, cut, automated, fixed, moved, led, tested, set up, trained.
- One idea per bullet. 3–6 bullets per role.

## 5. Words to avoid [check]

Two groups. The checker flags them; the user decides.

### 5a. AI tells (Wikipedia: "Signs of AI writing", WikiProject AI Cleanup)

| Avoid | Write instead |
|---|---|
| delve, delve into | look at, study, dig into |
| leverage, leveraging | use |
| utilize | use |
| pivotal, crucial, key (as adjective) | important, main — or just cut it |
| showcase, showcasing | show |
| foster, fostering | build, support |
| enhance | improve, speed up |
| underscore, highlight (verb) | show |
| align with | match, follow |
| garner | get, win |
| intricate, intricacies | complex, details |
| interplay | link, connection |
| landscape (abstract) | field, market |
| tapestry, testament, vibrant, enduring | cut |
| seamless, seamlessly | smooth — or cut |
| robust | reliable, stable |
| spearheaded | led, started |
| navigate (abstract) | handle |
| realm, journey, ever-evolving | cut |
| Additionally, Moreover, Furthermore (sentence start) | cut, or "Also" |

Style tells to avoid as well:
- Every list in threes.
- "Not only X but also Y" / "It's not just X, it's Y".
- Puffed-up importance ("plays a pivotal role in shaping…").
- Trailing "-ing" add-ons ("…, ensuring quality and fostering collaboration").
- Emojis, decorative symbols, em-dash chains.
- "Term: explanation" bullet pattern on every line.

Note: Wikipedia says this is a list of patterns, not a ban. One "improve" is fine; six AI words in one summary is the tell.

### 5b. Recruiter clichés (claims nobody can check)

results-driven, results-oriented, team player, hard worker / hardworking, self-starter, self-motivated, go-getter, detail-oriented, proactive, passionate, dynamic, dedicated, strategic thinker, think outside the box, proven track record, strong work ethic, synergy, value add, go-to person, responsible for, highly qualified, seasoned.

Rule: drop the adjective, show the proof. "Team player" → "Worked with 3 test teams to …".

## 6. Country profiles

### Germany (Lebenslauf)

- Format: tabular, reverse-chronological, A4, 1–2 pages (2 is normal with experience).
- Dates: MM/YYYY or DD.MM.YYYY.
- Language: same as the job ad. English ad → English CV. German ad → German CV (or English plus a note on German level).
- Photo: optional by law (AGG). Still common at traditional firms, Mittelstand, public sector; international and newer firms often skip it.
  Seekwise default: **no photo**; offer "add photo" when the company looks traditional/German-language. If used: professional, neutral background, top right.
- Personal details: name, phone, email, city, LinkedIn. Date of birth, nationality, marital status are optional — leave out by default.
- Languages section always, with a level (e.g. German A2, English C1).
- Gaps: explain short; Germans read gaps closely.
- Tone: factual, modest, precise. No selling words.
- Signature + place/date at the end: optional, mostly for traditional firms.
- Common ATS: SAP SuccessFactors, Workday, Personio — keep the format plain.

### India — service companies (TCS, Infosys, Wipro, HCL, LTTS, Tata Elxsi, KPIT …)

- 1–2 pages. No photo.
- Lead with: tools, domain (automotive, BMW), certifications, clients/projects.
- Keywords matter most — recruiters search Naukri and the ATS by tool name. List every true tool the job ad names.
- Show: delivery, number of test cases, client-facing work, onsite experience (Munich).
- Notice period and current location are often asked — keep them ready, not on the resume unless asked.

### India — product companies (Bosch, Continental, Mercedes-Benz R&D, startups …)

- 1 page if possible, 2 at most. No photo.
- Lead with: impact and ownership. What you built, what changed because of it.
- Numbers: time saved, defects found earlier, coverage gained, cost or minutes cut.
- Show growth in scope: tester → automation → built a tool.
- A Projects section with a GitHub link (e.g. Seekwise, the analyzer) carries weight.
- Less tool listing, more "why it mattered".

## 7. Checklist before export [check]

- [ ] Every line cites a fact.
- [ ] No word from 5a/5b (or the user approved it).
- [ ] Top third answers: who, what role, where now.
- [ ] Single column, standard headings, no tables/images.
- [ ] Page count fits the profile.
- [ ] Photo setting matches the profile.
- [ ] Spelling consistent (British for Germany/India by default).
- [ ] User has read and approved the content before the Word file is made.

---

### Sources

- Wikipedia: Signs of AI writing (WikiProject AI Cleanup)
- Ladders eye-tracking study (2012, 2018)
- Laszlo Bock, "My personal formula for a winning resume"
- The Muse, ATD, Monster, CareerBuilder, Careerminds (overused resume words)
- Make it in Germany / Germany CV guides (Lebenslauf format, AGG and photos)
- TopResume and Resume Genius 2026 hiring surveys (AI-written resumes)
