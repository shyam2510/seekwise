// Demo data for the prototype. Every person, company and job here is fictional.
// The backend will serve the same shapes from SQLite (see docs/ARCHITECTURE.md).
window.DEMO = {
  user: {
    name: "Priya Raman",
    headline: "QA engineer, 4 years, functional and API testing",
    city: "Chennai",
    statedGoal: "Manual and functional testing roles",
    preferredCities: ["Bengaluru", "Chennai", "Hyderabad", "Remote"],
    expectedCtc: "14–18 LPA",
    currentCtc: "9.5 LPA",
    noticeDays: 60,
    experienceYears: 4,
  },

  live: false,
  setupDone: true,
  provider: "demo",
  today: {
    ready: 1,
    openQuestions: 1,
    goalMode: "pick", // pick | apply | exceptional
    goalTarget: 5,
    reviewed: 3,
    nextRun: "tomorrow, 07:30",
    scheduled: true,
    runDays: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
    runTime: "07:30",
    lastRun: "Today, 07:30",
  },

  kpis: [
    { label: "Jobs found this week", value: 412, delta: "+18% vs last week", trend: "up" },
    { label: "Strong matches (70+)", value: 38, delta: "+6 vs last week", trend: "up" },
    { label: "Applications sent", value: 17, delta: "4 this week", trend: "flat" },
    { label: "Interviews", value: 4, delta: "2 scheduled", trend: "up" },
  ],

  funnel: [
    { stage: "Found", value: 412, note: "From web search and links you pasted" },
    { stage: "Passed filter", value: 96, note: "City, experience, CTC and keyword filter (no AI)" },
    { stage: "Strong match", value: 38, note: "AI score 70 or more" },
    { stage: "Applied", value: 17, note: "You pressed Submit on the company portal" },
    { stage: "Interview", value: 4, note: "Confirmed by email" },
    { stage: "Offer", value: 1, note: "" },
  ],

  // last 14 days
  days: ["22 Nov", "23 Nov", "24 Nov", "25 Nov", "26 Nov", "27 Nov", "28 Nov", "29 Nov", "30 Nov", "1 Dec", "2 Dec", "3 Dec", "4 Dec", "5 Dec"],
  matchesPerDay: [2, 3, 1, 4, 5, 2, 0, 3, 4, 6, 3, 5, 4, 3],
  appliedPerDay: [1, 0, 0, 2, 1, 1, 0, 0, 2, 3, 1, 2, 2, 2],

  scoreBins: [
    { bin: "50–59", value: 31 },
    { bin: "60–69", value: 27 },
    { bin: "70–79", value: 21 },
    { bin: "80–89", value: 12 },
    { bin: "90+", value: 5 },
  ],

  cities: [
    { name: "Bengaluru", value: 41 },
    { name: "Hyderabad", value: 22 },
    { name: "Chennai", value: 18 },
    { name: "Remote", value: 11 },
    { name: "Pune", value: 4 },
  ],

  drift: {
    id: "demo",
    keys: ["Manual / functional", "Automation"],
    stated: [{ name: "Manual / functional", value: 70 }, { name: "Automation", value: 30 }],
    actual: [{ name: "Manual / functional", value: 24 }, { name: "Automation", value: 76 }],
    message:
      "You set out looking for manual and functional testing, but 13 of your last 17 applications were automation roles. Should I start searching for automation roles too?",
  },

  skillsDemand: [
    { skill: "Selenium", pct: 72, have: true },
    { skill: "API testing (Postman)", pct: 64, have: true },
    { skill: "Java", pct: 51, have: true },
    { skill: "CI/CD (Jenkins)", pct: 43, have: false, asked: true },
    { skill: "Playwright", pct: 38, have: false },
    { skill: "SQL", pct: 35, have: true },
    { skill: "Appium", pct: 22, have: false },
  ],

  jobs: [
    {
      id: "j1", title: "QA Automation Engineer", company: "Kaveri Mobility", kind: "Product",
      city: "Bengaluru", mode: "Hybrid", exp: "3–6 yrs", ctc: "15–20 LPA", notice: "Up to 60 days",
      posted: "Today", source: "Web search", score: 91, category: "Automation", status: "new",
      reasons: ["Selenium + Java match your last two projects", "API testing is half the role", "CTC fits your 14–18 LPA expectation"],
      missing: ["Jenkins pipelines"],
    },
    {
      id: "j2", title: "Senior Test Engineer, Payments", company: "Nilgiri Fintech", kind: "Product",
      city: "Chennai", mode: "Onsite", exp: "4–7 yrs", ctc: "16–22 LPA", notice: "Up to 45 days",
      posted: "1 day ago", source: "Web search", score: 86, category: "Manual / functional", status: "new",
      reasons: ["Functional testing of payment flows, like your UPI project", "In your home city"],
      missing: ["Notice period is 45 days; yours is 60"],
    },
    {
      id: "j3", title: "SDET II", company: "Tessaract Labs", kind: "Startup",
      city: "Remote", mode: "Remote", exp: "3–5 yrs", ctc: "18–24 LPA", notice: "Immediate to 30 days",
      posted: "2 days ago", source: "Web search", score: 78, category: "Automation", status: "saved",
      reasons: ["Remote, which you marked as preferred", "Strong API testing focus"],
      missing: ["Playwright", "Notice period 30 days max"],
    },
    {
      id: "j4", title: "Test Lead, Healthcare Platform", company: "Coromandel Health Systems", kind: "Product",
      city: "Hyderabad", mode: "Hybrid", exp: "5–8 yrs", ctc: "20–26 LPA", notice: "Up to 90 days",
      posted: "2 days ago", source: "Web search", score: 72, category: "Manual / functional", status: "new",
      reasons: ["Test planning and defect triage match your experience", "Notice period fits"],
      missing: ["Asks for 5+ years; you have 4", "Team lead experience"],
    },
    {
      id: "j5", title: "Automation Test Engineer", company: "Deccan Digital Services", kind: "Service",
      city: "Pune", mode: "Onsite", exp: "2–5 yrs", ctc: null, notice: "Up to 60 days",
      posted: "3 days ago", source: "Pasted by you", score: 69, category: "Automation", status: "new",
      reasons: ["Selenium and TestNG match"],
      missing: ["Pune is not in your preferred cities", "CTC not listed"],
    },
    {
      id: "j6", title: "QA Engineer, Mobile Apps", company: "Marina Commerce", kind: "GCC",
      city: "Bengaluru", mode: "Hybrid", exp: "3–6 yrs", ctc: "14–19 LPA", notice: "Up to 60 days",
      posted: "4 days ago", source: "Web search", score: 66, category: "Automation", status: "new",
      reasons: ["Android and iOS app testing", "CTC fits"],
      missing: ["Appium", "Mobile test automation"],
    },
  ],

  applications: {
    Saved: [
      { id: "a1", title: "SDET II", company: "Tessaract Labs", meta: "Remote", score: 78 },
      { id: "a2", title: "QA Analyst", company: "Vaigai Insurance Tech", meta: "Chennai", score: 74 },
    ],
    "Ready to submit": [
      { id: "a3", title: "QA Automation Engineer", company: "Kaveri Mobility", meta: "Resume tailored, form filled", score: 91 },
    ],
    Applied: [
      { id: "a4", title: "Test Engineer II", company: "Godavari Logistics", meta: "Applied 3 Dec", score: 82 },
      { id: "a5", title: "Automation QA", company: "Palar Analytics", meta: "Applied 28 Nov, follow up?", score: 77 },
      { id: "a6", title: "QA Engineer", company: "Kaveri Mobility", meta: "Applied 26 Nov", score: 80 },
    ],
    Interview: [
      { id: "a7", title: "Senior QA Engineer", company: "Thamirabarani Software", meta: "Round 2 on 9 Dec", score: 88 },
      { id: "a8", title: "SDET", company: "Cauvery Cloud", meta: "HR call on 8 Dec", score: 84 },
    ],
    Offer: [
      { id: "a9", title: "QA Engineer", company: "Adyar Retail Tech", meta: "17.5 LPA, reply by 12 Dec", score: 79 },
    ],
    Closed: [
      { id: "a10", title: "Test Analyst", company: "Krishna Fintech", meta: "Not selected", score: 71 },
    ],
  },

  resume: {
    jobId: "j1",
    master: [
      { section: "Summary", text: "QA engineer with 4 years in functional and API testing for fintech and e-commerce products.", src: "Your resume, summary" },
      { section: "Experience", text: "Tested UPI payment flows end to end; logged and triaged 300+ defects in Jira.", src: "Your resume, job 1" },
      { section: "Experience", text: "Built a Selenium + Java regression suite of 220 tests for the checkout module.", src: "Your resume, job 1" },
      { section: "Experience", text: "Automated REST API checks in Postman and Newman for 40 endpoints.", src: "Your resume, job 2" },
      { section: "Skills", text: "Selenium, Java, TestNG, Postman, SQL, Jira, Agile", src: "Your resume, skills" },
    ],
    tailored: [
      { section: "Summary", text: "QA engineer with 4 years of test automation and API testing, focused on Selenium + Java regression suites for product teams.", src: "Your resume, summary", change: "reworded for this role" },
      { section: "Experience", text: "Built a Selenium + Java regression suite of 220 tests for the checkout module.", src: "Your resume, job 1", change: "moved up" },
      { section: "Experience", text: "Automated REST API checks in Postman and Newman for 40 endpoints.", src: "Your resume, job 2", change: "same" },
      { section: "Experience", text: "Tested UPI payment flows end to end; logged and triaged 300+ defects in Jira.", src: "Your resume, job 1", change: "same" },
      { section: "Skills", text: "Selenium, Java, TestNG, Postman, Newman, SQL, Jira, Agile", src: "Your resume, skills + job 2", change: "added Newman, already in your experience" },
    ],
    questions: [
      { id: "q1", skill: "Jenkins", ask: "This role asks for Jenkins pipelines. Your resume does not mention them. Have you run or set up Jenkins jobs?", state: "open" },
      { id: "q2", skill: "Docker", ask: "The description lists Docker as nice to have. Have you used it?", state: "answered-no" },
    ],
  },

  outreach: [
    { id: "o1", to: "Engineering manager, QA", company: "Kaveri Mobility", kind: "Connection note",
      text: "Hi Arun, I applied for the QA Automation role at Kaveri Mobility. I built a 220-test Selenium + Java suite for checkout flows and would love to help your team. Thanks!", status: "Draft" },
    { id: "o2", to: "Recruiter", company: "Nilgiri Fintech", kind: "Referral ask",
      text: "Hi Meena, I'm a QA engineer with 4 yrs in payments testing (UPI flows, API checks). Could you refer me for the Senior Test Engineer role? Happy to share my resume.", status: "Sent by you, 4 Dec" },
  ],

  log: [
    { time: "Today 07:30", kind: "run", text: "Daily run started. Searching the web for QA and test automation roles, posted in the last 30 days.", tokens: 0 },
    { time: "Today 07:34", kind: "search", text: "Found 61 new postings, removed 9 duplicates and 4 expired ones.", tokens: 0 },
    { time: "Today 07:35", kind: "filter", text: "48 postings filtered out by city, experience band and CTC. 12 kept.", tokens: 0 },
    { time: "Today 07:41", kind: "score", text: "Scored 12 postings against your profile. 3 strong matches (70+). 4 scores reused from cache.", tokens: 18240 },
    { time: "Today 07:42", kind: "drift", text: "Noticed most recent applications are automation roles. Asked whether to widen the search.", tokens: 610 },
    { time: "Today 09:12", kind: "tailor", text: "Tailored your resume for QA Automation Engineer at Kaveri Mobility. 1 question waiting for you.", tokens: 7920 },
    { time: "Today 09:15", kind: "outreach", text: "Drafted a 171-character connection note for Kaveri Mobility.", tokens: 1430 },
    { time: "Today 09:20", kind: "portal", text: "Filled the Kaveri Mobility career-portal form and stopped before Submit. Waiting for you.", tokens: 2980 },
    { time: "Yesterday 18:05", kind: "email", text: "Read an email from Thamirabarani Software: round 2 interview on 9 Dec. Moved to Interview.", tokens: 0 },
    { time: "Yesterday 07:41", kind: "budget", text: "Daily token budget 80% used. Switched remaining scoring to the cheaper model.", tokens: 0 },
  ],

  usage: {
    budgetDaily: 50000,
    usedToday: 31180,
    costTodayInr: 4.6,
    costMonthInr: 96.3,
    savedPct: 87,
    byFeature: [
      { name: "Match scoring", tokens: 182400 },
      { name: "Resume tailoring", tokens: 96300 },
      { name: "Outreach drafts", tokens: 24100 },
      { name: "Profile setup (one time)", tokens: 18200 },
      { name: "Portal form filling", tokens: 14900 },
      { name: "Drift suggestions", tokens: 3100 },
    ],
    perDay: [21400, 18900, 9200, 26100, 31800, 22400, 4100, 19600, 27300, 41200, 24800, 33900, 29500, 31180],
    split: [
      { task: "Fetching and de-duplicating jobs", by: "Python" },
      { task: "City, experience, CTC and keyword filter", by: "Python" },
      { task: "Charts, counts and drift maths", by: "Python + SQLite" },
      { task: "Reading your resume (once)", by: "AI" },
      { task: "Scoring the shortlist and explaining why", by: "AI" },
      { task: "Tailoring a resume, drafting a message", by: "AI, only when you click" },
    ],
  },
};
