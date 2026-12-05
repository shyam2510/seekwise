// Seekwise frontend prototype. Plain JS, hash routing, demo data from data.js.
(function () {
  const D = window.DEMO;
  const C = window.Charts;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();

  const state = {
    driftHandled: false,
    jobFilter: "all",
    jobSort: "score",
    dismissed: new Set(),
    saved: new Set(["j3"]),
    answered: { q1: null },
    logFilter: "all",
    provider: "openai",
    emailOn: false,
    setupStep: 0,
  };

  // ---------- icons ----------
  const P = {
    overview: '<rect x="3" y="3" width="7" height="9" rx="2"/><rect x="14" y="3" width="7" height="5" rx="2"/><rect x="14" y="12" width="7" height="9" rx="2"/><rect x="3" y="16" width="7" height="5" rx="2"/>',
    jobs: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2"/><path d="M3 13h18"/>',
    resume: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 17h4"/>',
    apps: '<rect x="3" y="4" width="5" height="16" rx="1.5"/><rect x="10" y="4" width="5" height="11" rx="1.5"/><rect x="17" y="4" width="4" height="7" rx="1.5"/>',
    outreach: '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/>',
    log: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    usage: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
    run: '<path d="M6 4l14 8-14 8z"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
    filter: '<path d="M3 5h18l-7 8v6l-4 2v-8z"/>',
    score: '<path d="M12 3l2.6 5.6 6.1.7-4.5 4.2 1.2 6L12 16.5 6.6 19.5l1.2-6L3.3 9.3l6.1-.7z"/>',
    drift: '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
    tailor: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
    portal: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18"/><path d="M7 14h6"/>',
    email: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
    budget: '<circle cx="12" cy="12" r="9"/><path d="M12 7v10M9 10h4.5a1.5 1.5 0 0 1 0 3H10a1.5 1.5 0 0 0 0 3h5"/>',
    spark: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5L18 18M6 18l2.5-2.5M15.5 8.5L18 6"/>',
    check: '<path d="M5 12l5 5L20 7"/>',
    lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  };
  const icon = (n, s = 18) => `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[n]}</svg>`;
  const agentAvatar = `<span class="av" aria-hidden="true"><svg width="20" height="20" viewBox="0 0 32 32"><circle cx="14" cy="14" r="9" fill="none" stroke="#fff" stroke-width="3"/><path d="M21 21l7 7" stroke="#f0a202" stroke-width="3.5" stroke-linecap="round"/><circle cx="14" cy="14" r="3" fill="#f0a202"/></svg></span>`;

  // ---------- routes ----------
  const routes = {
    overview: { title: "Overview", sub: () => `Good evening, ${D.user.name.split(" ")[0]}. Here is where your search stands.`, icon: "overview", render: overview },
    jobs: { title: "Job feed", sub: () => "Matches from web search and company career pages, scored against your profile.", icon: "jobs", render: jobs, count: () => D.jobs.filter((j) => j.status === "new" && !state.dismissed.has(j.id)).length },
    resume: { title: "Resume studio", sub: () => "Your resume, tailored per role. Nothing is added unless you confirm it.", icon: "resume", render: resume },
    applications: { title: "Applications", sub: () => "From saved to offer. You press Submit; the agent keeps the board up to date.", icon: "apps", render: applications },
    outreach: { title: "Outreach", sub: () => "Messages drafted for you to send yourself on LinkedIn.", icon: "outreach", render: outreach },
    log: { title: "Agent log", sub: () => "Everything the agent did, when, and what it cost.", icon: "log", render: log },
    usage: { title: "AI usage", sub: () => "Tokens and estimated cost, by feature and by day.", icon: "usage", render: usage },
    settings: { title: "Settings", sub: () => "Your AI, your goals, your sources. All stored on this computer.", icon: "settings", render: settings },
    setup: { title: "First-time setup", sub: () => "Five short steps. After this, the agent does the work.", hidden: true, render: setup },
  };

  function renderNav(active) {
    $("#nav").innerHTML = Object.entries(routes)
      .filter(([, r]) => !r.hidden)
      .map(([k, r]) => {
        const c = r.count ? r.count() : 0;
        return `<a href="#/${k}" ${k === active ? 'aria-current="page"' : ""}>${icon(r.icon)}<span>${r.title}</span>${c ? `<span class="count">${c}</span>` : ""}</a>`;
      })
      .join("");
  }

  let currentRender = null;
  function route() {
    const key = (location.hash.replace(/^#\/?/, "") || "overview").split("?")[0];
    const r = routes[key] || routes.overview;
    const k = routes[key] ? key : "overview";
    renderNav(k);
    $("#pageTitle").textContent = r.title;
    $("#pageSub").textContent = r.sub();
    document.title = `${r.title}, Seekwise`;
    C.hideTip();
    currentRender = r.render;
    r.render($("#view"));
    window.scrollTo(0, 0);
  }

  function toast(msg) {
    const t = $("#toast");
    t.textContent = msg;
    t.classList.add("show");
    clearTimeout(toast._t);
    toast._t = setTimeout(() => t.classList.remove("show"), 2800);
  }

  // ---------- overview ----------
  function overview(v) {
    const remaining = D.today.goalTarget - D.today.reviewed;
    v.innerHTML = `
    <div class="grid g-12">
      <section class="card span-7 today">
        <div id="ring"></div>
        <div>
          <h2>${remaining} more picks to review today</h2>
          <p class="hint">Your goal: pick ${D.today.goalTarget} jobs a day. Change it in Settings.</p>
          <ul>
            <li>Last run <b>${D.today.lastRun}</b>, next run <b>${D.today.nextRun}</b></li>
            <li><b>1 application</b> is filled in and waiting for you to press Submit</li>
            <li><b>1 question</b> about your resume needs your answer</li>
          </ul>
        </div>
      </section>
      <section class="span-5" id="driftSlot"></section>

      ${D.kpis.map((k) => `<section class="card span-3 kpi kpis"><span class="label">${k.label}</span><span class="value">${C.fmt(k.value)}</span><span class="delta ${k.trend}">${k.delta}</span></section>`).join("")}

      <section class="card span-6">
        <div class="card-head"><h2>Search funnel, last 30 days</h2><p>Hover a stage for what happens there</p></div>
        <div class="funnel" id="funnel"></div>
      </section>
      <section class="card span-6">
        <div class="card-head"><h2>Daily activity</h2><p>Last 14 days</p></div>
        <div class="legend"><span class="lg"><i style="background:${css("--s1")}"></i>Strong matches</span><span class="lg"><i style="background:${css("--s2")}"></i>Applications sent</span></div>
        <div class="chart" id="activity"></div>
      </section>

      <section class="card span-4">
        <div class="card-head"><h2>Match quality</h2><p>Jobs by AI score</p></div>
        <div class="chart" id="scores"></div>
      </section>
      <section class="card span-4">
        <div class="card-head"><h2>Where the matches are</h2><p>After your filter</p></div>
        <div id="cities"></div>
      </section>
      <section class="card span-4">
        <div class="card-head"><h2>What you said vs what you do</h2></div>
        <div id="stack"></div>
        <p class="hint" style="margin-top:12px">Counted by Python from your applications. The AI is only asked to word the suggestion.</p>
      </section>

      <section class="card span-6">
        <div class="card-head"><h2>Skills your matches ask for</h2><p>Share of strong matches</p></div>
        <div id="skills"></div>
      </section>
      <section class="card span-6">
        <div class="card-head"><h2>Today's picks</h2><a href="#/jobs">See all matches</a></div>
        <div class="picks">${D.jobs.slice(0, 4).map((j) => `
          <div class="pick">${C.scoreBadge(j.score)}<div><h3>${esc(j.title)}</h3><p>${esc(j.company)}, ${esc(j.city)}${j.ctc ? `, ${j.ctc}` : ""}</p></div>
          <a class="btn btn-sm" href="#/resume">Tailor</a></div>`).join("")}
        </div>
      </section>
    </div>`;

    C.ring($("#ring"), { value: D.today.reviewed, max: D.today.goalTarget, color: css("--marigold"), track: css("--line"), caption: "picks reviewed" });
    drawDrift();

    const ramp = ["#84b9f3", "#519ced", "#257de0", "#2370cd", "#1757ac", "#0e3d7e"];
    const fmax = D.funnel[0].value;
    $("#funnel").innerHTML = D.funnel
      .map((f, i) => `<div class="f-row" tabindex="0" data-i="${i}"><span class="f-label">${f.stage}</span><span><span class="f-bar" style="display:block;width:${Math.max(1.2, (f.value / fmax) * 100)}%;background:${ramp[i]}"></span></span><span class="f-val">${f.value}</span></div>`)
      .join("");
    $$("#funnel .f-row").forEach((r) => {
      const f = D.funnel[+r.dataset.i];
      const prev = D.funnel[+r.dataset.i - 1];
      r.addEventListener("pointermove", (ev) => window.Charts && showTipFor(ev, `<div class="tip-head">${f.stage}: ${f.value}</div>${prev ? `<div>${Math.round((f.value / prev.value) * 100)}% of the previous stage</div>` : ""}${f.note ? `<div>${f.note}</div>` : ""}`));
      r.addEventListener("pointerleave", C.hideTip);
    });

    C.line($("#activity"), { labels: D.days, series: [{ name: "Matches", values: D.matchesPerDay, color: css("--s1") }, { name: "Applied", values: D.appliedPerDay, color: css("--s2") }], directLabels: true, aria: "Daily strong matches and applications, last 14 days" });
    C.columns($("#scores"), { items: D.scoreBins, color: css("--s1"), aria: "Jobs by match score" });
    C.bars($("#cities"), { items: D.cities.map((c) => ({ label: c.name, value: c.value, tip: `${c.name}: ${c.value} jobs` })), color: css("--s1") });
    C.stacked($("#stack"), {
      keys: ["Manual / functional", "Automation"],
      colors: [css("--s1"), css("--s2")],
      rows: [{ label: "Your stated goal", parts: D.drift.stated }, { label: "Your applications", parts: D.drift.actual }],
    });
    C.bars($("#skills"), {
      items: D.skillsDemand.map((s) => ({ label: s.skill, value: s.pct, badge: s.have ? "On your resume" : s.asked ? "Asked you" : "Not on resume", badgeClass: s.have ? "good" : "warn", tip: `${s.pct}% of strong matches ask for ${s.skill}` })),
      color: css("--s1"), max: 100, format: (x) => x + "%",
    });
  }
  function showTipFor(ev, html) {
    // reuse Charts tooltip element via a throwaway bars call is overkill; replicate positioning
    let t = $(".chart-tip");
    if (!t) { t = document.createElement("div"); t.className = "chart-tip"; document.body.appendChild(t); }
    t.innerHTML = html; t.style.display = "block";
    const w = t.offsetWidth, h = t.offsetHeight;
    let left = ev.clientX + 14, top = ev.clientY - h - 10;
    if (left + w > innerWidth - 8) left = ev.clientX - w - 14;
    if (top < 8) top = ev.clientY + 16;
    t.style.left = left + "px"; t.style.top = top + "px";
  }

  function drawDrift() {
    const slot = $("#driftSlot");
    if (!slot) return;
    if (state.driftHandled) {
      slot.innerHTML = `<div class="agent-note">${agentAvatar}<h3>Search updated</h3><p>${esc(state.driftHandled)}</p></div>`;
      return;
    }
    slot.innerHTML = `<div class="agent-note" role="region" aria-label="Suggestion from the agent">${agentAvatar}
      <h3>Your search seems to be shifting</h3>
      <p>${esc(D.drift.message)}</p>
      <div class="actions">
        <button class="btn btn-primary btn-sm" data-d="both">Yes, search both</button>
        <button class="btn btn-sm" data-d="switch">Switch to automation only</button>
        <button class="btn btn-ghost btn-sm" data-d="no">Keep my original goal</button>
      </div></div>`;
    $$("button[data-d]", slot).forEach((b) =>
      b.addEventListener("click", () => {
        const m = { both: "From tomorrow I'll search manual and automation testing roles.", switch: "From tomorrow I'll search automation testing roles only.", no: "Got it. I'll keep to manual and functional testing and won't ask again for 30 days." }[b.dataset.d];
        state.driftHandled = m;
        addLog("drift", `You answered the drift suggestion. ${m}`, 0);
        drawDrift();
        toast("Search preferences updated");
      })
    );
  }

  // ---------- jobs ----------
  function jobs(v) {
    const filters = [["all", "All"], ["Automation", "Automation"], ["Manual / functional", "Manual / functional"], ["strong", "Strong matches (70+)"], ["saved", "Saved"]];
    let list = D.jobs.filter((j) => !state.dismissed.has(j.id));
    if (state.jobFilter === "strong") list = list.filter((j) => j.score >= 70);
    else if (state.jobFilter === "saved") list = list.filter((j) => state.saved.has(j.id));
    else if (state.jobFilter !== "all") list = list.filter((j) => j.category === state.jobFilter);
    if (state.jobSort === "score") list.sort((a, b) => b.score - a.score);

    v.innerHTML = `
      <div class="agent-note" style="margin-bottom:16px">${agentAvatar}
        <h3>Found a job on LinkedIn or Naukri?</h3>
        <p>I don't search those sites myself because their rules ban bots, and your account could be restricted. Paste the link and I'll read the posting and find it on the company's own career page.</p>
        <form class="actions" id="pasteForm"><input aria-label="Job link" placeholder="https://www.linkedin.com/jobs/view/..." style="flex:1;min-width:220px;border:1px solid #f0d58f;border-radius:10px;padding:7px 10px;background:#fff"><button class="btn btn-primary btn-sm">Add this job</button></form>
      </div>
      <div class="filters" role="group" aria-label="Filter jobs">
        ${filters.map(([k, l]) => `<button class="seg-btn" aria-pressed="${state.jobFilter === k}" data-f="${k}">${l}</button>`).join("")}
        <label class="hint" style="margin-left:auto">Sort <select id="sort"><option value="score">Best match</option><option value="new" ${state.jobSort === "new" ? "selected" : ""}>Newest</option></select></label>
      </div>
      <div class="jobs">${list.length ? list.map(jobCard).join("") : `<div class="card"><h2>No jobs in this view</h2><p class="hint">Try another filter, or run the agent to look for new postings.</p></div>`}</div>`;

    $$(".seg-btn", v).forEach((b) => b.addEventListener("click", () => { state.jobFilter = b.dataset.f; jobs(v); }));
    $("#sort").addEventListener("change", (e) => { state.jobSort = e.target.value; jobs(v); });
    $("#pasteForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const val = e.target.querySelector("input").value.trim();
      if (!val) { toast("Paste a job link first"); return; }
      addLog("search", "You pasted a job link. Reading the posting and looking for it on the company's career page.", 0);
      e.target.querySelector("input").value = "";
      toast("Job link added. I'll score it on the next run.");
    });
    $$("[data-act]", v).forEach((b) =>
      b.addEventListener("click", () => {
        const id = b.dataset.id;
        if (b.dataset.act === "save") { state.saved.has(id) ? state.saved.delete(id) : state.saved.add(id); toast(state.saved.has(id) ? "Saved to Applications" : "Removed from saved"); }
        if (b.dataset.act === "hide") { state.dismissed.add(id); toast("Hidden. I'll show fewer jobs like this."); renderNav("jobs"); }
        jobs(v);
      })
    );
  }
  function jobCard(j) {
    const saved = state.saved.has(j.id);
    return `<article class="card job">
      ${C.scoreBadge(j.score)}
      <div>
        <h3>${esc(j.title)}</h3>
        <p class="co">${esc(j.company)}, ${j.kind === "GCC" ? "global capability centre" : j.kind.toLowerCase() + " company"}</p>
        <div class="facts">
          <span class="chip">${j.city === j.mode ? "Remote" : `${esc(j.city)}, ${j.mode}`}</span><span class="chip">${j.exp}</span>
          <span class="chip ${j.ctc ? "good" : ""}">${j.ctc || "CTC not listed"}</span>
          <span class="chip ${/45|30/.test(j.notice) ? "warn" : ""}">Notice: ${j.notice}</span>
          <span class="chip">${j.posted}</span><span class="chip">Source: ${j.source}</span>
        </div>
        <div class="why">
          <div><h4>Why it fits</h4><ul>${j.reasons.map((r) => `<li>${esc(r)}</li>`).join("")}</ul></div>
          <div><h4>Gaps</h4><ul>${j.missing.map((r) => `<li>${esc(r)}</li>`).join("")}</ul></div>
        </div>
      </div>
      <div class="side-actions">
        <a class="btn btn-primary" href="#/resume">Tailor my resume</a>
        <button class="btn" data-act="save" data-id="${j.id}" aria-pressed="${saved}">${saved ? "Saved" : "Save"}</button>
        <button class="btn btn-ghost" data-act="hide" data-id="${j.id}">Not for me</button>
      </div>
    </article>`;
  }

  // ---------- resume studio ----------
  function resume(v) {
    const job = D.jobs.find((j) => j.id === D.resume.jobId);
    const q = D.resume.questions[0];
    const ans = state.answered.q1;
    const tailored = [...D.resume.tailored];
    if (ans && ans.yes) tailored.push({ section: "Experience", text: ans.text, src: "Your answer, 5 Dec", change: "added after you confirmed" });
    v.innerHTML = `
      <div class="grid g-12">
        <section class="card span-8">
          <div class="card-head"><h2>Tailoring for ${esc(job.title)}, ${esc(job.company)}</h2>${C.scoreBadge(job.score)}</div>
          <div class="rule">${icon("lock")}<span>I only use what is in your resume or what you have told me. Every line shows where it came from. If the role needs something I can't find, I ask you instead of adding it.</span></div>
        </section>
        <section class="card span-4">
          <h2>Download</h2>
          <p class="hint" style="margin:4px 0 12px">Same layout as your original, one page.</p>
          <div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn btn-primary" data-dl>PDF</button><button class="btn" data-dl>Word</button></div>
        </section>
        <section class="span-12" id="qSlot"></section>
        <section class="span-12 resume-cols">
          <div class="card"><h2>Your master resume</h2>${D.resume.master.map((l) => line(l, false)).join("")}</div>
          <div class="card"><h2>Tailored for this role</h2>${tailored.map((l) => line(l, true)).join("")}</div>
        </section>
      </div>`;

    const slot = $("#qSlot");
    if (ans === null) {
      slot.innerHTML = `<div class="agent-note">${agentAvatar}<h3>One question before I finish</h3><p>${esc(q.ask)}</p>
        <div class="actions" id="qa"><button class="btn btn-primary btn-sm" data-a="yes">Yes, I have</button><button class="btn btn-sm" data-a="no">No, leave it out</button></div></div>`;
      $$("[data-a]", slot).forEach((b) => b.addEventListener("click", () => {
        if (b.dataset.a === "no") { state.answered.q1 = { yes: false }; toast("Left out. I won't mention Jenkins."); resume(v); return; }
        $("#qa").outerHTML = `<form class="actions" id="qf" style="width:100%"><textarea aria-label="Describe your Jenkins experience" style="flex:1;min-width:240px;min-height:64px;border:1px solid #f0d58f;border-radius:10px;padding:8px" placeholder="In one or two lines: what did you do with Jenkins?">Set up nightly Jenkins jobs that ran the Selenium regression suite and posted results to Slack.</textarea><button class="btn btn-primary btn-sm">Add to this resume</button></form>`;
        $("#qf").addEventListener("submit", (e) => {
          e.preventDefault();
          state.answered.q1 = { yes: true, text: e.target.querySelector("textarea").value.trim() };
          addLog("tailor", "You confirmed Jenkins experience. Added one line to the Kaveri Mobility resume and to your master profile.", 820);
          toast("Added, and saved to your master profile");
          resume(v);
        });
      }));
    } else {
      slot.innerHTML = `<div class="agent-note">${agentAvatar}<h3>${ans.yes ? "Added your Jenkins experience" : "Jenkins left out"}</h3><p>${ans.yes ? "It's marked in green below and saved to your master profile for future roles." : "I won't mention it in any resume unless you tell me otherwise."}</p></div>`;
    }
    $$("[data-dl]", v).forEach((b) => b.addEventListener("click", () => toast("Downloads arrive with the backend. This is the prototype.")));
  }
  function line(l, tailored) {
    const cls = !tailored ? "" : l.change === "same" || l.change === "moved up" ? "" : /added after/.test(l.change) ? "new" : "changed";
    return `<div class="r-line ${cls}"><div class="sec">${l.section}</div><div>${esc(l.text)}</div><div class="src"><span class="chip">${esc(l.src)}</span>${tailored && l.change !== "same" ? `<span class="chip ${cls === "new" ? "good" : ""}">${esc(l.change)}</span>` : ""}</div></div>`;
  }

  // ---------- applications ----------
  function applications(v) {
    v.innerHTML = `
      <p class="hint" style="margin-bottom:14px">"Ready to submit" means the form on the company's career page is filled in and waiting for you. The agent never presses Submit.</p>
      <div class="board">${Object.entries(D.applications).map(([col, items]) => `
        <section class="col" aria-label="${col}"><h2>${col}<span>${items.length}</span></h2>
          ${items.map((a) => `<div class="tile ${col === "Ready to submit" ? "hot" : ""}"><b>${esc(a.title)}</b>${esc(a.company)}<div class="m">${esc(a.meta)}</div>${col === "Ready to submit" ? `<button class="btn btn-marigold btn-sm" style="margin-top:8px" data-open>Open the form</button>` : ""}</div>`).join("") || `<p class="hint" style="padding:4px">Nothing here yet</p>`}
        </section>`).join("")}
      </div>`;
    $$("[data-open]", v).forEach((b) => b.addEventListener("click", () => toast("Opens the company's career page in your browser, filled in, for you to review and submit.")));
  }

  // ---------- outreach ----------
  function outreach(v) {
    v.innerHTML = `
      <div class="rule" style="margin:0 0 14px">${icon("lock")}<span>Seekwise never logs into LinkedIn and never sends messages for you. Copy a draft and send it yourself. Connection notes stay under 200 characters.</span></div>
      <div class="grid g-12">${D.outreach.map((o) => `
        <section class="card span-6">
          <div class="card-head"><h2>${esc(o.kind)}: ${esc(o.to)}</h2><span class="chip ${o.status.startsWith("Sent") ? "good" : ""}">${esc(o.status)}</span></div>
          <p class="hint" style="margin-bottom:8px">${esc(o.company)}</p>
          <textarea data-o="${o.id}" aria-label="Message draft" style="width:100%;min-height:110px;border:1px solid var(--line);border-radius:10px;padding:10px">${esc(o.text)}</textarea>
          <div style="display:flex;justify-content:space-between;align-items:center;margin-top:8px;gap:8px;flex-wrap:wrap">
            <span class="hint" data-cnt="${o.id}"></span>
            <span style="display:flex;gap:8px"><button class="btn btn-sm" data-copy="${o.id}">Copy</button><button class="btn btn-sm btn-ghost" data-redo>Rewrite shorter</button></span>
          </div>
        </section>`).join("")}
      </div>`;
    const count = (id) => {
      const n = $(`textarea[data-o="${id}"]`).value.length;
      const c = $(`[data-cnt="${id}"]`);
      c.textContent = `${n} / 200 characters`;
      c.style.color = n > 200 ? "var(--critical)" : "";
    };
    D.outreach.forEach((o) => { count(o.id); $(`textarea[data-o="${o.id}"]`).addEventListener("input", () => count(o.id)); });
    $$("[data-copy]", v).forEach((b) => b.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText($(`textarea[data-o="${b.dataset.copy}"]`).value); toast("Copied. Paste it into LinkedIn yourself."); }
      catch { toast("Select the text and copy it manually"); }
    }));
    $$("[data-redo]", v).forEach((b) => b.addEventListener("click", () => toast("Rewrites need an AI provider. Connect one in Settings.")));
  }

  // ---------- log ----------
  const kindIcon = { run: "run", search: "search", filter: "filter", score: "score", drift: "drift", tailor: "tailor", outreach: "outreach", portal: "portal", email: "email", budget: "budget" };
  function addLog(kind, text, tokens) { D.log.unshift({ time: "Just now", kind, text, tokens }); }
  function log(v) {
    const kinds = [["all", "Everything"], ["ai", "Used AI"], ["noai", "No AI"]];
    const list = D.log.filter((l) => state.logFilter === "all" || (state.logFilter === "ai" ? l.tokens > 0 : l.tokens === 0));
    v.innerHTML = `
      <div class="filters" role="group" aria-label="Filter log">${kinds.map(([k, l]) => `<button class="seg-btn" aria-pressed="${state.logFilter === k}" data-k="${k}">${l}</button>`).join("")}</div>
      <section class="card"><ul class="timeline">${list.map((l) => `
        <li><span class="t">${esc(l.time)}</span><span class="ic ${l.tokens ? "ai" : ""}">${icon(kindIcon[l.kind] || "spark", 16)}</span><span class="txt">${esc(l.text)}</span><span class="tok">${l.tokens ? C.fmt(l.tokens) + " tokens" : "No AI used"}</span></li>`).join("")}
      </ul></section>`;
    $$("[data-k]", v).forEach((b) => b.addEventListener("click", () => { state.logFilter = b.dataset.k; log(v); }));
  }

  // ---------- usage ----------
  function usage(v) {
    const U = D.usage;
    const pct = Math.round((U.usedToday / U.budgetDaily) * 100);
    const total = U.byFeature.reduce((a, b) => a + b.tokens, 0);
    v.innerHTML = `
      <div class="grid g-12">
        <section class="card span-4 kpi"><span class="label">Used today</span><span class="value">${C.fmt(U.usedToday)}</span>
          <div class="meter" role="meter" aria-valuemin="0" aria-valuemax="${U.budgetDaily}" aria-valuenow="${U.usedToday}" aria-label="Daily token budget"><span style="width:${pct}%"></span></div>
          <span class="delta">${pct}% of your ${C.fmt(U.budgetDaily)} daily budget. The agent pauses at 100%.</span></section>
        <section class="card span-4 kpi"><span class="label">Estimated cost</span><span class="value">₹${U.costTodayInr.toFixed(2)}</span><span class="delta">today, ₹${U.costMonthInr.toFixed(2)} this month</span></section>
        <section class="card span-4 kpi"><span class="label">Saved by Python and the cache</span><span class="value">87%</span><span class="delta">of postings never reached the AI: filtered out or scored before</span></section>

        <section class="card span-8">
          <div class="card-head"><h2>Tokens per day</h2><p>Dashed line is your daily budget</p></div>
          <div class="chart" id="perDay"></div>
        </section>
        <section class="card span-4">
          <div class="card-head"><h2>Who does what</h2></div>
          <table class="split">${U.split.map((s) => `<tr><td>${s.task}</td><td><span class="chip ${s.by.startsWith("AI") ? "warn" : "good"}">${s.by}</span></td></tr>`).join("")}</table>
        </section>

        <section class="card span-12">
          <div class="card-head"><h2>Tokens by feature, last 30 days</h2><p>${C.fmt(total)} tokens in total</p></div>
          <div id="byFeature"></div>
        </section>
      </div>`;
    C.line($("#perDay"), { labels: D.days, series: [{ name: "Tokens", values: U.perDay, color: css("--s1") }], area: true, budget: U.budgetDaily, height: 300, yFormat: (x) => (x >= 1000 ? Math.round(x / 1000) + "k" : x), aria: "Tokens used per day" });
    C.bars($("#byFeature"), { items: U.byFeature.map((f) => ({ label: f.name, value: f.tokens, tip: `${f.name}: ${C.fmt(f.tokens)} tokens (${Math.round((f.tokens / total) * 100)}%)` })), color: css("--s1"), format: (x) => Math.round(x / 1000) + "k" });
  }

  // ---------- settings ----------
  const providers = [
    { id: "openai", name: "OpenAI", note: "ChatGPT models, API key" },
    { id: "gemini", name: "Google Gemini", note: "API key" },
    { id: "claude", name: "Anthropic Claude", note: "API key" },
    { id: "ollama", name: "Ollama", note: "Local, free, private" },
    { id: "lmstudio", name: "LM Studio", note: "Local, free, private" },
  ];
  function providerFields() {
    const local = state.provider === "ollama" || state.provider === "lmstudio";
    return local
      ? `<div class="field"><label for="url">Local address</label><input id="url" value="${state.provider === "ollama" ? "http://localhost:11434" : "http://localhost:1234/v1"}"><span class="hint">Nothing leaves your computer with a local model.</span></div>`
      : `<div class="field"><label for="key">API key</label><input id="key" type="password" placeholder="Paste your key"><span class="hint">Stored in your system keychain, never in the browser or the database.</span></div>`;
  }
  function settings(v) {
    v.innerHTML = `
      <div class="grid g-12">
        <section class="card span-7">
          <h2>Your AI</h2><p class="hint" style="margin:4px 0 12px">Pick any provider. You can change it at any time.</p>
          <div class="providers" role="group" aria-label="AI provider">${providers.map((p) => `<button class="provider" aria-pressed="${state.provider === p.id}" data-p="${p.id}"><b>${p.name}</b><span>${p.note}</span></button>`).join("")}</div>
          <div id="pf">${providerFields()}</div>
          <div class="row2">
            <div class="field"><label for="m1">Model for scoring jobs</label><input id="m1" value="a small, cheap model"><span class="hint">Runs most often</span></div>
            <div class="field"><label for="m2">Model for writing</label><input id="m2" value="your strongest model"><span class="hint">Resumes and messages</span></div>
          </div>
          <button class="btn" id="test">Test the connection</button>
        </section>

        <section class="card span-5">
          <h2>Daily goal and budget</h2>
          <div class="field" style="margin-top:12px"><label for="mode">Each day, I want to</label>
            <select id="mode"><option>review a set number of picks</option><option>apply to a set number of jobs</option><option>only hear about exceptional matches (85+)</option></select></div>
          <div class="row2">
            <div class="field"><label for="n">How many</label><input id="n" type="number" min="1" max="50" value="${D.today.goalTarget}"></div>
            <div class="field"><label for="b">Daily token budget</label><input id="b" type="number" step="5000" value="${D.usage.budgetDaily}"></div>
          </div>
          <div class="field"><label for="run">Run the agent at</label><input id="run" type="time" value="07:30"></div>
        </section>

        <section class="card span-7">
          <h2>What you're looking for</h2>
          <div class="field" style="margin-top:12px"><label for="roles">Roles</label><input id="roles" value="Manual testing, Functional testing, QA engineer"><span class="hint">The agent suggests changes when your applications drift. It never changes this without asking.</span></div>
          <div class="row2">
            <div class="field"><label for="cities">Cities</label><input id="cities" value="${D.user.preferredCities.join(", ")}"></div>
            <div class="field"><label for="ctc">Expected CTC</label><input id="ctc" value="${D.user.expectedCtc}"></div>
            <div class="field"><label for="np">Notice period (days)</label><input id="np" type="number" value="${D.user.noticeDays}"></div>
            <div class="field"><label for="bl">Never show me</label><input id="bl" placeholder="Company names, comma separated"></div>
          </div>
        </section>

        <section class="card span-5">
          <h2>Where to look</h2>
          <div style="margin-top:6px">
            ${sw("Web search", "Public job listings found through search, like a person would.", true)}
            ${sw("Company career pages", "The companies' own sites. Applications always go here.", true)}
            ${sw("Job-alert email", "Read-only, job emails only. Tracks confirmations and interview invites.", state.emailOn, "email")}
            <div class="switch"><div><b>LinkedIn and Naukri</b><p>Not searched automatically: their terms ban bots, and your account could be restricted. Paste links in the job feed instead.</p></div><span class="chip off-chip">${icon("lock", 13)}Off by design</span></div>
          </div>
        </section>

        <section class="card span-12">
          <h2>What Seekwise never does</h2>
          <ul class="never" style="margin-top:10px">
            <li>Ask for or store your passwords, or keep login sessions for job sites.</li>
            <li>Run bots on sites that forbid them.</li>
            <li>Press Submit on an application. You always do.</li>
            <li>Add a skill or experience you haven't confirmed.</li>
            <li>Send your data anywhere except the AI provider you picked above.</li>
          </ul>
          <div style="display:flex;gap:8px;margin-top:14px;flex-wrap:wrap"><button class="btn" data-x>Export my data</button><button class="btn" data-x style="color:var(--critical)">Delete everything</button></div>
        </section>
      </div>`;
    $$("[data-p]", v).forEach((b) => b.addEventListener("click", () => { state.provider = b.dataset.p; $$("[data-p]", v).forEach((x) => x.setAttribute("aria-pressed", x === b)); $("#pf").innerHTML = providerFields(); }));
    $("#test").addEventListener("click", () => toast("Connection tests arrive with the backend. This is the prototype."));
    $("#n").addEventListener("change", (e) => { D.today.goalTarget = Math.max(1, +e.target.value || 1); toast(`Daily goal set to ${D.today.goalTarget}`); });
    const em = $('input[data-sw="email"]');
    if (em) em.addEventListener("change", () => { state.emailOn = em.checked; toast(em.checked ? "Email connected, read-only" : "Email disconnected. Stored access deleted."); });
    $$("[data-x]", v).forEach((b) => b.addEventListener("click", () => toast("Available once the backend is connected")));
  }
  function sw(title, text, on, key, disabled) {
    return `<div class="switch"><div><b>${title}</b><p>${text}</p></div><input type="checkbox" class="toggle" aria-label="${title}" ${on ? "checked" : ""} ${disabled ? "disabled" : ""} ${key ? `data-sw="${key}"` : ""}></div>`;
  }

  // ---------- first-time setup ----------
  const steps = ["About you", "What you want", "Your AI", "Email (optional)", "Daily goal"];
  function setup(v) {
    const s = state.setupStep;
    const body = [
      `<h2>Tell me about yourself, once</h2><p class="hint" style="margin:4px 0 14px">Upload your current resume, or just write about your experience. I'll build your profile from it and show it to you before using it.</p>
       <div class="drop">${icon("resume", 28)}<p style="margin-top:6px"><b>Drop your resume here</b> or <label style="color:var(--primary);cursor:pointer;text-decoration:underline">browse<input type="file" accept=".pdf,.docx,.txt" hidden></label></p><p class="hint">PDF, Word or text. It stays on this computer.</p></div>
       <p class="or">or</p>
       <div class="field"><label for="about">Write it in your own words</label><textarea id="about" placeholder="I'm a QA engineer with 4 years of experience in functional and API testing..."></textarea></div>`,
      `<h2>What are you looking for?</h2><p class="hint" style="margin:4px 0 14px">Rough answers are fine. I'll learn from what you actually apply to, and ask before changing anything.</p>
       <div class="field"><label for="r">Roles</label><input id="r" placeholder="e.g. QA engineer, test automation"></div>
       <div class="row2"><div class="field"><label for="c">Cities</label><input id="c" placeholder="Bengaluru, Chennai, Remote"></div><div class="field"><label for="e">Expected CTC</label><input id="e" placeholder="e.g. 14–18 LPA"></div>
       <div class="field"><label for="np2">Notice period (days)</label><input id="np2" type="number" placeholder="60"></div><div class="field"><label for="ty">Company type</label><select id="ty"><option>Any</option><option>Product companies</option><option>Service companies</option><option>Startups</option><option>Global capability centres</option></select></div></div>`,
      `<h2>Connect your AI</h2><p class="hint" style="margin:4px 0 14px">Use the AI you already have. A local model keeps everything on your computer.</p>
       <div class="providers" role="group" aria-label="AI provider">${providers.map((p) => `<button class="provider" aria-pressed="${state.provider === p.id}" data-p="${p.id}"><b>${p.name}</b><span>${p.note}</span></button>`).join("")}</div><div id="pf">${providerFields()}</div>`,
      `<h2>Let me read your job emails? (optional)</h2><p class="hint" style="margin:4px 0 4px">You can skip this. Everything else works without it.</p>
       <div class="benefits">
         <div class="benefit"><b>Applications confirmed</b>When a company says "we received your application", the board updates itself.</div>
         <div class="benefit"><b>Interview invites</b>Moved to Interview automatically, with the date.</div>
         <div class="benefit"><b>Job alerts</b>Alerts you set up on job sites become matches here.</div>
       </div>
       <div class="promise"><b>What I promise</b><ul><li>Read-only. I can't send, delete or change any email.</li><li>Only job-related emails. Everything else is ignored.</li><li>Processed on this computer.</li><li>Disconnect any time in Settings. That deletes my access.</li></ul></div>
       <p class="hint" style="margin-top:10px">Tip: a separate email address just for job alerts keeps your personal inbox out of it entirely.</p>
       <div style="display:flex;gap:8px;margin-top:14px;flex-wrap:wrap"><button class="btn btn-primary" data-email="yes">Connect email, read-only</button><button class="btn" data-email="no">Skip for now</button></div>`,
      `<h2>How much do you want each day?</h2><p class="hint" style="margin:4px 0 14px">You can change this whenever you like.</p>
       <div class="providers" role="group" aria-label="Daily goal">
         <button class="provider" aria-pressed="true" data-g><b>Pick 5 for me</b><span>A short daily list to review</span></button>
         <button class="provider" aria-pressed="false" data-g><b>Help me apply to 10</b><span>Resumes and forms ready</span></button>
         <button class="provider" aria-pressed="false" data-g><b>Only the best</b><span>Matches of 85 and above</span></button>
       </div>
       <div class="promise" style="border-color:var(--marigold);background:var(--marigold-soft)"><b>Before you start</b><ul><li>I prepare applications; you press Submit.</li><li>I never search LinkedIn or Naukri myself, and never ask for passwords.</li><li>Every AI call and its cost is shown in AI usage.</li></ul></div>`,
    ][s];
    v.innerHTML = `<div class="setup">
      <ol class="steps">${steps.map((t, i) => `<li ${i === s ? 'aria-current="step"' : ""} class="${i < s ? "done" : ""}"><span>${i < s ? "✓" : i + 1}</span>${t}</li>`).join("")}</ol>
      <section class="card">${body}
        <div class="nav-steps"><button class="btn" id="back" ${s === 0 ? "disabled" : ""}>Back</button><button class="btn btn-primary" id="next" ${s === 3 ? "hidden" : ""}>${s === steps.length - 1 ? "Start my search" : "Continue"}</button></div>
      </section></div>`;
    $("#back").addEventListener("click", () => { state.setupStep = Math.max(0, s - 1); setup(v); });
    $("#next").addEventListener("click", () => {
      if (s === steps.length - 1) { state.setupStep = 0; toast("Profile saved. The first run starts now."); location.hash = "#/overview"; runAgent(); return; }
      state.setupStep = s + 1; setup(v);
    });
    $$("[data-p]", v).forEach((b) => b.addEventListener("click", () => { state.provider = b.dataset.p; $$("[data-p]", v).forEach((x) => x.setAttribute("aria-pressed", x === b)); $("#pf").innerHTML = providerFields(); }));
    $$("[data-g]", v).forEach((b) => b.addEventListener("click", () => $$("[data-g]", v).forEach((x) => x.setAttribute("aria-pressed", x === b))));
    $$("[data-email]", v).forEach((b) => b.addEventListener("click", () => { state.emailOn = b.dataset.email === "yes"; toast(state.emailOn ? "Email connected, read-only" : "Skipped. You can connect it later in Settings."); state.setupStep = s + 1; setup(v); }));
  }

  // ---------- run agent (simulated) ----------
  function runAgent() {
    const pill = $("#agentPill"), txt = $("#agentText"), btn = $("#runNow");
    if (pill.classList.contains("running")) return;
    const phases = ["Searching the web and career pages", "Removing duplicates and filtering (no AI)", "Scoring 9 new postings with AI", "Done"];
    pill.classList.add("running"); btn.disabled = true;
    phases.forEach((p, i) => setTimeout(() => {
      txt.textContent = i < phases.length - 1 ? `Agent running: ${p}` : "Agent idle, next run tomorrow 07:30";
      if (i === phases.length - 1) {
        pill.classList.remove("running"); btn.disabled = false;
        addLog("score", "Manual run: 9 new postings, 7 filtered out without AI, 2 scored. 1 strong match.", 3120);
        toast("Run finished: 1 new strong match");
        if (location.hash.includes("log")) route();
      }
    }, i * 1300));
  }

  // ---------- boot ----------
  $("#runNow").addEventListener("click", runAgent);
  window.addEventListener("hashchange", route);
  let rt;
  window.addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(() => currentRender && currentRender($("#view")), 150); });
  route();
})();
