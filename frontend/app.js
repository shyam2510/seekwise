// Seekwise dashboard. Plain JS, hash routing.
// Live mode: talks to the local Python backend (python run.py).
// Demo mode: opened as a file or with no backend, it shows the fictional data in data.js.
(function () {
  let D = window.DEMO;
  let LIVE = false;
  const C = window.Charts;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();

  // local-only state used in demo mode
  const demo = { driftHandled: false, dismissed: new Set(), saved: new Set(["j3"]), answered: null, emailOn: false };
  const ui = { jobFilter: "all", jobSort: "score", logFilter: "all", setupStep: 0, provider: "openai" };

  const safeUrl = (u) => (/^https?:\/\//i.test(String(u || "")) ? u : "#");

  // ---------- API ----------
  async function api(method, path, body, isForm) {
    const opt = { method, headers: { "X-Seekwise": "1" } };
    if (body !== undefined) {
      if (isForm) opt.body = body;
      else { opt.body = JSON.stringify(body); opt.headers["Content-Type"] = "application/json"; }
    }
    const r = await fetch(path, opt);
    let data = {};
    try { data = await r.json(); } catch { /* non-JSON */ }
    if (!r.ok || data.ok === false) {
      const msg = data.message || data.detail || `Request failed (${r.status})`;
      throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
    }
    return data;
  }
  async function act(fn, okMsg) {
    try {
      const res = await fn();
      const msg = okMsg === undefined ? res?.message : okMsg.trim(); // okMsg " " means: stay quiet
      if (msg) toast(msg);
      return res;
    } catch (e) { toast(e.message); return null; }
  }
  async function refresh() {
    if (LIVE) {
      try { D = await api("GET", "/api/dashboard"); } catch (e) { toast(e.message); }
    }
    route();
  }

  // ---------- icons ----------
  const P = {
    overview: '<rect x="3" y="3" width="7" height="9" rx="2"/><rect x="14" y="3" width="7" height="5" rx="2"/><rect x="14" y="12" width="7" height="9" rx="2"/><rect x="3" y="16" width="7" height="5" rx="2"/>',
    jobs: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2"/><path d="M3 13h18"/>',
    resume: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 17h4"/>',
    profile: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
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
    lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  };
  const icon = (n, s = 18) => `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[n] || P.spark}</svg>`;
  const agentAvatar = `<span class="av" aria-hidden="true"><svg width="20" height="20" viewBox="0 0 32 32"><circle cx="14" cy="14" r="9" fill="none" stroke="#fff" stroke-width="3"/><path d="M21 21l7 7" stroke="#f0a202" stroke-width="3.5" stroke-linecap="round"/><circle cx="14" cy="14" r="3" fill="#f0a202"/></svg></span>`;
  const note = (title, body, actions = "") => `<div class="agent-note">${agentAvatar}<h3>${title}</h3><p>${body}</p>${actions ? `<div class="actions">${actions}</div>` : ""}</div>`;
  const empty = (title, body, cta = "") => `<div class="card empty"><h2>${title}</h2><p class="hint" style="margin-top:4px">${body}</p>${cta ? `<div style="margin-top:12px">${cta}</div>` : ""}</div>`;
  const firstName = () => (D.user?.name || "there").split(" ")[0];
  const greeting = () => { const h = new Date().getHours(); return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening"; };

  // ---------- routes ----------
  const routes = {
    overview: { title: "Overview", sub: () => `${greeting()}, ${firstName()}. Here is where your search stands.`, icon: "overview", render: overview },
    jobs: { title: "Job feed", sub: () => "Jobs found on the web and links you paste, scored against your profile.", icon: "jobs", render: jobs, count: () => jobList().filter((j) => j.status === "new").length },
    resume: { title: "Resume studio", sub: () => "Your resume, tailored per role. Nothing is added unless you confirm it.", icon: "resume", render: resume },
    applications: { title: "Applications", sub: () => "From saved to offer. You press Submit; the agent keeps the board up to date.", icon: "apps", render: applications },
    outreach: { title: "Outreach", sub: () => "Messages drafted for you to send yourself on LinkedIn.", icon: "outreach", render: outreach },
    profile: { title: "My profile", sub: () => "Everything the agent knows about you, and where each fact came from.", icon: "profile", render: profilePage },
    log: { title: "Agent log", sub: () => "Everything the agent did, when, and what it cost.", icon: "log", render: log },
    usage: { title: "AI usage", sub: () => "Tokens and estimated cost, by feature and by day.", icon: "usage", render: usage },
    settings: { title: "Settings", sub: () => "Your AI, your goals, your sources. All stored on this computer.", icon: "settings", render: settings },
    setup: { title: "First-time setup", sub: () => "Five short steps. After this, the agent does the work.", hidden: true, render: setup },
  };
  const hashParam = (k) => new URLSearchParams((location.hash.split("?")[1] || "")).get(k);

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
  let routeSeq = 0; // async views check this so a slow response never paints over a newer page
  function route() {
    routeSeq++;
    const key = (location.hash.replace(/^#\/?/, "") || "overview").split("?")[0];
    const k = routes[key] ? key : "overview";
    const r = routes[k];
    renderNav(k);
    $("#pageTitle").textContent = r.title;
    $("#pageSub").textContent = r.sub();
    document.title = `${r.title}, Seekwise`;
    $("#modeTag").textContent = LIVE ? (isMcp() ? "AI: your AI app (MCP)" : `AI: ${providerName(D.provider)}`) : "Demo data, nothing is real";
    C.hideTip();
    currentRender = r.render;
    r.render($("#view"));
    updatePill();
  }

  function toast(msg) {
    const t = $("#toast");
    t.textContent = msg;
    t.classList.add("show");
    clearTimeout(toast._t);
    toast._t = setTimeout(() => t.classList.remove("show"), 3600);
  }
  function showTipFor(ev, html) {
    let t = $(".chart-tip");
    if (!t) { t = document.createElement("div"); t.className = "chart-tip"; document.body.appendChild(t); }
    t.innerHTML = html; t.style.display = "block";
    const w = t.offsetWidth, h = t.offsetHeight;
    let left = ev.clientX + 14, top = ev.clientY - h - 10;
    if (left + w > innerWidth - 8) left = ev.clientX - w - 14;
    if (top < 8) top = ev.clientY + 16;
    t.style.left = left + "px"; t.style.top = top + "px";
  }

  // ---------- data helpers ----------
  function jobList() {
    if (LIVE) return D.jobs;
    return D.jobs.filter((j) => !demo.dismissed.has(j.id)).map((j) => ({ ...j, status: demo.saved.has(j.id) ? "saved" : j.status === "saved" ? "new" : j.status }));
  }
  const providerName = (p) => ({ demo: "demo mode (no AI)", openai: "OpenAI", gemini: "Gemini", claude: "Claude", ollama: "Ollama (local)", lmstudio: "LM Studio (local)", custom: "custom endpoint" }[p] || p);

  // ---------- overview ----------
  function overview(v) {
    const T = D.today;
    const remaining = Math.max(0, T.goalTarget - T.reviewed);
    const goalLine = { pick: `pick ${T.goalTarget} jobs a day`, apply: `apply to ${T.goalTarget} jobs a day`, exceptional: "only exceptional matches" }[T.goalMode] || `${T.goalTarget} a day`;
    const setupBanner = LIVE && !D.setupDone ? `<section class="span-12">${note("Let's set you up first", "Give me your resume once, tell me what you're looking for and connect your AI. Then I'll start searching.", `<a class="btn btn-primary btn-sm" href="#/setup">Start setup</a>`)}</section>` : "";
    v.innerHTML = `
    <div class="grid g-12">
      ${setupBanner}
      <section class="card span-7 today">
        <div id="ring"></div>
        <div>
          <h2>${remaining ? `${remaining} more ${remaining === 1 ? "pick" : "picks"} to review today` : "Today's goal is done"}</h2>
          <p class="hint">Your goal: ${goalLine}. Change it in Settings.</p>
          <ul>
            <li>Last run <b>${esc(T.lastRun)}</b>. ${T.scheduled ? `Next automatic run <b>${esc(T.nextRun)}</b>` : `Automatic runs are off. <a href="#/settings">Set a schedule</a>`}</li>
            <li><b>${T.ready} ${T.ready === 1 ? "application" : "applications"}</b> ready and waiting for you to press Submit</li>
            <li><b>${T.openQuestions} ${T.openQuestions === 1 ? "question" : "questions"}</b> about your resume ${T.openQuestions === 1 ? "needs" : "need"} your answer</li>
          </ul>
        </div>
      </section>
      <section class="span-5" id="driftSlot"></section>

      ${D.kpis.map((k) => `<section class="card span-3 kpi kpis"><span class="label">${esc(k.label)}</span><span class="value">${C.fmt(k.value)}</span><span class="delta ${k.trend}">${esc(k.delta)}</span></section>`).join("")}

      <section class="card span-6">
        <div class="card-head"><h2>Search funnel, last 30 days</h2><p>Hover a stage for what happens there</p></div>
        <div class="funnel" id="funnel"></div>
      </section>
      <section class="card span-6">
        <div class="card-head"><h2>Daily activity</h2><p>Last 14 days</p></div>
        <div class="legend"><span class="lg"><i style="background:${css("--s1")}"></i>Strong matches</span><span class="lg"><i style="background:${css("--s2")}"></i>Applications sent</span></div>
        <div class="chart" id="activity"></div>
      </section>

      <section class="card span-4"><div class="card-head"><h2>Match quality</h2><p>Jobs by score</p></div><div class="chart" id="scores"></div></section>
      <section class="card span-4"><div class="card-head"><h2>Where the matches are</h2><p>After your filter</p></div><div id="cities"></div></section>
      <section class="card span-4"><div class="card-head"><h2>Your goal and your applications</h2></div><div id="stack"></div>
        <p class="hint" style="margin-top:12px">Counted by Python from your applications. The AI is only asked to word the suggestion.</p></section>

      <section class="card span-6"><div class="card-head"><h2>Skills your matches ask for</h2><p>Share of strong matches</p></div><div id="skills"></div></section>
      <section class="card span-6"><div class="card-head"><h2>Today's picks</h2><a href="#/jobs">See all matches</a></div><div class="picks" id="picks"></div></section>
    </div>`;

    C.ring($("#ring"), { value: Math.min(T.reviewed, T.goalTarget), max: T.goalTarget, color: css("--marigold"), track: css("--line"), caption: "picks reviewed" });
    drawDrift();

    const ramp = ["#84b9f3", "#519ced", "#257de0", "#2370cd", "#1757ac", "#0e3d7e"];
    const fmax = Math.max(1, D.funnel[0].value);
    $("#funnel").innerHTML = D.funnel.map((f, i) => `<div class="f-row" tabindex="0" data-i="${i}"><span class="f-label">${f.stage}</span><span><span class="f-bar" style="display:block;width:${Math.max(1.2, (f.value / fmax) * 100)}%;background:${ramp[i]}"></span></span><span class="f-val">${f.value}</span></div>`).join("");
    $$("#funnel .f-row").forEach((r) => {
      const i = +r.dataset.i, f = D.funnel[i], prev = D.funnel[i - 1];
      r.addEventListener("pointermove", (ev) => showTipFor(ev, `<div class="tip-head">${f.stage}: ${f.value}</div>${prev && prev.value ? `<div>${Math.round((f.value / prev.value) * 100)}% of the previous stage</div>` : ""}${f.note ? `<div>${esc(f.note)}</div>` : ""}`));
      r.addEventListener("pointerleave", C.hideTip);
    });

    C.line($("#activity"), { labels: D.days, series: [{ name: "Matches", values: D.matchesPerDay, color: css("--s1") }, { name: "Applied", values: D.appliedPerDay, color: css("--s2") }], directLabels: true, aria: "Daily strong matches and applications, last 14 days" });
    if (D.scoreBins.some((b) => b.value)) C.columns($("#scores"), { items: D.scoreBins, color: css("--s1"), aria: "Jobs by match score" });
    else $("#scores").innerHTML = `<p class="hint">Scores appear after the first run.</p>`;
    if (D.cities.length) C.bars($("#cities"), { items: D.cities.map((c) => ({ label: c.name, value: c.value, tip: `${c.name}: ${c.value} jobs` })), color: css("--s1") });
    else $("#cities").innerHTML = `<p class="hint">Cities appear after the first run.</p>`;
    const dr = D.drift;
    if (dr && dr.keys && dr.keys.length) {
      const pal = [css("--s1"), css("--s2"), css("--s3")];
      C.stacked($("#stack"), { keys: dr.keys, colors: pal, rows: [{ label: "Your stated goal", parts: dr.stated }, { label: "Your applications", parts: dr.actual }].map((r) => ({ ...r, parts: r.parts.filter((p) => p.value > 0) })), colorOf: (name) => pal[dr.keys.indexOf(name)] });
    } else $("#stack").innerHTML = `<p class="hint">Once you've applied to a few jobs, this compares them with the roles you said you wanted.</p>`;
    if (D.skillsDemand.length) C.bars($("#skills"), {
      items: D.skillsDemand.map((s) => ({ label: s.skill, value: s.pct, badge: s.have ? "On your resume" : s.asked ? "Asked you" : "Not on resume", badgeClass: s.have ? "good" : "warn", tip: `${s.pct}% of strong matches ask for ${esc(s.skill)}` })),
      color: css("--s1"), max: 100, format: (x) => x + "%",
    });
    else $("#skills").innerHTML = `<p class="hint">Appears once there are strong matches.</p>`;
    const picks = jobList().filter((j) => j.status === "new").slice(0, 4);
    $("#picks").innerHTML = picks.length ? picks.map((j) => `
      <div class="pick">${C.scoreBadge(j.score)}<div><h3>${esc(j.title)}</h3><p>${esc(j.company)}, ${esc(j.city)}${j.ctc ? `, ${esc(j.ctc)}` : ""}</p></div>
      <a class="btn btn-sm" href="#/resume?job=${j.id}">Tailor</a></div>`).join("") : `<p class="hint">No new picks right now. Run the agent or paste a job link in the job feed.</p>`;
  }

  function drawDrift() {
    const slot = $("#driftSlot");
    if (!slot) return;
    const dr = D.drift;
    if (!LIVE && demo.driftHandled) { slot.innerHTML = note("Search updated", esc(demo.driftHandled)); return; }
    if (!dr || !dr.message) {
      slot.innerHTML = note("No change in direction", "I compare what you apply to with the roles you asked for. If they start to differ, I'll ask you here before changing anything.");
      return;
    }
    slot.innerHTML = note("Your search seems to be shifting", esc(dr.message),
      `<button class="btn btn-primary btn-sm" data-d="both">Yes, search both</button><button class="btn btn-sm" data-d="switch">Switch to the new direction</button><button class="btn btn-ghost btn-sm" data-d="no">Keep my original goal</button>`);
    $$("button[data-d]", slot).forEach((b) => b.addEventListener("click", async () => {
      if (LIVE) {
        const r = await act(() => api("POST", `/api/suggestions/${dr.id}`, { action: b.dataset.d }));
        if (r) refresh();
        return;
      }
      demo.driftHandled = { both: "From tomorrow I'll search manual and automation testing roles.", switch: "From tomorrow I'll search automation testing roles only.", no: "Got it. I'll keep to your original goal and won't ask again for 30 days." }[b.dataset.d];
      D.log.unshift({ time: "Just now", kind: "drift", text: `You answered the drift suggestion. ${demo.driftHandled}`, tokens: 0 });
      drawDrift(); toast("Search preferences updated");
    }));
  }

  // ---------- jobs ----------
  function jobs(v) {
    const all = jobList();
    const cats = [...new Set(all.map((j) => j.category).filter(Boolean))].slice(0, 4);
    const filters = [["all", "All"], ...cats.map((c) => [c, c]), ["strong", "Strong matches (70+)"], ["saved", "Saved"]];
    let list = all.filter((j) => j.status === "new" || j.status === "saved" || ui.jobFilter === "all");
    if (ui.jobFilter === "strong") list = list.filter((j) => j.score >= 70);
    else if (ui.jobFilter === "saved") list = list.filter((j) => j.status === "saved");
    else if (ui.jobFilter !== "all") list = list.filter((j) => j.category === ui.jobFilter);
    list = [...list];
    if (ui.jobSort === "score") list.sort((a, b) => b.score - a.score);
    else if (LIVE) list.sort((a, b) => (b.foundAt || "").localeCompare(a.foundAt || ""));

    v.innerHTML = `
      <div class="agent-note" style="margin-bottom:16px">${agentAvatar}
        <h3>Found a job on LinkedIn, Naukri or anywhere else?</h3>
        <p>I don't search LinkedIn or Naukri myself because their rules ban bots, and your account could be restricted. Paste the link, and for those two sites also paste the job description, and I'll score it.</p>
        <form id="pasteForm" style="display:grid;gap:8px;margin-top:8px;grid-column:2">
          <div style="display:flex;gap:8px;flex-wrap:wrap"><input name="url" aria-label="Job link" placeholder="https://..." class="in-note" style="flex:1;min-width:220px">
          <button class="btn btn-primary btn-sm">Add this job</button></div>
          <details><summary class="hint" style="cursor:pointer">Paste the job description too</summary><textarea name="text" aria-label="Job description" class="in-note" style="width:100%;min-height:90px;margin-top:6px" placeholder="Copy the whole job description from the posting and paste it here"></textarea></details>
        </form>
      </div>
      <div class="filters" role="group" aria-label="Filter jobs">
        ${filters.map(([k, l]) => `<button class="seg-btn" aria-pressed="${ui.jobFilter === k}" data-f="${esc(k)}">${esc(l)}</button>`).join("")}
        <label class="hint" style="margin-left:auto">Sort <select id="sort"><option value="score">Best match</option><option value="new" ${ui.jobSort === "new" ? "selected" : ""}>Newest</option></select></label>
      </div>
      <div class="jobs">${list.length ? list.map(jobCard).join("") : empty(LIVE && !D.setupDone ? "Set up first" : "No jobs in this view", LIVE && !D.setupDone ? "Add your resume and preferences, then run the agent." : "Try another filter, run the agent, or paste a job link above.", LIVE && !D.setupDone ? `<a class="btn btn-primary" href="#/setup">Start setup</a>` : "")}</div>`;

    $$(".seg-btn", v).forEach((b) => b.addEventListener("click", () => { ui.jobFilter = b.dataset.f; jobs(v); }));
    $("#sort").addEventListener("change", (e) => { ui.jobSort = e.target.value; jobs(v); });
    $("#pasteForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const url = e.target.url.value.trim(), text = e.target.text.value.trim();
      if (!url && !text) { toast("Paste a job link or description first"); return; }
      if (!LIVE) { toast("In the demo nothing is saved. Run Seekwise on your computer to add real jobs."); return; }
      const btn = e.target.querySelector("button"); btn.disabled = true; btn.textContent = "Reading...";
      const r = await act(() => api("POST", "/api/jobs/paste", { url, text }));
      btn.disabled = false; btn.textContent = "Add this job";
      if (r && r.ok) { e.target.reset(); refresh(); }
    });
    $$("[data-act]", v).forEach((b) => b.addEventListener("click", async () => {
      const id = b.dataset.id, a = b.dataset.act;
      if (LIVE) {
        const path = a === "save" ? (b.getAttribute("aria-pressed") === "true" ? "unsave" : "save") : "hide";
        const r = await act(() => api("POST", `/api/jobs/${id}/${path}`), a === "hide" ? "Hidden. It won't show again." : path === "save" ? "Saved to Applications" : "Removed from saved");
        if (r) refresh();
        return;
      }
      if (a === "save") { demo.saved.has(id) ? demo.saved.delete(id) : demo.saved.add(id); toast(demo.saved.has(id) ? "Saved to Applications" : "Removed from saved"); }
      if (a === "hide") { demo.dismissed.add(id); toast("Hidden. It won't show again."); renderNav("jobs"); }
      jobs(v);
    }));
  }
  function jobCard(j) {
    const saved = j.status === "saved";
    const place = j.city === j.mode || j.mode === "Mode not stated" ? esc(j.city) : `${esc(j.city)}, ${esc(j.mode)}`;
    const kind = j.kind ? (j.kind === "GCC" ? ", global capability centre" : `, ${esc(j.kind.toLowerCase())} company`) : "";
    return `<article class="card job">
      ${C.scoreBadge(j.score)}
      <div>
        <h3>${esc(j.title)}</h3>
        <p class="co">${esc(j.company)}${kind}${j.url ? `, <a href="${esc(safeUrl(j.url))}" target="_blank" rel="noopener">open the posting</a>` : ""}</p>
        <div class="facts">
          <span class="chip">${place}</span><span class="chip">${esc(j.exp)}</span>
          <span class="chip ${j.ctc ? "good" : ""}">${esc(j.ctc || "CTC not listed")}</span>
          <span class="chip">${esc(j.notice.startsWith("Notice") ? j.notice : "Notice: " + j.notice)}</span>
          <span class="chip">${esc(j.posted)}</span><span class="chip">Source: ${esc(j.source)}</span>
          ${j.status !== "new" && j.status !== "saved" ? `<span class="chip warn">${esc(j.status)}</span>` : ""}
        </div>
        <div class="why">
          <div><h4>Why it fits</h4><ul>${j.reasons.map((r) => `<li>${esc(r)}</li>`).join("")}</ul></div>
          <div><h4>Gaps</h4><ul>${j.missing.length ? j.missing.map((r) => `<li>${esc(r)}</li>`).join("") : "<li>None found</li>"}</ul></div>
        </div>
      </div>
      <div class="side-actions">
        <a class="btn btn-primary" href="#/resume?job=${j.id}">Tailor my resume</a>
        <button class="btn" data-act="save" data-id="${j.id}" aria-pressed="${saved}">${saved ? "Saved" : "Save"}</button>
        <button class="btn btn-ghost" data-act="hide" data-id="${j.id}">Not for me</button>
      </div>
    </article>`;
  }

  // ---------- resume studio ----------
  async function resume(v) {
    const jobs_ = jobList();
    let jobId = hashParam("job");
    if (!LIVE) return resumeDemo(v);
    if (!jobId) {
      const ready = D.applications["Ready to submit"][0];
      jobId = ready ? ready.jobId : jobs_[0]?.id;
    }
    if (!jobId) { v.innerHTML = empty("No job picked yet", "Open a job in the job feed and press Tailor my resume.", `<a class="btn btn-primary" href="#/jobs">Go to the job feed</a>`); return; }
    v.innerHTML = `<p class="hint">Loading...</p>`;
    const my = routeSeq;
    let R;
    try { R = await api("GET", `/api/jobs/${jobId}/resume`); } catch (e) { if (my === routeSeq) v.innerHTML = empty("Couldn't load this job", esc(e.message)); return; }
    if (my !== routeSeq) return;
    const master = R.master.map((f) => ({ section: f.section, text: f.text, src: f.source }));
    const tailored = (R.resume?.lines || []).map((l, i) => ({ idx: i, section: l.section, text: l.text, src: l.source, change: l.change, flags: l.flags || [] }));
    drawResume(v, {
      job: R.job, master, tailored, hasResume: !!R.resume,
      questions: R.questions.map((q) => ({ id: q.id, skill: q.skill, ask: q.question, state: q.state })),
      choices: jobs_.slice(0, 30), profile: R.profile, checks: R.checks || [], ready: !!R.ready,
    });
  }
  function resumeDemo(v) {
    const job = D.jobs.find((j) => j.id === D.resume.jobId);
    const tailored = [...D.resume.tailored];
    const q = D.resume.questions[0];
    if (demo.answered?.yes) tailored.push({ section: "Experience", text: demo.answered.text, src: "Your answer, 5 Dec", change: "added after you confirmed" });
    drawResume(v, { job, master: D.resume.master, tailored, hasResume: true, questions: [{ ...q, state: demo.answered ? (demo.answered.yes ? "yes" : "no") : "open" }], choices: [], ready: true, checks: [] });
  }
  function drawResume(v, M) {
    const openQ = M.questions.filter((q) => q.state === "open");
    const doneQ = M.questions.filter((q) => q.state !== "open");
    const isNum = (q) => /^number:/.test(q.skill || "");
    const qLabel = (q) => isNum(q) ? (q.state === "yes" ? "a number added" : "a number skipped") : `${q.skill} (${q.state === "yes" ? "added" : "left out"})`;
    const P = M.profile;
    const dlHref = LIVE ? `/api/jobs/${M.job.id}/resume.docx` : "#";
    const dlBtn = !M.hasResume ? "" : M.ready || !LIVE
      ? `<a class="btn btn-primary" href="${dlHref}" ${LIVE ? "" : "data-demo-dl"}>Download Word</a>`
      : `<a class="btn" href="${dlHref}?force=1" title="Some checks below haven't passed yet">Download anyway</a>`;
    const rulesRow = M.hasResume && P ? `
        <section class="card span-5">
          <h2>Written for</h2>
          <label class="hint" style="display:block;margin-top:8px"><select id="pickProfile">${P.options.map((o) => `<option value="${o.key}" ${o.key === P.key ? "selected" : ""}>${esc(o.label)}</option>`).join("")}</select></label>
          <p class="hint" style="margin-top:6px">${esc(P.reason)}.</p>
          <p style="margin-top:8px">${esc(P.summary)}</p>
          <p class="hint" style="margin-top:4px">Up to ${P.pages} page${P.pages > 1 ? "s" : ""}. ${esc(P.photo)}</p>
        </section>
        <section class="card span-7">
          <h2>Before you download</h2>
          <ul class="checks">${M.checks.map((c) => `<li class="${c.ok ? "ok" : "todo"}"><span class="tick" aria-hidden="true">${c.ok ? "✓" : "!"}</span><div><b>${esc(c.item)}</b><span class="hint">${esc(c.detail)}</span></div></li>`).join("")}</ul>
        </section>` : "";
    v.innerHTML = `
      <div class="grid g-12">
        <section class="card span-8">
          <div class="card-head" style="align-items:center"><h2>Tailoring for ${esc(M.job.title)}, ${esc(M.job.company)}</h2>${M.job.score != null ? C.scoreBadge(M.job.score) : ""}</div>
          ${M.choices.length ? `<label class="hint">Another job: <select id="pickJob">${M.choices.map((j) => `<option value="${j.id}" ${String(j.id) === String(M.job.id) ? "selected" : ""}>${esc(j.title)}, ${esc(j.company)}</option>`).join("")}</select></label>` : ""}
          <div class="rule">${icon("lock")}<span>I only use what is in your resume or what you have told me. Every line shows where it came from. If the role needs something I can't find, I ask you instead of adding it.</span></div>
        </section>
        <section class="card span-4">
          <h2>Next steps</h2>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px">
            ${dlBtn}
            <button class="btn" id="retailor">${M.hasResume ? "Tailor again" : "Tailor my resume"}</button>
            <button class="btn" id="note">Draft a LinkedIn note</button>
            ${M.job.applyUrl ? `<a class="btn" href="${esc(safeUrl(M.job.applyUrl))}" target="_blank" rel="noopener">Open the application form</a>` : ""}
            <button class="btn btn-ghost" id="submitted">I've submitted it</button>
          </div>
        </section>
        <section class="span-12" id="qSlot">${openQ.map((q) => `<div class="q-card" data-q="${q.id}" ${isNum(q) ? "data-num" : ""}>${isNum(q)
            ? note("One number would make this line stronger", esc(q.ask), `<button class="btn btn-primary btn-sm" data-a="yes">Add a number</button><button class="btn btn-sm" data-a="no">I don't know</button>`)
            : note("One question before I finish", esc(q.ask), `<button class="btn btn-primary btn-sm" data-a="yes">Yes, I have</button><button class="btn btn-sm" data-a="no">No, leave it out</button>`)}</div>`).join("")}
          ${doneQ.length ? `<p class="hint" style="margin-top:10px">Answered: ${doneQ.map((q) => esc(qLabel(q))).join(", ")}</p>` : ""}</section>
        ${rulesRow}
        <section class="span-12 resume-cols">
          <div class="card"><h2>Your master profile</h2>${masterHtml(M.master)}</div>
          <div class="card"><h2>Tailored for this role</h2>${M.tailored.map((l) => line(l, true)).join("") || `<p class="hint" style="margin-top:8px">Not tailored yet. Press Tailor my resume.</p>`}</div>
        </section>
      </div>`;

    $("#pickJob")?.addEventListener("change", (e) => { location.hash = `#/resume?job=${e.target.value}`; });
    $("#pickProfile")?.addEventListener("change", async (e) => {
      const r = await act(() => api("POST", `/api/jobs/${M.job.id}/resume/profile`, { profile: e.target.value }));
      if (r) resume(v);
    });
    $$("[data-fix]", v).forEach((b) => b.addEventListener("click", async () => {
      if (!LIVE) { toast("Run Seekwise on your computer to fix words."); return; }
      b.disabled = true;
      const r = await act(() => api("POST", `/api/jobs/${M.job.id}/resume/word`, { line: Number(b.dataset.line), word: b.dataset.word, action: b.dataset.fix }));
      if (r) resume(v); else b.disabled = false;
    }));
    $("[data-demo-dl]")?.addEventListener("click", (e) => { e.preventDefault(); toast("In the demo there's nothing to download. Run Seekwise on your computer."); });
    $("#retailor").addEventListener("click", async (e) => {
      if (!LIVE) { toast("The demo shows a finished example. Run Seekwise on your computer to tailor real resumes."); return; }
      e.target.disabled = true; e.target.textContent = "Tailoring...";
      const r = await act(() => api("POST", `/api/jobs/${M.job.id}/tailor`), "Tailored. Check the questions, if any.");
      if (r) { await refresh(); }
      else { e.target.disabled = false; e.target.textContent = "Tailor my resume"; }
    });
    $("#note").addEventListener("click", async () => {
      if (!LIVE) { location.hash = "#/outreach"; return; }
      const r = await act(() => api("POST", `/api/jobs/${M.job.id}/outreach`, { kind: "Connection note", recipient: "Hiring manager" }), "Drafted. Edit it and send it yourself.");
      if (r) { await refresh(); location.hash = "#/outreach"; }
    });
    $("#submitted").addEventListener("click", async () => {
      if (!LIVE) { toast("Moved to Applied (demo only)"); return; }
      const r = await act(() => api("POST", `/api/jobs/${M.job.id}/stage`, { stage: "applied" }), "Moved to Applied. Good luck!");
      if (r) refresh();
    });
    $$("[data-q]", v).forEach((card) => {
      const qid = card.dataset.q;
      $$("[data-a]", card).forEach((b) => b.addEventListener("click", async () => {
        if (b.dataset.a === "no") {
          if (LIVE) { const r = await act(() => api("POST", `/api/questions/${qid}`, { yes: false })); if (r) refresh(); }
          else { demo.answered = { yes: false }; toast("Left out."); resume(v); }
          return;
        }
        const acts = card.querySelector(".actions");
        const num = card.hasAttribute("data-num");
        acts.outerHTML = num
          ? `<form class="actions qf" style="grid-column:2"><input aria-label="The number" class="in-note" style="flex:1;min-width:240px" placeholder="e.g. about 40 test cases, or from 20 minutes to 2"><button class="btn btn-primary btn-sm">Add it</button></form>`
          : `<form class="actions qf" style="grid-column:2"><textarea aria-label="Describe your experience" class="in-note" style="flex:1;min-width:240px;min-height:64px" placeholder="In one or two lines: what did you do with it? I'll use your words.">${LIVE ? "" : "Set up nightly Jenkins jobs that ran the Selenium regression suite and posted results to Slack."}</textarea><button class="btn btn-primary btn-sm">Add to my profile</button></form>`;
        card.querySelector(".qf").addEventListener("submit", async (e) => {
          e.preventDefault();
          const text = e.target.querySelector("textarea, input").value.trim();
          if (LIVE) {
            e.target.querySelector("button").disabled = true;
            const r = await act(() => api("POST", `/api/questions/${qid}`, { yes: true, text }));
            if (r) refresh(); else e.target.querySelector("button").disabled = false;
          } else { demo.answered = { yes: true, text }; toast("Added, and saved to your master profile"); resume(v); }
        });
      }));
    });
  }
  function masterHtml(master) {
    if (!master.length) return `<p class="hint">No facts yet. <a href="#/setup">Add your resume</a>.</p>`;
    const skills = master.filter((l) => l.section === "skill");
    const rest = master.filter((l) => l.section !== "skill");
    const skillBox = skills.length ? `<div class="r-line"><div class="sec">Skills</div><div class="facts" style="display:flex;flex-wrap:wrap;gap:6px;margin-top:4px">${skills.map((k) => `<span class="chip ${/^Your answer/.test(k.src) ? "good" : ""}" title="${esc(k.src)}">${esc(k.text)}</span>`).join("")}</div><div class="src"><span class="chip">From your resume and your answers</span></div></div>` : "";
    const edu = rest.filter((l) => l.section === "education"), other = rest.filter((l) => l.section !== "education");
    return other.map((l) => line(l, false)).join("") + skillBox + edu.map((l) => line(l, false)).join("");
  }
  function line(l, tailored) {
    const ch = l.change || "same";
    const cls = !tailored ? "" : ch === "same" || ch === "moved up" ? "" : /added after/.test(ch) || /^Your answer/.test(l.src || "") ? "new" : "changed";
    const sec = { summary: "Summary", experience: "Experience", skill: "Skill", education: "Education", project: "Project", other: "Other" }[l.section] || l.section;
    const flags = tailored ? l.flags || [] : [];
    let body = esc(l.text);
    flags.forEach((f) => { body = body.replace(new RegExp(`(^|[^\\w-])(${f.word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})(?![\\w-])`, "i"), `$1<mark class="flag" title="${esc(f.why)}">$2</mark>`); });
    const fixes = flags.map((f) => `<span class="fix"><span class="hint">${esc(f.why)}:</span>
        <button class="btn btn-sm" data-fix="swap" data-line="${l.idx}" data-word="${esc(f.key)}">${f.swap ? `Use “${esc(f.swap)}”` : `Cut “${esc(f.word)}”`}</button>
        <button class="btn btn-sm btn-ghost" data-fix="keep" data-line="${l.idx}" data-word="${esc(f.key)}">Keep</button></span>`).join("");
    return `<div class="r-line ${cls} ${flags.length ? "flagged" : ""}"><div class="sec">${esc(sec)}</div><div>${body}</div>${fixes ? `<div class="fixes">${fixes}</div>` : ""}<div class="src"><span class="chip">${esc(l.src)}</span>${tailored && ch !== "same" ? `<span class="chip ${cls === "new" ? "good" : ""}">${esc(ch)}</span>` : ""}</div></div>`;
  }

  // ---------- applications ----------
  const STAGES = [["saved", "Saved"], ["ready", "Ready to submit"], ["applied", "Applied"], ["interview", "Interview"], ["offer", "Offer"], ["closed", "Closed"]];
  function applications(v) {
    const total = Object.values(D.applications).reduce((a, b) => a + b.length, 0);
    v.innerHTML = `
      <p class="hint" style="margin-bottom:14px">"Ready to submit" means your resume is tailored for that job. Open the company's form, review it and submit it yourself. The agent never presses Submit.</p>
      ${total === 0 ? empty("No applications yet", "Save a job or tailor your resume for one, and it shows up here.", `<a class="btn btn-primary" href="#/jobs">Go to the job feed</a>`) : ""}
      <div class="board">${Object.entries(D.applications).map(([col, items]) => `
        <section class="col" aria-label="${col}"><h2>${col}<span>${items.length}</span></h2>
          ${items.map((a) => `<div class="tile ${col === "Ready to submit" ? "hot" : ""}"><b>${esc(a.title)}</b>${esc(a.company)}<div class="m">${esc(a.meta)}</div>
            ${col === "Ready to submit" ? `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px">${a.applyUrl ? `<a class="btn btn-marigold btn-sm" href="${esc(safeUrl(a.applyUrl))}" target="_blank" rel="noopener">Open the form</a>` : `<button class="btn btn-marigold btn-sm" data-open>Open the form</button>`}</div>` : ""}
            ${LIVE ? `<label class="hint move">Move to <select data-move="${a.jobId}">${STAGES.map(([k, l]) => `<option value="${k}" ${k === a.stage ? "selected" : ""}>${l}</option>`).join("")}</select></label>` : ""}
          </div>`).join("") || `<p class="hint" style="padding:4px">Nothing here yet</p>`}
        </section>`).join("")}
      </div>`;
    $$("[data-open]", v).forEach((b) => b.addEventListener("click", () => toast("Opens the company's career page so you can review and submit it yourself.")));
    $$("[data-move]", v).forEach((s) => s.addEventListener("change", async () => {
      const r = await act(() => api("POST", `/api/jobs/${s.dataset.move}/stage`, { stage: s.value }), "Moved");
      if (r) refresh();
    }));
  }

  // ---------- outreach ----------
  function outreach(v) {
    v.innerHTML = `
      <div class="rule" style="margin:0 0 14px">${icon("lock")}<span>Seekwise never logs into LinkedIn and never sends messages for you. Copy a draft and send it yourself. Connection notes stay under 200 characters.</span></div>
      ${D.outreach.length ? `<div class="grid g-12">${D.outreach.map((o) => `
        <section class="card span-6">
          <div class="card-head"><h2>${esc(o.kind)}: ${esc(o.to)}</h2><span class="chip ${o.status.startsWith("Sent") ? "good" : ""}">${esc(o.status)}</span></div>
          <p class="hint" style="margin-bottom:8px">${esc(o.company)}</p>
          <textarea data-o="${o.id}" data-limit="${o.kind === "Connection note" ? 200 : o.kind === "Referral ask" ? 300 : 600}" aria-label="Message draft" style="width:100%;min-height:110px;border:1px solid var(--line);border-radius:10px;padding:10px">${esc(o.text)}</textarea>
          <div style="display:flex;justify-content:space-between;align-items:center;margin-top:8px;gap:8px;flex-wrap:wrap">
            <span class="hint" data-cnt="${o.id}"></span>
            <span style="display:flex;gap:8px"><button class="btn btn-sm" data-copy="${o.id}">Copy</button>${o.status.startsWith("Sent") ? "" : `<button class="btn btn-sm btn-ghost" data-sent="${o.id}">I sent it</button>`}</span>
          </div>
        </section>`).join("")}</div>` : empty("No drafts yet", "Open a job in the resume studio and press Draft a LinkedIn note.", `<a class="btn btn-primary" href="#/resume">Open the resume studio</a>`)}`;
    const count = (ta) => {
      const n = ta.value.length, lim = +ta.dataset.limit, c = $(`[data-cnt="${ta.dataset.o}"]`);
      c.textContent = `${n} / ${lim} characters`;
      c.style.color = n > lim ? "var(--critical)" : "";
    };
    $$("textarea[data-o]", v).forEach((ta) => {
      count(ta);
      ta.addEventListener("input", () => count(ta));
      if (LIVE) ta.addEventListener("change", () => api("PATCH", `/api/outreach/${ta.dataset.o}`, { text: ta.value }).catch((e) => toast(e.message)));
    });
    $$("[data-copy]", v).forEach((b) => b.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText($(`textarea[data-o="${b.dataset.copy}"]`).value); toast("Copied. Paste it into LinkedIn yourself."); }
      catch { toast("Select the text and copy it manually"); }
    }));
    $$("[data-sent]", v).forEach((b) => b.addEventListener("click", async () => {
      const d = new Date(); const stamp = `Sent by you, ${d.getDate()} ${d.toLocaleString("en", { month: "short" })}`;
      if (LIVE) { const r = await act(() => api("PATCH", `/api/outreach/${b.dataset.sent}`, { status: stamp }), "Marked as sent"); if (r) refresh(); }
      else toast("Marked as sent (demo only)");
    }));
  }

  // ---------- my profile ----------
  async function profilePage(v) {
    if (!LIVE) {
      v.innerHTML = `${note("This is where your facts live", "When Seekwise runs on your computer, this page lists every fact taken from your resume and your answers, each with its source. You can remove anything that's wrong or add something that's missing.")}
        <div class="card" style="margin-top:16px"><h2>Example</h2>${D.resume.master.map((l) => line({ ...l, section: l.section.toLowerCase() }, false)).join("")}</div>`;
      return;
    }
    v.innerHTML = `<p class="hint">Loading...</p>`;
    const my = routeSeq;
    let R;
    try { R = await api("GET", "/api/profile"); } catch (e) { if (my === routeSeq) v.innerHTML = empty("Couldn't load your profile", esc(e.message)); return; }
    if (my !== routeSeq) return;
    if (!R.facts.length) { v.innerHTML = empty("No profile yet", "Give me your resume or a few lines about yourself, once.", `<a class="btn btn-primary" href="#/setup">Start setup</a>`); return; }
    const groups = [["summary", "Summary"], ["experience", "Experience"], ["project", "Projects"], ["skill", "Skills"], ["education", "Education"], ["other", "Other"]];
    v.innerHTML = `
      <div class="grid g-12">
        <section class="card span-8">
          ${groups.map(([k, label]) => {
            const fs = R.facts.filter((f) => f.section === k);
            if (!fs.length) return "";
            if (k === "skill") return `<h2 style="margin-top:6px">${label}</h2><div class="facts" style="display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 18px">${fs.map((f) => `<span class="chip">${esc(f.text)}<button class="x" data-del="${f.id}" aria-label="Remove ${esc(f.text)}">×</button></span>`).join("")}</div>`;
            return `<h2 style="margin-top:6px">${label}</h2>${fs.map((f) => `<div class="r-line"><div>${esc(f.text)}</div><div class="src" style="justify-content:space-between"><span class="chip">${esc(f.source)}</span><button class="btn btn-ghost btn-sm" data-del="${f.id}">Remove</button></div></div>`).join("")}<div style="height:14px"></div>`;
          }).join("")}
        </section>
        <section class="span-4" style="display:grid;gap:16px;align-content:start">
          <div class="card"><h2>Add something I missed</h2>
            <form id="addFact" style="margin-top:10px">
              <div class="field"><label for="fs">Type</label><select id="fs"><option value="experience">Experience</option><option value="skill">Skill</option><option value="project">Project</option><option value="education">Education</option></select></div>
              <div class="field"><label for="ft">In your own words</label><textarea id="ft" style="min-height:80px" placeholder="e.g. Set up nightly Jenkins jobs for our regression suite"></textarea></div>
              <button class="btn btn-primary">Add to my profile</button>
            </form></div>
          <div class="card"><h2>New resume?</h2><p class="hint" style="margin:4px 0 10px">Replaces the facts taken from your old resume. Your answers, preferences, AI and schedule stay as they are.</p>
            <label class="drop" id="ndrop" style="padding:14px">${icon("resume", 22)}<p style="margin-top:4px"><b>Drop it here</b> or <span style="color:var(--primary);text-decoration:underline;cursor:pointer">browse</span></p><p class="hint" id="nfname">PDF, Word or text</p><input type="file" id="nfile" accept=".pdf,.docx,.txt,.md" hidden></label>
            <button class="btn" id="nupload" style="margin-top:10px">Update my profile</button></div>
        </section>
      </div>`;
    $$("[data-del]", v).forEach((b) => b.addEventListener("click", async () => {
      const r = await act(() => api("DELETE", `/api/profile/facts/${b.dataset.del}`), "Removed. Scores will refresh on the next run.");
      if (r) profilePage(v);
    }));
    const nfile = $("#nfile"), ndrop = $("#ndrop");
    nfile.addEventListener("change", () => { $("#nfname").textContent = nfile.files[0] ? `Selected: ${nfile.files[0].name}` : "PDF, Word or text"; });
    ndrop.addEventListener("dragover", (e) => { e.preventDefault(); ndrop.style.borderColor = "var(--primary)"; });
    ndrop.addEventListener("dragleave", () => { ndrop.style.borderColor = ""; });
    ndrop.addEventListener("drop", (e) => { e.preventDefault(); ndrop.style.borderColor = ""; if (e.dataTransfer.files[0]) { nfile.files = e.dataTransfer.files; $("#nfname").textContent = `Selected: ${nfile.files[0].name}`; } });
    $("#nupload").addEventListener("click", async (e) => {
      if (!nfile.files[0]) { toast("Pick your new resume first"); return; }
      const fd = new FormData(); fd.append("file", nfile.files[0]);
      e.target.disabled = true; e.target.textContent = "Reading your resume...";
      const r = await act(() => api("POST", "/api/profile/resume", fd, true), " ");
      e.target.disabled = false; e.target.textContent = "Update my profile";
      if (r) { toast(`Updated: ${r.facts} facts from your new resume`); refresh(); profilePage(v); }
    });
    $("#addFact").addEventListener("submit", async (e) => {
      e.preventDefault();
      const text = $("#ft").value.trim();
      if (text.length < 2) { toast("Write something first"); return; }
      const r = await act(() => api("POST", "/api/profile/facts", { section: $("#fs").value, text }), "Added to your profile");
      if (r) profilePage(v);
    });
  }

  // ---------- log ----------
  const kindIcon = { run: "run", search: "search", filter: "filter", score: "score", drift: "drift", tailor: "tailor", outreach: "outreach", portal: "portal", email: "email", budget: "budget", profile: "profile", mcp: "spark" };
  function log(v) {
    const kinds = [["all", "Everything"], ["ai", "Used AI"], ["noai", "No AI"]];
    const list = D.log.filter((l) => ui.logFilter === "all" || (ui.logFilter === "ai" ? l.tokens > 0 : l.tokens === 0));
    v.innerHTML = `
      <div class="filters" role="group" aria-label="Filter log">${kinds.map(([k, l]) => `<button class="seg-btn" aria-pressed="${ui.logFilter === k}" data-k="${k}">${l}</button>`).join("")}</div>
      ${list.length ? `<section class="card"><ul class="timeline">${list.map((l) => `
        <li><span class="t">${esc(l.time)}</span><span class="ic ${l.tokens ? "ai" : ""}">${icon(kindIcon[l.kind] || "spark", 16)}</span><span class="txt">${esc(l.text)}</span><span class="tok">${l.tokens ? C.fmt(l.tokens) + " tokens" : l.kind === "mcp" || /^Your chat AI/.test(l.text) ? "Your chat AI" : "No AI used"}</span></li>`).join("")}
      </ul></section>` : empty("Nothing logged yet", "Everything the agent does will appear here, with its token cost.")}`;
    $$("[data-k]", v).forEach((b) => b.addEventListener("click", () => { ui.logFilter = b.dataset.k; log(v); }));
  }

  // ---------- usage ----------
  function usage(v) {
    const U = D.usage;
    const pct = Math.min(100, Math.round((U.usedToday / Math.max(1, U.budgetDaily)) * 100));
    const total = U.byFeature.reduce((a, b) => a + b.tokens, 0);
    v.innerHTML = `
      ${LIVE && D.provider === "demo" ? `<div style="margin-bottom:16px">${note("You're in demo mode", "Scoring and tailoring use simple rules, so nothing here costs tokens. Connect an AI in Settings for better results; every call will then be counted here.", `<a class="btn btn-primary btn-sm" href="#/settings">Connect an AI</a>`)}</div>` : ""}
      <div class="grid g-12">
        <section class="card span-4 kpi"><span class="label">Used today</span><span class="value">${C.fmt(U.usedToday)}</span>
          <div class="meter" role="meter" aria-valuemin="0" aria-valuemax="${U.budgetDaily}" aria-valuenow="${U.usedToday}" aria-label="Daily token budget"><span style="width:${pct}%"></span></div>
          <span class="delta">${pct}% of your ${C.fmt(U.budgetDaily)} daily budget. The agent pauses at 100%.</span></section>
        <section class="card span-4 kpi"><span class="label">Estimated cost</span><span class="value">₹${Number(U.costTodayInr).toFixed(2)}</span><span class="delta">today, ₹${Number(U.costMonthInr).toFixed(2)} this month. Set your model's price in Settings.</span></section>
        <section class="card span-4 kpi"><span class="label">Saved by Python and the cache</span><span class="value">${U.savedPct}%</span><span class="delta">of postings never reached the AI: filtered out or scored before</span></section>
        <section class="card span-8"><div class="card-head"><h2>Tokens per day</h2><p>Dashed line is your daily budget</p></div><div class="chart" id="perDay"></div></section>
        <section class="card span-4"><div class="card-head"><h2>Who does what</h2></div>
          <table class="split">${U.split.map((s) => `<tr><td>${s.task}</td><td><span class="chip ${s.by.startsWith("AI") ? "warn" : "good"}">${s.by}</span></td></tr>`).join("")}</table></section>
        <section class="card span-12"><div class="card-head"><h2>Tokens by feature, last 30 days</h2><p>${C.fmt(total)} tokens in total</p></div><div id="byFeature"></div></section>
      </div>`;
    C.line($("#perDay"), { labels: D.days, series: [{ name: "Tokens", values: U.perDay, color: css("--s1") }], area: true, budget: U.budgetDaily, height: 300, yFormat: (x) => (x >= 1000 ? Math.round(x / 1000) + "k" : x), aria: "Tokens used per day" });
    if (U.byFeature.length) C.bars($("#byFeature"), { items: U.byFeature.map((f) => ({ label: f.name, value: f.tokens, tip: `${esc(f.name)}: ${C.fmt(f.tokens)} tokens (${Math.round((f.tokens / total) * 100)}%)` })), color: css("--s1"), format: (x) => (x >= 1000 ? Math.round(x / 1000) + "k" : x) });
    else $("#byFeature").innerHTML = `<p class="hint">No AI calls yet.</p>`;
  }


  // ---------- tag input with suggestions (roles, cities) ----------
  const ROLE_SUGGESTIONS = [
    "QA Engineer", "Test Engineer", "Software Test Engineer", "Test Automation Engineer", "SDET", "Manual Tester", "QA Analyst",
    "Performance Test Engineer", "API Test Engineer", "Mobile Test Engineer", "Test Lead", "QA Lead", "Test Manager",
    "HIL Test Engineer", "SIL Test Engineer", "Validation Engineer", "Verification Engineer", "Automotive Test Engineer",
    "Embedded Test Engineer", "ECU Test Engineer", "System Test Engineer", "Integration Engineer", "CI/CD Engineer", "Release Engineer",
    "Software Engineer", "Python Developer", "Java Developer", "Full Stack Developer", "Frontend Developer", "Backend Developer",
    "Embedded Software Engineer", "AUTOSAR Developer", "Android Developer", "iOS Developer", "DevOps Engineer", "Site Reliability Engineer",
    "Cloud Engineer", "Data Analyst", "Data Engineer", "Data Scientist", "Machine Learning Engineer", "AI Engineer", "GenAI Engineer",
    "Business Analyst", "Product Manager", "Systems Engineer", "Support Engineer", "Cybersecurity Analyst", "UI/UX Designer",
  ];
  const CITY_SUGGESTIONS = [
    "Remote", "Bengaluru", "Chennai", "Hyderabad", "Pune", "Mumbai", "Delhi NCR", "Gurugram", "Noida", "Kolkata", "Ahmedabad",
    "Kochi", "Coimbatore", "Mysuru", "Thiruvananthapuram", "Jaipur", "Chandigarh", "Indore", "Madurai", "Trichy",
    "Munich", "Berlin", "Stuttgart", "Frankfurt", "Hamburg", "Cologne", "Düsseldorf", "Nuremberg", "Würzburg",
  ];
  // same names as backend/seekwise/sources/sites.py; Settings replaces this with the list from the server
  let SITE_SUGGESTIONS = ["Company career pages", "LinkedIn", "Indeed", "Glassdoor", "Naukri", "foundit (Monster India)", "Instahyre", "Shine",
    "Hirist", "Cutshort", "Internshala", "Wellfound (AngelList)", "StepStone", "XING", "Arbeitsagentur Jobbörse", "Monster", "Totaljobs"];
  const SITE_HINT = `<span class="hint">Pick from the list or type any site (e.g. a website address) and press Enter. Company career pages are opened and checked; job boards are only searched, and you open their postings yourself.</span>`;
  const tagState = {};
  const MCP_ASK = "Use Seekwise and run my daily job search.";
  const isMcp = () => (D.today && D.today.aiMode) === "mcp";
  const mcpHowTo = `<div class="promise"><b>How the AI-app version works</b><ul>
      <li>Run <code>setup-mcp.bat</code> in the Seekwise folder once, and paste the block it shows into your AI app (README: "Connect the MCP version").</li>
      <li>Then ask your AI app: <b>"${MCP_ASK}"</b> It searches with your own plan; Seekwise checks and saves everything here.</li>
      <li>No API key is needed in Seekwise.</li></ul></div>`;
  const mcpSchedule = `<div class="promise"><b>Running it every day</b><ul>
      <li>Seekwise can't start your AI app, so the daily run is started from the AI app, not from here.</li>
      <li>If your AI app has scheduled tasks (Claude Desktop does), schedule this prompt there: <b>"${MCP_ASK}"</b></li>
      <li>Otherwise, just ask it when you sit down. Everything it finds shows up on this dashboard.</li></ul></div>`;
  function siteRules(chosen) {
    if (!chosen.length) return "";
    return `<ul class="site-rules">${chosen.map((c) => `<li><b>${esc(c.name)}</b><span class="chip ${c.rule === "open" ? "good" : ""}">${c.rule === "open" ? "Opened and checked" : "Link only, you open it"}</span></li>`).join("")}</ul>`;
  }
  function tagField(id, label, values, kind, placeholder, hint = "", extra = []) {
    tagState[id] = { values: [...(values || [])], list: [...new Set([...extra, ...(kind === "city" ? CITY_SUGGESTIONS : kind === "site" ? SITE_SUGGESTIONS : ROLE_SUGGESTIONS)])] };
    return `<div class="field"><label for="${id}">${label}</label>
      <div class="tags" data-tag="${id}">
        <span class="tag-list"></span>
        <input id="${id}" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="${id}-list" autocomplete="off" placeholder="${esc(placeholder)}">
        <ul class="sugg" id="${id}-list" role="listbox" hidden></ul>
      </div>${hint}</div>`;
  }
  function getTags(id) {
    const st = tagState[id];
    if (!st) return [];
    const typed = $(`#${id}`)?.value.trim();
    return typed && !st.values.some((v) => v.toLowerCase() === typed.toLowerCase()) ? [...st.values, typed] : st.values;
  }
  function mountTags(root) {
    $$(".tags", root).forEach((box) => {
      const id = box.dataset.tag, st = tagState[id], input = $("input", box), listEl = $(".sugg", box), chips = $(".tag-list", box);
      let active = -1, shown = [];
      const drawChips = () => {
        chips.innerHTML = st.values.map((v, i) => `<span class="tag">${esc(v)}<button type="button" data-rm="${i}" aria-label="Remove ${esc(v)}">×</button></span>`).join("");
        $$("[data-rm]", chips).forEach((b) => b.addEventListener("click", () => { st.values.splice(+b.dataset.rm, 1); drawChips(); input.focus(); }));
        input.placeholder = st.values.length ? "Add another..." : input.getAttribute("data-ph") || input.placeholder;
      };
      input.setAttribute("data-ph", input.placeholder);
      const add = (v) => {
        v = v.trim().replace(/,$/, "").trim();
        if (v && !st.values.some((x) => x.toLowerCase() === v.toLowerCase())) st.values.push(v);
        input.value = ""; close(); drawChips();
      };
      const close = () => { listEl.hidden = true; input.setAttribute("aria-expanded", "false"); active = -1; };
      const open = () => {
        const q = input.value.trim().toLowerCase();
        const chosen = new Set(st.values.map((v) => v.toLowerCase()));
        const pool = st.list.filter((x) => !chosen.has(x.toLowerCase()));
        shown = q ? [...pool.filter((x) => x.toLowerCase().startsWith(q)), ...pool.filter((x) => !x.toLowerCase().startsWith(q) && x.toLowerCase().includes(q))].slice(0, 8) : pool.slice(0, 8);
        const exact = shown.some((x) => x.toLowerCase() === q);
        const items = shown.map((x, i) => `<li role="option" id="${id}-o${i}" data-v="${esc(x)}">${esc(x)}</li>`);
        if (q && !exact && !chosen.has(q)) { shown.push(input.value.trim()); items.push(`<li role="option" id="${id}-o${shown.length - 1}" data-v="${esc(input.value.trim())}" class="add">Add “${esc(input.value.trim())}”</li>`); }
        listEl.innerHTML = items.join("");
        listEl.hidden = !items.length;
        input.setAttribute("aria-expanded", String(!!items.length));
        active = q && items.length ? 0 : -1; // typing highlights the best match, so Enter picks it
        mark();
        $$("li", listEl).forEach((li) => li.addEventListener("mousedown", (e) => { e.preventDefault(); add(li.dataset.v); input.focus(); }));
      };
      const mark = () => {
        $$("li", listEl).forEach((li, i) => li.classList.toggle("on", i === active));
        input.setAttribute("aria-activedescendant", active >= 0 ? `${id}-o${active}` : "");
        $$("li", listEl)[active]?.scrollIntoView({ block: "nearest" });
      };
      input.addEventListener("input", () => {
        if (input.value.endsWith(",")) { input.value = input.value.slice(0, -1); open(); add(active >= 0 ? shown[active] : input.value); }
        else open();
      });
      input.addEventListener("focus", open);
      input.addEventListener("blur", () => setTimeout(close, 120));
      input.addEventListener("keydown", (e) => {
        const n = $$("li", listEl).length;
        if (e.key === "ArrowDown" && n) { e.preventDefault(); if (listEl.hidden) open(); active = (active + 1) % n; mark(); }
        else if (e.key === "ArrowUp" && n) { e.preventDefault(); active = (active - 1 + n) % n; mark(); }
        else if (e.key === "Enter") { e.preventDefault(); if (active >= 0) add(shown[active]); else if (input.value.trim()) add(input.value); }
        else if (e.key === "Escape") close();
        else if (e.key === "Backspace" && !input.value && st.values.length) { st.values.pop(); drawChips(); }
      });
      box.addEventListener("click", (e) => { if (e.target === box || e.target === chips) input.focus(); });
      drawChips();
    });
  }


  // ---------- schedule (shared by setup and Settings) ----------
  const DAY_KEYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  function scheduleBlock(P_) {
    const on = !!P_.schedule_enabled, days = P_.run_days || ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
    return `<div class="sched">
      <div class="field"><span class="lbl">When should I look for jobs?</span>
        <div class="seg2" role="radiogroup" aria-label="When to run">
          <label><input type="radio" name="schedMode" value="manual" ${on ? "" : "checked"}> Only when I press Run the agent now</label>
          <label><input type="radio" name="schedMode" value="auto" ${on ? "checked" : ""}> Automatically on a schedule</label>
        </div></div>
      <div class="sched-auto" ${on ? "" : "hidden"}>
        <div class="field"><span class="lbl">On these days</span><div class="days" role="group" aria-label="Days">${DAY_KEYS.map((d) => `<button type="button" class="day" data-day="${d}" aria-pressed="${days.includes(d)}">${d}</button>`).join("")}</div></div>
        <div class="field" style="max-width:200px"><label for="schedTime">At</label><input id="schedTime" type="time" value="${esc(P_.run_time || "07:30")}"></div>
        <p class="hint" style="margin-top:-6px">Runs only while the Seekwise window is open. If your laptop is off at that time, it runs as soon as you open Seekwise that day.</p>
      </div>
      <label class="check"><input type="checkbox" id="notifyOn" ${P_.notify ? "checked" : ""}> Show a desktop notification when a run finishes with new strong matches (while the dashboard is open in your browser)</label>
    </div>`;
  }
  function bindSchedule(root) {
    $$('input[name="schedMode"]', root).forEach((r) => r.addEventListener("change", () => { $(".sched-auto", root).hidden = !$('input[name="schedMode"][value="auto"]', root).checked; }));
    $$(".day", root).forEach((b) => b.addEventListener("click", () => b.setAttribute("aria-pressed", b.getAttribute("aria-pressed") !== "true")));
  }
  function readSchedule(root) {
    const auto = $('input[name="schedMode"][value="auto"]', root).checked;
    const days = $$(".day", root).filter((b) => b.getAttribute("aria-pressed") === "true").map((b) => b.dataset.day);
    return { schedule_enabled: auto && days.length > 0, run_days: days, run_time: $("#schedTime", root).value || "07:30", notify: $("#notifyOn", root).checked };
  }
  async function askNotify(wanted) {
    if (!wanted || !("Notification" in window) || Notification.permission === "granted") return;
    try { await Notification.requestPermission(); } catch { }
  }


  // ---------- simple email connection (email address + app password) ----------
  const MAIL = {
    "gmail.com": ["Gmail", "imap.gmail.com"], "googlemail.com": ["Gmail", "imap.gmail.com"],
    "outlook.com": ["Outlook", "outlook.office365.com"], "hotmail.com": ["Outlook", "outlook.office365.com"], "live.com": ["Outlook", "outlook.office365.com"],
    "yahoo.com": ["Yahoo Mail", "imap.mail.yahoo.com"], "yahoo.co.in": ["Yahoo Mail", "imap.mail.yahoo.com"],
    "icloud.com": ["iCloud Mail", "imap.mail.me.com"], "zoho.com": ["Zoho Mail", "imap.zoho.com"], "rediffmail.com": ["Rediffmail", "imap.rediffmail.com"],
  };
  const mailOf = (addr) => { const d = (addr.split("@")[1] || "").toLowerCase().trim(); return MAIL[d] || (d ? ["your provider", `imap.${d}`] : null); };
  function emailFields(user = "") {
    return `<div class="mailbox">
      <div class="field"><label for="eu">Your email address</label><input id="eu" type="email" autocomplete="email" value="${esc(user)}" placeholder="you@gmail.com"><span class="hint" id="mailWho"></span></div>
      <div class="gsteps" id="gsteps">
        <p><b>Get a code from Google</b> (one time, about a minute):</p>
        <ol><li>Press the button below. Google's app password page opens.</li><li>Type <b>Seekwise</b> as the name and press <b>Create</b>.</li><li>Copy the 16-letter code and paste it below.</li></ol>
        <a class="btn btn-marigold" href="https://myaccount.google.com/apppasswords" target="_blank" rel="noopener">Get my code from Google</a>
        <p class="hint" style="margin-top:8px">Page says this setting isn't available? Google needs <a href="https://myaccount.google.com/signinoptions/two-step-verification" target="_blank" rel="noopener">2-Step Verification</a> switched on first. Turn it on, then press the button again.</p>
      </div>
      <p class="hint" id="otherSteps" hidden>Open your email account's security settings, create an <b>app password</b> for Seekwise, and paste it below.</p>
      <div class="field"><label for="ep">Code (app password)</label><input id="ep" type="password" autocomplete="off" placeholder="abcd efgh ijkl mnop"><span class="hint">This is not your email password. It only lets Seekwise read your job emails, and you can cancel it in your account any time.</span></div>
      <details id="advMail"><summary class="hint" style="cursor:pointer">Other provider or company email</summary>
        <div class="field" style="margin-top:8px"><label for="eh">Mail server (IMAP)</label><input id="eh" placeholder="filled in from your address"></div></details>
    </div>`;
  }
  function bindEmail(root) {
    const eu = $("#eu", root);
    if (!eu) return;
    const upd = () => {
      const m = mailOf(eu.value);
      const gmail = m && m[0] === "Gmail";
      $("#gsteps", root).hidden = !!m && !gmail;
      $("#otherSteps", root).hidden = !m || gmail;
      $("#mailWho", root).textContent = m ? `${m[0]} detected.` : "";
      if (!$("#eh", root).dataset.touched) $("#eh", root).value = m ? m[1] : "";
    };
    eu.addEventListener("input", upd);
    $("#eh", root).addEventListener("input", (e) => { e.target.dataset.touched = "1"; });
    upd();
  }
  const readEmail = (root) => ({ user: $("#eu", root).value.trim(), password: $("#ep", root).value, host: $("#eh", root).value.trim() });

  // ---------- settings ----------
  const providers = [
    { id: "demo", name: "Demo mode", note: "No AI, rule-based, free" },
    { id: "openai", name: "OpenAI", note: "ChatGPT models, API key" },
    { id: "gemini", name: "Google Gemini", note: "API key" },
    { id: "claude", name: "Anthropic Claude", note: "API key" },
    { id: "ollama", name: "Ollama", note: "Local, free, private" },
    { id: "lmstudio", name: "LM Studio", note: "Local, free, private" },
  ];
  const isLocal = (p) => p === "ollama" || p === "lmstudio" || p === "custom";
  function providerFields(p, cfg = {}) {
    const d = (cfg.defaults && cfg.defaults[p]) || {};
    if (p === "demo") return `<p class="hint" style="margin-bottom:12px">Scoring, tailoring and messages use simple rules. Good for trying Seekwise out; connect an AI for real quality.</p>`;
    const same = cfg.provider === p;
    return `
      ${isLocal(p) ? `<div class="field"><label for="url">Local address</label><input id="url" value="${esc((same && cfg.base_url) || d.base_url || "")}"><span class="hint">Nothing leaves your computer with a local model.</span></div>`
        : `<div class="field"><label for="key">API key</label><input id="key" type="password" autocomplete="off" placeholder="${same && cfg.has_key ? "Saved. Paste a new key to replace it." : "Paste your key"}"><span class="hint">Stored in your system keychain, never in the browser or the database.</span></div>`}
      <p class="hint models-note">${same && cfg.model_fast && (cfg.has_key || isLocal(p))
        ? `Seekwise picks the models for you. Now using <b>${esc(cfg.model_fast)}</b> for scoring jobs and <b>${esc(cfg.model_write)}</b> for writing.`
        : "No model to choose: when you save, Seekwise picks a fast one for scoring jobs and a stronger one for writing, from what your account offers."}</p>`;
  }

  async function settings(v) {
    if (!LIVE) return settingsDemo(v);
    v.innerHTML = `<p class="hint">Loading...</p>`;
    const my = routeSeq;
    let A, Pr, S;
    try { [A, Pr, S] = await Promise.all([api("GET", "/api/settings/ai"), api("GET", "/api/preferences"), api("GET", "/api/settings/sources")]); }
    catch (e) { if (my === routeSeq) v.innerHTML = empty("Couldn't load settings", esc(e.message)); return; }
    if (my !== routeSeq) return;
    if (S?.job_sites?.catalog?.length) SITE_SUGGESTIONS = S.job_sites.catalog;
    let prov = A.provider;
    const list = (x) => (x || []).join(", ");
    v.innerHTML = `
      <div class="grid g-12">
        <section class="card span-7">
          <h2>Your AI</h2>
          <div class="field" style="margin:8px 0 12px"><label for="aimode">How you use AI</label>
            <select id="aimode"><option value="api" ${Pr.ai_mode !== "mcp" ? "selected" : ""}>Seekwise calls the AI (API key or local model)</option><option value="mcp" ${Pr.ai_mode === "mcp" ? "selected" : ""}>Through my AI app (MCP: Claude Desktop, VS Code, Gemini CLI)</option></select></div>
          ${Pr.ai_mode === "mcp" ? mcpHowTo + `<p class="hint" style="margin:10px 0">The provider below is only used if you switch back.</p>` : `<p class="hint" style="margin:4px 0 12px">Pick any provider. You can change it at any time.</p>`}
          <div class="providers" role="group" aria-label="AI provider">${providers.map((p) => `<button class="provider" aria-pressed="${prov === p.id}" data-p="${p.id}"><b>${p.name}</b><span>${p.note}</span></button>`).join("")}</div>
          <div id="pf">${providerFields(prov, A)}</div>
          <details style="margin-bottom:12px"><summary class="hint" style="cursor:pointer">Cost estimate (optional)</summary>
          <div class="row2" style="margin-top:8px">
            <div class="field"><label for="pin">Price per million input tokens (USD)</label><input id="pin" type="number" step="0.01" min="0" value="${A.price_in_per_mtok_usd}"></div>
            <div class="field"><label for="pout">Price per million output tokens (USD)</label><input id="pout" type="number" step="0.01" min="0" value="${A.price_out_per_mtok_usd}"></div>
          </div>
          <p class="hint" style="margin:-6px 0 4px">Only used to show the cost in rupees on the AI usage page. Leave 0 for free tiers and local models.</p></details>
          <div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn btn-primary" id="saveAi">Save</button><button class="btn" id="test">Test the connection</button></div>
          <p id="aiStatus" class="status-line ${ui.aiMsg ? (ui.aiMsg[0] ? "ok" : "bad") : ""}" role="status" aria-live="polite">${ui.aiMsg ? esc(ui.aiMsg[1]) : ""}</p>
        </section>

        <section class="card span-5">
          <h2>Daily goal, schedule and budget</h2>
          <div class="field" style="margin-top:12px"><label for="mode">Each day, I want to</label>
            <select id="mode"><option value="pick">review a set number of picks</option><option value="apply">apply to a set number of jobs</option><option value="exceptional">only hear about exceptional matches (85+)</option></select></div>
          <div class="row2">
            <div class="field"><label for="n">How many</label><input id="n" type="number" min="1" max="50" value="${Pr.goal_target}"></div>
            <div class="field"><label for="b">Daily token budget</label><input id="b" type="number" step="5000" min="0" value="${A.daily_token_budget}"></div>
            <div class="field"><label for="ms">Strong match from score</label><input id="ms" type="number" min="40" max="95" value="${Pr.min_score}"></div>
          </div>
          ${Pr.ai_mode === "mcp" ? mcpSchedule : `<div id="schedSettings">${scheduleBlock(Pr)}</div>`}
          <button class="btn btn-primary" id="saveGoal">Save</button>
        </section>

        <section class="card span-7">
          <h2>What you're looking for</h2>
          <div style="margin-top:12px">${tagField("roles", "Roles", Pr.roles, "role", "Start typing, e.g. test", `<span class="hint">Pick from the list or type your own and press Enter. I suggest changes when your applications drift, and never change this without asking.</span>`)}</div>
          <div class="row2">
            ${tagField("cities", "Cities", Pr.cities, "city", "Start typing, e.g. Ben")}
            <div class="field"><label for="ctc">Expected CTC (LPA)</label><input id="ctc" type="number" step="0.5" value="${Pr.expected_ctc_lpa ?? ""}"></div>
            <div class="field"><label for="np">Notice period (days)</label><input id="np" type="number" value="${Pr.notice_days ?? ""}"></div>
            <div class="field"><label for="yrs">Years of experience</label><input id="yrs" type="number" step="0.5" value="${Pr.experience_years ?? ""}"></div>
            <div class="field"><label for="bl">Never show me</label><input id="bl" value="${esc(list(Pr.blacklist))}" placeholder="Company names, comma separated"></div>
            <div class="field"><label for="cty">Job market</label><select id="cty"><option value="in">India</option><option value="de">Germany</option><option value="gb">United Kingdom</option><option value="us">United States</option></select></div>
          </div>
          <button class="btn btn-primary" id="savePrefs">Save</button>
        </section>

        <section class="card span-5">
          <h2>Where to look</h2>
          <p style="margin:8px 0 4px">${S.web_search.available
            ? `I search the web for your roles and cities through <b>${esc(providerName(S.web_search.provider))}</b>, prefer the company's own careers page, and open each posting to check it's real.`
            : `Web search needs Gemini, OpenAI or Claude. <a href="#/settings" id="toAi">Connect one under Your AI</a>; until then you can paste job links in the job feed.`}</p>
          <div style="margin-top:12px">${tagField("sites", "Job sites to search", Pr.job_sites, "site", "Start typing, e.g. Step", SITE_HINT)}</div>
          ${siteRules(S.job_sites?.chosen || [])}
          <div class="field" style="margin-top:12px"><label for="pw">Show jobs posted in the last</label>
            <select id="pw"><option value="1">24 hours</option><option value="7">7 days</option><option value="30">30 days</option></select></div>
          <button class="btn btn-primary" id="saveSrc">Save</button>
          <div class="switch" style="margin-top:10px"><div><b>Job boards (LinkedIn, Naukri, StepStone ...)</b><p>Searched, but never opened or logged into, because their terms ban bots. You see the posting's summary and link, and open it yourself.</p></div><span class="chip off-chip">${icon("lock", 13)}Link only</span></div>
        </section>

        <section class="card span-7" id="emailCard">
          <h2>Job emails (optional, read-only)</h2>
          ${S.email.connected ? `<p style="margin:8px 0">Connected: <b>${esc(S.email.user)}</b>. Read-only, job-related emails only.</p>
            <div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn" id="scan">Check now</button><button class="btn" id="disc" style="color:var(--critical)">Disconnect and delete access</button></div>`
          : `<p class="hint" style="margin:4px 0 10px">Lets the board update itself when a company confirms your application or invites you to an interview. Read-only: I can't send, delete or change any email.</p>
            <div id="mailSettings">${emailFields(S.email.user || "")}</div>
            <button class="btn btn-primary" id="conn">Connect, read-only</button>`}
        </section>

        <section class="card span-5">
          <h2>What Seekwise never does</h2>
          <ul class="never" style="margin-top:10px">
            <li>Ask for or store your passwords for job sites, or keep login sessions for them.</li>
            <li>Run bots on sites that forbid them.</li>
            <li>Press Submit on an application. You always do.</li>
            <li>Add a skill or experience you haven't confirmed.</li>
            <li>Send your data anywhere except the AI provider you picked.</li>
          </ul>
          <div style="display:flex;gap:8px;margin-top:14px;flex-wrap:wrap;align-items:center"><a class="btn" href="/api/export">Export my data</a>
            <input id="delc" placeholder="Type DELETE" aria-label="Type DELETE to confirm" style="width:120px;border:1px solid var(--line);border-radius:10px;padding:7px 10px"><button class="btn" id="del" style="color:var(--critical)">Delete everything</button></div>
        </section>
      </div>`;

    ui.aiMsg = null;
    $("#mode").value = Pr.goal_mode; $("#cty").value = Pr.country || "in";
    mountTags(v);
    bindSchedule($("#schedSettings"));
    if ($("#mailSettings")) bindEmail($("#mailSettings"));
    $$("[data-p]", v).forEach((b) => b.addEventListener("click", () => { prov = b.dataset.p; $$("[data-p]", v).forEach((x) => x.setAttribute("aria-pressed", x === b)); $("#pf").innerHTML = providerFields(prov, A); }));
    $("#aimode").addEventListener("change", async (e) => {
      const r = await act(() => api("POST", "/api/preferences", { ai_mode: e.target.value }),
        e.target.value === "mcp" ? "Switched to your AI app. Seekwise's own schedule is paused." : "Switched to Seekwise calling the AI.");
      if (r) { await refresh(); route(); }
    });
    $("#saveAi").addEventListener("click", async () => {
      const body = { provider: prov, price_in_per_mtok_usd: +$("#pin").value || 0, price_out_per_mtok_usd: +$("#pout").value || 0 };
      if ($("#m1")) { body.model_fast = $("#m1").value.trim(); body.model_write = $("#m2").value.trim(); }
      if ($("#url")) body.base_url = $("#url").value.trim();
      if ($("#key") && $("#key").value.trim()) body.api_key = $("#key").value.trim();
      const btn = $("#saveAi"); btn.disabled = true; btn.textContent = "Saving and checking models...";
      try { const r = await api("POST", "/api/settings/ai", body); ui.aiMsg = [true, `✓ ${r.message || "Saved."}`]; }
      catch (err) { ui.aiMsg = [false, `✗ ${err.message}`]; }
      await refresh();
    });
    const aiStatus = (ok, text) => { const el = $("#aiStatus"); if (!el) return; el.className = `status-line ${ok ? "ok" : "bad"}`; el.textContent = text; };
    $("#test").addEventListener("click", async (e) => {
      e.target.disabled = true; e.target.textContent = "Testing...";
      aiStatus(true, "Asking the AI a test question...");
      try { const r = await api("POST", "/api/settings/ai/test"); aiStatus(true, `✓ ${r.message}`); }
      catch (err) { aiStatus(false, `✗ ${err.message}`); }
      e.target.disabled = false; e.target.textContent = "Test the connection";
    });
    $("#saveGoal").addEventListener("click", async () => {
      await act(() => api("POST", "/api/settings/ai", { daily_token_budget: +$("#b").value || 0 }));
      const sc = readSchedule($("#schedSettings"));
      if ($('#schedSettings input[name="schedMode"][value="auto"]').checked && !sc.run_days.length) { toast("Pick at least one day"); return; }
      await askNotify(sc.notify);
      const r = await act(() => api("POST", "/api/preferences", { goal_mode: $("#mode").value, goal_target: $("#n").value, min_score: $("#ms").value, ...sc }),
        sc.schedule_enabled ? `Saved. I'll run on ${sc.run_days.join(", ")} at ${sc.run_time}.` : "Saved. I'll run only when you press Run the agent now.");
      if (r) refresh();
    });
    $("#savePrefs").addEventListener("click", async () => {
      const r = await act(() => api("POST", "/api/preferences", { roles: getTags("roles"), cities: getTags("cities"), expected_ctc_lpa: $("#ctc").value, notice_days: $("#np").value, experience_years: $("#yrs").value, blacklist: $("#bl").value, country: $("#cty").value }), "Saved. The next run uses these.");
      if (r) refresh();
    });
    $("#pw").value = String(Pr.posted_within_days || 30);
    $("#saveSrc").addEventListener("click", async () => {
      const d = $("#pw").value;
      const r = await act(() => api("POST", "/api/preferences", { posted_within_days: d, job_sites: getTags("sites") }), `Saved. I'll look at jobs from the last ${d === "1" ? "24 hours" : d + " days"}.`);
      if (r) refresh();
    });
    $("#conn")?.addEventListener("click", async (e) => {
      e.target.disabled = true; e.target.textContent = "Connecting...";
      const r = await act(() => api("POST", "/api/email/connect", readEmail($("#mailSettings"))));
      if (r) refresh(); else { e.target.disabled = false; e.target.textContent = "Connect, read-only"; }
    });
    $("#scan")?.addEventListener("click", async (e) => {
      e.target.disabled = true;
      const r = await act(() => api("POST", "/api/email/scan"));
      if (r) toast(`Checked: ${r.received} confirmations, ${r.interview} interviews, ${r.moved} applications moved`);
      e.target.disabled = false; refresh();
    });
    $("#disc")?.addEventListener("click", async () => { const r = await act(() => api("POST", "/api/email/disconnect")); if (r) refresh(); });
    $("#del").addEventListener("click", async () => {
      const r = await act(() => api("POST", "/api/reset", { confirm: $("#delc").value.trim() }));
      if (r) { location.hash = "#/setup"; refresh(); }
    });
  }
  function settingsDemo(v) {
    v.innerHTML = `
      ${note("This is the demo", "Settings are saved when Seekwise runs on your computer: run <b>python run.py</b> in the project folder and the dashboard opens with your own data.")}
      <div class="grid g-12" style="margin-top:16px">
        <section class="card span-7"><h2>Your AI</h2><p class="hint" style="margin:4px 0 12px">Pick any provider. You can change it at any time.</p>
          <div class="providers" role="group" aria-label="AI provider">${providers.map((p) => `<button class="provider" aria-pressed="${ui.provider === p.id}" data-p="${p.id}"><b>${p.name}</b><span>${p.note}</span></button>`).join("")}</div>
          <div id="pf">${providerFields(ui.provider)}</div></section>
        <section class="card span-5"><h2>Where to look</h2>
          ${["Web search|Finds current postings for your roles and cities through your AI, preferring company career pages.|1", "Job emails|Optional, read-only, job emails only.|0"].map((s) => { const [t, d, on] = s.split("|"); return `<div class="switch"><div><b>${t}</b><p>${d}</p></div><input type="checkbox" class="toggle" aria-label="${t}" ${on === "1" ? "checked" : ""}></div>`; }).join("")}
          <div class="switch"><div><b>Job boards (LinkedIn, Naukri, StepStone ...)</b><p>Searched, but never opened or logged into: their terms ban bots. You see the summary and link, and open it yourself.</p></div><span class="chip off-chip">${icon("lock", 13)}Link only</span></div></section>
        <section class="card span-12"><h2>What Seekwise never does</h2><ul class="never" style="margin-top:10px">
          <li>Ask for or store your passwords for job sites, or keep login sessions for them.</li><li>Run bots on sites that forbid them.</li>
          <li>Press Submit on an application. You always do.</li><li>Add a skill or experience you haven't confirmed.</li>
          <li>Send your data anywhere except the AI provider you picked.</li></ul></section>
      </div>`;
    $$("[data-p]", v).forEach((b) => b.addEventListener("click", () => { ui.provider = b.dataset.p; $$("[data-p]", v).forEach((x) => x.setAttribute("aria-pressed", x === b)); $("#pf").innerHTML = providerFields(ui.provider); }));
  }

  // ---------- first-time setup ----------
  const steps = ["About you", "What you want", "Your AI", "Email (optional)", "Daily plan"];
  const setupState = { profile: null, prefs: null, ai: null, goal: "pick", mode: null };
  async function setup(v) {
    const s = ui.setupStep;
    const my = routeSeq;
    if (LIVE && (s === 1 || s === 4) && !setupState.prefs) { try { setupState.prefs = await api("GET", "/api/preferences"); } catch { setupState.prefs = {}; } }
    if (setupState.mode === null) setupState.mode = (D.today && D.today.aiMode) || "api";
    if (LIVE && s === 2 && !setupState.ai) { try { setupState.ai = await api("GET", "/api/settings/ai"); ui.provider = setupState.ai.provider === "demo" ? "openai" : setupState.ai.provider; } catch { setupState.ai = {}; } }
    if (my !== routeSeq) return;
    const P_ = setupState.prefs || {};
    const roleHint = setupState.profile?.meta?.roles_guess?.join(", ");
    const body = [
      `<h2>Tell me about yourself, once</h2><p class="hint" style="margin:4px 0 14px">Upload your current resume, or just write about your experience. I'll pull out the facts and show them to you under My profile.</p>
       <label class="drop" id="drop">${icon("resume", 28)}<p style="margin-top:6px"><b>Drop your resume here</b> or <span style="color:var(--primary);text-decoration:underline;cursor:pointer">browse</span></p><p class="hint" id="fname">PDF, Word or text. It stays on this computer.</p><input type="file" id="file" accept=".pdf,.docx,.txt,.md" hidden></label>
       <p class="or">or</p>
       <div class="field"><label for="about">Write it in your own words</label><textarea id="about" placeholder="I'm a QA engineer with 4 years of experience in functional and API testing..."></textarea></div>
       ${setupState.profile ? `<p class="hint" style="color:var(--good-text)">Saved ${setupState.profile.facts} facts, including ${setupState.profile.skills.length} skills: ${esc(setupState.profile.skills.slice(0, 8).join(", "))}${setupState.profile.skills.length > 8 ? "..." : ""}</p>` : ""}`,
      `<h2>What are you looking for?</h2><p class="hint" style="margin:4px 0 14px">Rough answers are fine. I'll learn from what you actually apply to, and ask before changing anything.</p>
       ${tagField("r", "Roles", P_.roles, "role", "Start typing, e.g. test", roleHint ? `<span class="hint">From your resume I'd guess: ${esc(roleHint)}. They're at the top of the list.</span>` : `<span class="hint">Pick from the list or type your own and press Enter.</span>`, setupState.profile?.meta?.roles_guess || [])}
       ${tagField("s", "Job sites to search", P_.job_sites || ["Company career pages"], "site", "Start typing, e.g. Naukri", SITE_HINT)}
       <div class="row2">${tagField("c", "Cities", P_.cities, "city", "Start typing, e.g. Ben")}<div class="field"><label for="e">Expected CTC (LPA)</label><input id="e" type="number" step="0.5" value="${P_.expected_ctc_lpa ?? ""}" placeholder="e.g. 14"></div>
       <div class="field"><label for="np2">Notice period (days)</label><input id="np2" type="number" value="${P_.notice_days ?? ""}" placeholder="60"></div><div class="field"><label for="yr">Years of experience</label><input id="yr" type="number" step="0.5" value="${P_.experience_years ?? ""}"></div></div>`,
      `<h2>How will you use AI?</h2><p class="hint" style="margin:4px 0 14px">Pick one. You can switch later in Settings.</p>
       <div class="providers" role="group" aria-label="How you use AI">
         <button class="provider" aria-pressed="${setupState.mode === "mcp"}" data-mode="mcp"><b>Through my AI app</b><span>Claude Desktop, VS Code or Gemini CLI. No API key.</span></button>
         <button class="provider" aria-pressed="${setupState.mode !== "mcp"}" data-mode="api"><b>With an API key or local model</b><span>Seekwise calls the AI itself, and can run on a schedule.</span></button>
       </div>
       <div id="modeBody">${setupState.mode === "mcp" ? mcpHowTo : `<div class="providers" role="group" aria-label="AI provider">${providers.map((p) => `<button class="provider" aria-pressed="${ui.provider === p.id}" data-p="${p.id}"><b>${p.name}</b><span>${p.note}</span></button>`).join("")}</div><div id="pf">${providerFields(ui.provider, setupState.ai || {})}</div>`}</div>`,
      `<h2>Let me read your job emails? (optional)</h2><p class="hint" style="margin:4px 0 4px">You can skip this. Everything else works without it.</p>
       <div class="benefits">
         <div class="benefit"><b>Applications confirmed</b>When a company says "we received your application", the board updates itself.</div>
         <div class="benefit"><b>Interview invites</b>Moved to Interview automatically.</div>
         <div class="benefit"><b>Job alerts</b>I tell you when alerts arrive, so you can paste the good ones.</div>
       </div>
       <div class="promise"><b>What I promise</b><ul><li>Read-only. I can't send, delete or change any email.</li><li>Only job-related emails. Everything else is ignored and not stored.</li><li>Processed on this computer.</li><li>Disconnect any time in Settings. That deletes my access.</li></ul></div>
       <div id="emailForm" style="margin-top:14px" hidden>${emailFields()}</div>
       <div style="display:flex;gap:8px;margin-top:14px;flex-wrap:wrap"><button class="btn btn-primary" data-email="yes">Connect email, read-only</button><button class="btn" data-email="no">Skip for now</button></div>`,
      `<h2>Your daily plan</h2><p class="hint" style="margin:4px 0 14px">How much you want each day, and when I should look. You can change all of this in Settings.</p>
       <div class="providers" role="group" aria-label="Daily goal">
         <button class="provider" aria-pressed="${setupState.goal === "pick"}" data-g="pick"><b>Pick 5 for me</b><span>A short daily list to review</span></button>
         <button class="provider" aria-pressed="${setupState.goal === "apply"}" data-g="apply"><b>Help me apply to 10</b><span>Resumes ready to submit</span></button>
         <button class="provider" aria-pressed="${setupState.goal === "exceptional"}" data-g="exceptional"><b>Only the best</b><span>Matches of 85 and above</span></button>
       </div>
       ${setupState.mode === "mcp" ? `<div style="margin:6px 0 14px">${mcpSchedule}</div>` : `<div id="schedSetup" style="margin:6px 0 14px">${scheduleBlock(P_)}</div>`}
       <div class="promise" style="border-color:var(--marigold);background:var(--marigold-soft)"><b>Before you start</b><ul><li>I prepare applications; you press Submit.</li><li>I never search LinkedIn or Naukri myself, and never ask for job-site passwords.</li><li>Every AI call and its cost is shown in AI usage.</li><li>${setupState.mode === "mcp" ? "Your AI app searches the web; I check and save what it finds." : "I find jobs by searching the web through your AI (Gemini, OpenAI or Claude). In demo mode, paste job links instead."}</li></ul></div>`,
    ][s];
    v.innerHTML = `<div class="setup">
      ${!LIVE ? `<div style="margin-bottom:14px">${note("Demo walk-through", "Nothing is saved here. Run Seekwise on your computer to set it up for real.")}</div>` : ""}
      <ol class="steps">${steps.map((t, i) => `<li ${i === s ? 'aria-current="step"' : ""} class="${i < s ? "done" : ""}"><span>${i < s ? "✓" : i + 1}</span>${t}</li>`).join("")}</ol>
      <section class="card">${body}
        <div class="nav-steps"><button class="btn" id="back" ${s === 0 ? "disabled" : ""}>Back</button><button class="btn btn-primary" id="next" ${s === 3 ? "hidden" : ""}>${s === steps.length - 1 ? (setupState.mode === "mcp" ? "Finish setup" : "Start my search") : "Continue"}</button></div>
      </section></div>`;

    mountTags(v);
    if ($("#schedSetup")) bindSchedule($("#schedSetup"));
    const go = (n) => { ui.setupStep = n; setup(v); };
    $("#back").addEventListener("click", () => go(Math.max(0, s - 1)));
    const file = $("#file");
    if (file) {
      file.addEventListener("change", () => { $("#fname").textContent = file.files[0] ? `Selected: ${file.files[0].name}` : ""; });
      const drop = $("#drop");
      drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.style.borderColor = "var(--primary)"; });
      drop.addEventListener("dragleave", () => { drop.style.borderColor = ""; });
      drop.addEventListener("drop", (e) => { e.preventDefault(); drop.style.borderColor = ""; if (e.dataTransfer.files[0]) { file.files = e.dataTransfer.files; $("#fname").textContent = `Selected: ${file.files[0].name}`; } });
    }
    $$("[data-p]", v).forEach((b) => b.addEventListener("click", () => { ui.provider = b.dataset.p; $$("[data-p]", v).forEach((x) => x.setAttribute("aria-pressed", x === b)); $("#pf").innerHTML = providerFields(ui.provider, setupState.ai || {}); }));
    $$("[data-mode]", v).forEach((b) => b.addEventListener("click", () => { setupState.mode = b.dataset.mode; setup(v); }));
    $$("[data-g]", v).forEach((b) => b.addEventListener("click", () => { setupState.goal = b.dataset.g; $$("[data-g]", v).forEach((x) => x.setAttribute("aria-pressed", x === b)); }));
    $$("[data-email]", v).forEach((b) => b.addEventListener("click", async () => {
      if (b.dataset.email === "no") { toast("Skipped. You can connect it later in Settings."); go(4); return; }
      const form = $("#emailForm");
      if (form.hidden) { form.hidden = false; bindEmail(form); b.textContent = "Connect"; $("#eu").focus(); return; }
      if (!LIVE) { toast("Demo only: nothing connected"); go(4); return; }
      b.disabled = true; b.textContent = "Connecting...";
      const r = await act(() => api("POST", "/api/email/connect", readEmail(form)));
      b.disabled = false; b.textContent = "Connect";
      if (r) go(4);
    }));
    $("#next").addEventListener("click", async (e) => {
      const btn = e.target;
      if (!LIVE) {
        if (s === steps.length - 1) { ui.setupStep = 0; toast("Demo only. Run Seekwise on your computer to start for real."); location.hash = "#/overview"; return; }
        go(s + 1); return;
      }
      btn.disabled = true;
      let ok = true;
      if (s === 0) {
        const f = $("#file").files[0], text = $("#about").value.trim();
        if (f || text) {
          const fd = new FormData();
          if (f) fd.append("file", f); else fd.append("text", text);
          btn.textContent = "Reading your resume...";
          const r = await act(() => api("POST", "/api/profile/resume", fd, true), " ");
          if (r) { setupState.profile = r; toast(`Saved ${r.facts} facts from your resume`); } else ok = false;
        } else if (!setupState.profile && !D.setupDone) { toast("Upload your resume or write a few lines first"); ok = false; }
      } else if (s === 1) {
        const roles = getTags("r");
        if (!roles.length) { toast("Pick at least one role"); btn.disabled = false; return; }
        const r = await act(() => api("POST", "/api/preferences", { roles, cities: getTags("c"), job_sites: getTags("s"), expected_ctc_lpa: $("#e").value, notice_days: $("#np2").value, experience_years: $("#yr").value }), " ");
        ok = !!r; if (r) setupState.prefs = r.preferences;
      } else if (s === 2 && setupState.mode === "mcp") {
        const r = await act(() => api("POST", "/api/preferences", { ai_mode: "mcp" }), " ");
        ok = !!r;
      } else if (s === 2) {
        await api("POST", "/api/preferences", { ai_mode: "api" }).catch(() => null);
        const body = { provider: ui.provider };
        if ($("#m1")) { body.model_fast = $("#m1").value.trim(); body.model_write = $("#m2").value.trim(); }
        if ($("#url")) body.base_url = $("#url").value.trim();
        if ($("#key")?.value.trim()) body.api_key = $("#key").value.trim();
        const r = await act(() => api("POST", "/api/settings/ai", body), " ");
        ok = !!r;
        if (r && ui.provider !== "demo") { btn.textContent = "Testing..."; const t = await act(() => api("POST", "/api/settings/ai/test")); ok = !!t; }
      } else if (s === 4) {
        const target = setupState.goal === "apply" ? 10 : 5;
        const mcp = setupState.mode === "mcp";
        const sc = mcp ? { schedule_enabled: false } : readSchedule($("#schedSetup"));
        if (!mcp && $('#schedSetup input[name="schedMode"][value="auto"]').checked && !sc.run_days.length) { toast("Pick at least one day"); btn.disabled = false; return; }
        if (!mcp) await askNotify(sc.notify);
        const r = await act(() => api("POST", "/api/preferences", { goal_mode: setupState.goal, goal_target: target, ...sc }), " ");
        if (r) {
          ui.setupStep = 0;
          await refresh();
          if (mcp) toast(`All set. Now ask your AI app: "${MCP_ASK}"`); else await runAgent();
          location.hash = "#/overview";
          return;
        }
        ok = false;
      }
      btn.disabled = false;
      if (ok) go(s + 1); else btn.textContent = s === steps.length - 1 ? "Start my search" : "Continue";
    });
  }

  // ---------- run the agent ----------
  function updatePill() {
    const pill = $("#agentPill"), txt = $("#agentText");
    const a = D.agent || {};
    if (a.running) { pill.classList.add("running"); txt.textContent = `Agent running: ${a.phase || "working"}`; }
    else if (LIVE && !D.setupDone) { pill.classList.remove("running"); pill.classList.add("waiting"); txt.textContent = "Agent waiting: finish setup to start"; }
    else if (isMcp()) { pill.classList.remove("running", "waiting"); txt.textContent = "AI-app mode: runs when you ask your AI app"; }
    else if (!D.today.scheduled) { pill.classList.remove("running"); pill.classList.add("waiting"); txt.textContent = "Agent idle. Runs when you press Run the agent now"; }
    else { pill.classList.remove("running", "waiting"); txt.textContent = `Agent idle. Next run ${D.today.nextRun}, while Seekwise is open`; }
  }
  async function runAgent() {
    const pill = $("#agentPill"), txt = $("#agentText"), btn = $("#runNow");
    if (pill.classList.contains("running")) return;
    if (LIVE && isMcp()) { toast(`You're using your AI app. Ask it: "${MCP_ASK}"`); return; }
    if (!LIVE) {
      const phases = ["Searching the web", "Removing duplicates and filtering (no AI)", "Scoring 9 new postings with AI", "Done"];
      pill.classList.add("running"); btn.disabled = true;
      phases.forEach((p, i) => setTimeout(() => {
        txt.textContent = i < phases.length - 1 ? `Agent running: ${p}` : "Agent idle, next run tomorrow 07:30";
        if (i === phases.length - 1) {
          pill.classList.remove("running"); btn.disabled = false;
          D.log.unshift({ time: "Just now", kind: "score", text: "Manual run: 9 new postings, 7 filtered out without AI, 2 scored. 1 strong match.", tokens: 3120 });
          toast("Demo run finished: 1 new strong match");
          if (location.hash.includes("log")) route();
        }
      }, i * 1300));
      return;
    }
    const r = await act(() => api("POST", "/api/agent/run"), " ");
    if (!r) return;
    pill.classList.add("running"); btn.disabled = true; txt.textContent = "Agent running: starting";
    await new Promise((resolve) => {
      const poll = async () => {
        try {
          const st = await api("GET", "/api/status");
          if (st.agent.running) { txt.textContent = `Agent running: ${st.agent.phase || "working"}`; setTimeout(poll, 1200); return; }
        } catch { /* server restarting */ }
        resolve();
      };
      setTimeout(poll, 800);
    });
    btn.disabled = false;
    try { const last = await api("GET", "/api/agent/last"); if (last.message) toast(last.message); } catch { }
    await refresh();
  }

  // ---------- boot ----------
  async function boot() {
    if (location.protocol.startsWith("http")) {
      try {
        const r = await fetch("/api/dashboard", { headers: { Accept: "application/json" } });
        if (r.ok && (r.headers.get("content-type") || "").includes("json")) { D = await r.json(); LIVE = true; }
      } catch { /* no backend: demo */ }
    }
    document.body.classList.toggle("is-live", LIVE);
    if (LIVE && !D.setupDone && !location.hash.startsWith("#/setup")) location.hash = "#/setup";
    route();
    if (LIVE) setInterval(async () => {
      if ($("#agentPill").classList.contains("running")) return;
      try {
        const before = D.today.lastRunIso;
        D = await api("GET", "/api/dashboard");
        updatePill();
        if (D.today.lastRunIso && D.today.lastRunIso !== before) {
          if (D.today.notify && "Notification" in window && Notification.permission === "granted") new Notification("Seekwise", { body: D.today.lastResult || "Your daily run finished." });
          if (!document.hidden) route();
        }
      } catch { }
    }, 60000);
  }
  $("#runNow").addEventListener("click", runAgent);
  window.addEventListener("hashchange", route);
  let rt;
  window.addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(() => { if (currentRender === overview || currentRender === usage) currentRender($("#view")); }, 150); });
  boot();
})();
