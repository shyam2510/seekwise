// Tiny dependency-free chart helpers (SVG + HTML), so the dashboard works offline.
(function () {
  const NS = "http://www.w3.org/2000/svg";
  const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

  // ---------- shared tooltip ----------
  let tip;
  function tooltip() {
    if (!tip) {
      tip = document.createElement("div");
      tip.className = "chart-tip";
      tip.setAttribute("role", "status");
      document.body.appendChild(tip);
    }
    return tip;
  }
  function showTip(html, x, y) {
    const t = tooltip();
    t.innerHTML = html;
    t.style.display = "block";
    const w = t.offsetWidth, h = t.offsetHeight;
    let left = x + 14, top = y - h - 10;
    if (left + w > window.innerWidth - 8) left = x - w - 14;
    if (top < 8) top = y + 16;
    t.style.left = left + "px";
    t.style.top = top + "px";
  }
  function hideTip() { if (tip) tip.style.display = "none"; }

  function el(tag, attrs = {}, parent) {
    const n = document.createElementNS(NS, tag);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  }
  const fmt = (n) => n.toLocaleString("en-IN");
  function niceMax(v) {
    if (v <= 0) return 1;
    const p = Math.pow(10, Math.floor(Math.log10(v)));
    const m = v / p;
    const step = m <= 1 ? 1 : m <= 2 ? 2 : m <= 5 ? 5 : 10;
    return step * p;
  }

  // ---------- line chart with crosshair ----------
  function line(container, opts) {
    container.innerHTML = "";
    const W = Math.max(container.clientWidth, 260);
    const H = opts.height || 220;
    const m = { t: 12, r: opts.directLabels ? 84 : 16, b: 28, l: 40 };
    const iw = W - m.l - m.r, ih = H - m.t - m.b;
    const n = opts.labels.length;
    const maxV = niceMax(Math.max(...opts.series.flatMap((s) => s.values)) * 1.1);
    const x = (i) => m.l + (n === 1 ? iw / 2 : (i / (n - 1)) * iw);
    const y = (v) => m.t + ih - (v / maxV) * ih;

    const svg = el("svg", { width: W, height: H, role: "img", "aria-label": opts.aria || "Line chart" }, container);
    const ticks = maxV <= 4 ? Math.max(1, maxV) : [5, 4, 3].find((k) => Number.isInteger(maxV / k) || Number.isInteger((maxV / k) / 1000)) || 4;
    for (let i = 0; i <= ticks; i++) {
      const v = (maxV / ticks) * i;
      el("line", { x1: m.l, x2: m.l + iw, y1: y(v), y2: y(v), class: i === 0 ? "axis" : "grid" }, svg);
      const t = el("text", { x: m.l - 8, y: y(v) + 4, "text-anchor": "end", class: "tick" }, svg);
      t.textContent = opts.yFormat ? opts.yFormat(v) : fmt(v);
    }
    const every = Math.ceil(n / Math.max(2, Math.floor(iw / 70)));
    opts.labels.forEach((lab, i) => {
      if (i !== n - 1 && (i % every !== 0 || n - 1 - i < every)) return;
      const t = el("text", { x: x(i), y: H - 8, "text-anchor": "middle", class: "tick" }, svg);
      t.textContent = lab;
    });

    opts.series.forEach((s) => {
      const d = s.values.map((v, i) => `${i ? "L" : "M"}${x(i)},${y(v)}`).join("");
      if (opts.area && opts.series.length === 1) {
        el("path", { d: `${d}L${x(n - 1)},${y(0)}L${x(0)},${y(0)}Z`, fill: s.color, opacity: 0.1 }, svg);
      }
      el("path", { d, fill: "none", stroke: s.color, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }, svg);
      const last = s.values[n - 1];
      el("circle", { cx: x(n - 1), cy: y(last), r: 4, fill: s.color, stroke: css("--card"), "stroke-width": 2 }, svg);
    });
    if (opts.directLabels) {
      // end labels: sort by height and push apart so they never overlap
      const labels = opts.series.map((s) => ({ name: s.name, y: y(s.values[n - 1]) + 4 })).sort((a, b) => a.y - b.y);
      for (let i = 1; i < labels.length; i++) if (labels[i].y - labels[i - 1].y < 14) labels[i].y = labels[i - 1].y + 14;
      const overflow = labels.length ? labels[labels.length - 1].y - (m.t + ih + 4) : 0;
      if (overflow > 0) labels.forEach((l) => (l.y -= overflow));
      labels.forEach((l) => { const t = el("text", { x: x(n - 1) + 10, y: l.y, class: "direct" }, svg); t.textContent = l.name; });
    }
    if (opts.budget) {
      el("line", { x1: m.l, x2: m.l + iw, y1: y(opts.budget), y2: y(opts.budget), class: "ref" }, svg);
      const t = el("text", { x: m.l + iw, y: y(opts.budget) + 14, "text-anchor": "end", class: "tick" }, svg);
      t.textContent = "Daily budget";
    }

    // hover layer
    const cross = el("line", { y1: m.t, y2: m.t + ih, class: "cross", visibility: "hidden" }, svg);
    const dots = opts.series.map((s) => el("circle", { r: 5, fill: s.color, stroke: css("--card"), "stroke-width": 2, visibility: "hidden" }, svg));
    const hit = el("rect", { x: m.l, y: m.t, width: iw, height: ih, fill: "transparent" }, svg);
    function move(ev) {
      const r = svg.getBoundingClientRect();
      const px = ev.clientX - r.left;
      const i = Math.max(0, Math.min(n - 1, Math.round(((px - m.l) / iw) * (n - 1))));
      cross.setAttribute("x1", x(i)); cross.setAttribute("x2", x(i)); cross.setAttribute("visibility", "visible");
      dots.forEach((d, k) => { d.setAttribute("cx", x(i)); d.setAttribute("cy", y(opts.series[k].values[i])); d.setAttribute("visibility", "visible"); });
      const rows = opts.series.map((s) => `<div class="tip-row"><i style="background:${s.color}"></i>${s.name}<b>${opts.yFormat ? opts.yFormat(s.values[i]) : fmt(s.values[i])}</b></div>`).join("");
      showTip(`<div class="tip-head">${opts.labels[i]}</div>${rows}`, ev.clientX, ev.clientY);
    }
    hit.addEventListener("pointermove", move);
    hit.addEventListener("pointerleave", () => { cross.setAttribute("visibility", "hidden"); dots.forEach((d) => d.setAttribute("visibility", "hidden")); hideTip(); });
  }

  // ---------- vertical columns (histogram) ----------
  function columns(container, opts) {
    container.innerHTML = "";
    const W = Math.max(container.clientWidth, 220);
    const H = opts.height || 200;
    const m = { t: 18, r: 8, b: 28, l: 8 };
    const iw = W - m.l - m.r, ih = H - m.t - m.b;
    const n = opts.items.length;
    const maxV = Math.max(...opts.items.map((d) => d.value));
    const gap = 6;
    const bw = (iw - gap * (n - 1)) / n;
    const svg = el("svg", { width: W, height: H, role: "img", "aria-label": opts.aria || "Column chart" }, container);
    el("line", { x1: m.l, x2: m.l + iw, y1: m.t + ih, y2: m.t + ih, class: "axis" }, svg);
    opts.items.forEach((d, i) => {
      const h = (d.value / maxV) * ih;
      const bx = m.l + i * (bw + gap), by = m.t + ih - h;
      const color = d.color || opts.color;
      const r = Math.min(4, bw / 2, h);
      el("path", { d: `M${bx},${m.t + ih}V${by + r}Q${bx},${by} ${bx + r},${by}H${bx + bw - r}Q${bx + bw},${by} ${bx + bw},${by + r}V${m.t + ih}Z`, fill: color, class: "mark" }, svg);
      const v = el("text", { x: bx + bw / 2, y: by - 5, "text-anchor": "middle", class: "val" }, svg);
      v.textContent = d.value;
      const t = el("text", { x: bx + bw / 2, y: H - 8, "text-anchor": "middle", class: "tick" }, svg);
      t.textContent = d.bin;
      const hit = el("rect", { x: bx - gap / 2, y: m.t, width: bw + gap, height: ih, fill: "transparent" }, svg);
      hit.addEventListener("pointermove", (ev) => showTip(`<div class="tip-head">Score ${d.bin}</div><div class="tip-row">${d.value} jobs</div>`, ev.clientX, ev.clientY));
      hit.addEventListener("pointerleave", hideTip);
    });
  }

  // ---------- HTML horizontal bars ----------
  function bars(container, opts) {
    const maxV = opts.max || Math.max(...opts.items.map((d) => d.value));
    container.innerHTML = `<div class="hbars">${opts.items
      .map(
        (d, i) => `<div class="hbar" tabindex="0" data-i="${i}">
          <span class="hbar-label">${d.label}</span>
          <span class="hbar-track"><span class="hbar-fill" style="width:${(d.value / maxV) * 100}%;background:${d.color || opts.color}"></span></span>
          <span class="hbar-val">${opts.format ? opts.format(d.value) : fmt(d.value)}</span>
          ${d.badge ? `<span class="hbar-badge ${d.badgeClass || ""}">${d.badge}</span>` : ""}
        </div>`
      )
      .join("")}</div>`;
    container.querySelectorAll(".hbar").forEach((row) => {
      const d = opts.items[+row.dataset.i];
      if (!d.tip) return;
      row.addEventListener("pointermove", (ev) => showTip(d.tip, ev.clientX, ev.clientY));
      row.addEventListener("pointerleave", hideTip);
    });
  }

  // ---------- 100% stacked rows ----------
  function stacked(container, opts) {
    const legend = opts.keys.map((k, i) => `<span class="lg"><i style="background:${opts.colors[i]}"></i>${k}</span>`).join("");
    container.innerHTML =
      `<div class="legend">${legend}</div>` +
      opts.rows
        .map(
          (r) => `<div class="stack-row"><span class="stack-label">${r.label}</span><span class="stack">${r.parts
            .map((p, i) => `<span class="seg" style="flex:${p.value};background:${opts.colorOf ? opts.colorOf(p.name) : opts.colors[i]}" data-tip="${r.label}: ${p.name} ${p.value}%"><b>${p.value}%</b></span>`)
            .join("")}</span></div>`
        )
        .join("");
    container.querySelectorAll(".seg").forEach((s) => {
      s.addEventListener("pointermove", (ev) => showTip(s.dataset.tip, ev.clientX, ev.clientY));
      s.addEventListener("pointerleave", hideTip);
    });
  }

  // ---------- progress ring ----------
  function ring(container, opts) {
    const size = opts.size || 132, sw = opts.stroke || 12;
    const r = (size - sw) / 2, c = 2 * Math.PI * r;
    const frac = Math.min(1, opts.value / opts.max);
    container.innerHTML = `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" role="img" aria-label="${opts.value} of ${opts.max}">
      <circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="${opts.track}" stroke-width="${sw}"/>
      <circle class="ring-fill" cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="${opts.color}" stroke-width="${sw}" stroke-linecap="round"
        stroke-dasharray="${c}" stroke-dashoffset="${c * (1 - frac)}" transform="rotate(-90 ${size / 2} ${size / 2})" style="--c:${c}"/>
      <text x="50%" y="48%" text-anchor="middle" class="ring-num">${opts.value}<tspan class="ring-of"> / ${opts.max}</tspan></text>
      <text x="50%" y="64%" text-anchor="middle" class="ring-cap">${opts.caption || ""}</text>
    </svg>`;
  }

  // ---------- small score ring for job cards ----------
  function scoreBadge(score) {
    const size = 54, sw = 5, r = (size - sw) / 2, c = 2 * Math.PI * r;
    const color = score >= 85 ? "var(--score-high)" : score >= 70 ? "var(--score-mid)" : "var(--score-low)";
    return `<svg class="score" width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" role="img" aria-label="Match score ${score}">
      <circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="var(--line)" stroke-width="${sw}"/>
      <circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="${color}" stroke-width="${sw}" stroke-linecap="round"
        stroke-dasharray="${c}" stroke-dashoffset="${c * (1 - score / 100)}" transform="rotate(-90 ${size / 2} ${size / 2})"/>
      <text x="50%" y="57%" text-anchor="middle">${score}</text></svg>`;
  }

  window.Charts = { line, columns, bars, stacked, ring, scoreBadge, hideTip, fmt };
})();
