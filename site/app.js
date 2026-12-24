(function () {
  const app = document.getElementById("app");
  const R = window.Replay;
  const cache = {};
  const { words, hhmm, short, pct } = R;
  const STEP_MS = 1400;
  const narrow = window.matchMedia("(max-width: 720px)");
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)");
  let autoplayed = false;

  function el(tag, attrs, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v === true ? "" : v);
    }
    for (const kid of kids.flat(Infinity)) if (kid != null && kid !== false) n.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    return n;
  }

  // SVG goes through a template so the HTML parser picks the namespace; no URL string is needed.
  function svg(markup) {
    const t = document.createElement("template");
    t.innerHTML = markup.trim();
    return t.content.firstChild;
  }
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  function getJSON(path) {
    return cache[path] || (cache[path] = fetch(path).then((r) => {
      if (!r.ok) throw new Error(path + " " + r.status);
      return r.json();
    }));
  }

  function setNav(name) {
    document.querySelectorAll("nav a").forEach((a) => {
      if (a.dataset.nav === name) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
  }

  const badge = (text, cls) => el("span", { class: "badge " + (cls || "") }, text);
  const pretty = (o) => JSON.stringify(o, null, 2);
  const num = (x) => Number(x).toLocaleString("en-US");

  const ICON = {
    search_logs: '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="7" cy="7" r="4.5"/><path d="M10.5 10.5 14 14"/></svg>',
    get_metric: '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M2 12 6 7l3 3 5-6"/></svg>',
    recent_changes: '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="8" cy="8" r="2.5"/><path d="M1 8h4.5M10.5 8H15"/></svg>',
    read_runbook: '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M2.5 3h4.5v10H2.5zM9 3h4.5v10H9z"/></svg>',
    submit_ticket: '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M2 4h12v3a1.5 1.5 0 0 0 0 3v2H2v-2a1.5 1.5 0 0 0 0-3z"/></svg>',
  };

  // One score: big number, baseline line, and two bars sized through CSSOM (the CSP blocks style attributes).
  function scoreTile(label, a, b, fmt, note) {
    const bar = (v, cls) => { const d = el("div", { class: "bar " + cls }); d.style.width = Math.max(0, Math.min(1, v)) * 100 + "%"; return d; };
    return el("div", { class: "card tile", title: label + ": agent " + fmt(a) + ", rule baseline " + fmt(b) },
      el("div", { class: "lab" }, label),
      el("div", { class: "big" }, fmt(a)),
      el("div", { class: "vs" }, "Rule baseline " + fmt(b)),
      note ? el("div", { class: "weak" }, note) : null,
      el("div", { class: "bars", "aria-hidden": "true" }, bar(a, "agent"), bar(b, "base")));
  }

  function scoresSection(ev) {
    const t = ev.test, a = t.agent.overall, b = t.baseline.overall;
    const f3 = (v) => v.toFixed(3);
    return el("section", { "aria-label": "Held-out scores" },
      el("div", { class: "scores" },
        scoreTile("Cause accuracy", a.cause_accuracy, b.cause_accuracy, pct),
        scoreTile("Grouping F1", a.grouping_f1, b.grouping_f1, f3),
        scoreTile("Evidence rate", a.evidence_rate, b.evidence_rate, pct),
        scoreTile("Severity match", a.severity_match, b.severity_match, pct, "Weak spot: often P1 where the key says P2")),
      el("div", { class: "legend" },
        el("span", {}, el("span", { class: "sw" }), "Agent"), el("span", {}, el("span", { class: "sw base" }), "Rule baseline"),
        el("span", {}, "Scored once on " + t.incidents.length + " held-out incidents, " + a.runs + " runs, " + t.date)));
  }

  const sevClass = { critical: "bad", warning: "warn" };

  async function demo(id) {
    setNav("demo");
    const [index, ev] = await Promise.all([getJSON("data/index.json"), getJSON("data/eval.json")]);
    const current = index.find((i) => i.id === id) || index.find((i) => i.split === "test");
    const data = await getJSON("data/" + current.id + ".json");

    const picker = el("select", { id: "picker" },
      ["test", "dev"].map((split) => el("optgroup", { label: split === "test" ? "Held out (15)" : "Tuning (10)" },
        index.filter((i) => i.split === split).map((i) => {
          const o = el("option", { value: i.id }, i.id + " · " + i.causes.map(words).join(" + ") + " · " + i.alerts + " alerts");
          if (i.id === current.id) o.selected = true;
          return o;
        }))));
    picker.addEventListener("change", () => { location.hash = "#/incident/" + picker.value; });

    const faults = data.groups.length;
    const header = el("section", { class: "inc" },
      el("div", {},
        el("h2", {}, current.id + " · " + data.groups.map((g) => words(g.cause)).join(" + ")),
        el("div", { class: "badges" },
          badge(current.split === "test" ? "Held out: not used for tuning" : "Tuning set: result is optimistic", "acc"),
          badge(data.alerts.length + " alerts"), badge(faults + (faults > 1 ? " faults" : " fault")), badge(data.unrelated.length + " unrelated"))),
      el("label", {}, "Incident ", picker));

    const run = runPanel(data);
    app.replaceChildren(el("div", { class: "demo" },
      el("p", { class: "lede" }, "Pick an incident, then replay a recorded run of the agent step by step. Nothing here calls a model: every step was recorded earlier."),
      scoresSection(ev), header,
      el("section", {}, el("h3", {}, "Alerts the agent received"), run.alertsList),
      run.box, run.tickets,
      el("p", { class: "foot" }, "These are the agent's recorded tool calls and their results, replayed. They are not the model's private reasoning. The incidents are generated, so the scores describe this set, not production traffic.")));
    run.start();
  }

  function runPanel(data) {
    const S = { run: 0, shown: 0, sel: -1, timer: null, oneCol: narrow.matches };
    const run = () => data.runs[S.run];
    const total = () => run().trace.length;
    const done = () => S.shown >= total();
    // The key stays hidden until the run ends so a viewer can judge the agent before seeing the answer.
    const keyOn = () => done();
    const keyLines = R.keyLines(data.groups);
    const groupOf = {};
    data.groups.forEach((g, i) => g.alerts.forEach((a) => (groupOf[a] = i + 1)));

    const runSel = el("select", { "aria-label": "Recorded run" }, data.runs.map((_, i) => el("option", { value: i }, "Run " + (i + 1) + " of " + data.runs.length)));
    const guard = (fn) => () => { stop(); fn(); };
    // aria-disabled, not disabled, so a focused button keeps focus at either end of the run.
    const reset = el("button", { type: "button", onclick: guard(() => { if (S.shown > 0) go(0); }) }, "Reset");
    const back = el("button", { type: "button", onclick: guard(() => { if (S.shown > 0) go(S.shown - 1); }) }, "Back");
    const next = el("button", { type: "button", class: "primary", onclick: guard(() => { if (!done()) go(S.shown + 1); }) }, "Next step");
    const play = el("button", { type: "button", onclick: () => {
      if (S.timer) { stop(); update(); return; }
      startPlay();
    } }, "Play");
    const counter = el("span", { class: "count", "aria-live": "polite" });
    const meter = el("div", { class: "meter", "aria-hidden": "true" });
    const stats = el("div", { class: "stats" });
    const body = el("div", {});
    const alertsList = el("ul", { class: "card alerts" });
    const tickets = el("section", {});
    const box = el("section", { class: "card runbox", "aria-label": "Agent run" },
      el("div", { class: "bar2" }, runSel, reset, back, next, play, counter), meter, stats, body);

    function stop() { if (S.timer) { clearInterval(S.timer); S.timer = null; } }
    function go(n) { S.shown = Math.max(0, Math.min(total(), n)); S.sel = -1; update(); }
    function startPlay() {
      if (done()) S.shown = 0;
      const tick = () => { S.shown++; S.sel = -1; if (done()) stop(); update(); };
      S.timer = setInterval(tick, STEP_MS);
      tick();
    }

    runSel.addEventListener("change", () => { stop(); S.run = +runSel.value; S.shown = 0; S.sel = -1; build(); update(); });
    box.addEventListener("keydown", (e) => {
      if (e.target.tagName === "SELECT") return;
      if (e.key === "ArrowRight") { e.preventDefault(); stop(); if (!done()) go(S.shown + 1); else update(); }
      else if (e.key === "ArrowLeft") { e.preventDefault(); stop(); if (S.shown > 0) go(S.shown - 1); else update(); }
    });
    narrow.addEventListener("change", () => { S.oneCol = narrow.matches; build(); update(); });

    // The step list is built once per run and only restyled afterwards, so a focused step button keeps focus.
    const L = { two: null, ol: null, det: null, btns: [] };
    function build() {
      body.replaceChildren();
      L.two = null;
      if (S.oneCol) return;
      L.ol = el("ol", { class: "steps", "aria-label": "Steps" });
      L.det = el("div", { class: "card detail", "aria-label": "Step detail" });
      L.btns = run().trace.map((_, i) => {
        const b = el("button", { type: "button", onclick: () => { if (i < S.shown) { stop(); S.sel = i; update(); } } });
        L.ol.append(el("li", {}, b));
        return b;
      });
      L.two = el("div", { class: "two" }, L.ol, L.det);
      body.append(L.two);
    }

    function detail(s) {
      const a = s.args || {}, r = s.result || {}, box = el("div", { class: "det-body" });
      if (r.error && s.tool !== "submit_ticket") {
        box.append(el("div", { class: "callout warnbox" }, el("strong", {}, "The tool answered with an error, not the model. "), r.error,
          r.topics ? el("div", { class: "chips" }, "Runbooks it offered:", r.topics.map((t) => el("span", { class: "chip" }, t))) : null));
      } else if (s.tool === "search_logs") {
        box.append(el("div", {}, "Query ", el("code", { class: "q" }, a.query)));
        const ul = el("ul", { class: "lines" });
        for (const m of r.matches || []) {
          const k = keyOn() && keyLines.includes(m.line);
          ul.append(el("li", { class: k ? "key" : null }, el("span", { class: "file" }, m.file.replace("logs/", "")), el("code", {}, m.line),
            k ? el("span", { class: "keytag" }, "Answer-key evidence line") : null));
        }
        box.append(ul);
        const got = (r.matches || []).length;
        if ((r.total_matches || got) > got) box.append(el("p", { class: "muted" }, "The tool returned " + got + " of " + r.total_matches + " matching lines."));
      } else if (s.tool === "get_metric") {
        for (const se of (r.series || []).slice(0, 3)) box.append(spark(se));
      } else if (s.tool === "recent_changes") {
        const c = r.changes || [];
        if (!c.length) box.append(el("p", { class: "empty" }, "No deploys or config changes were recorded" + (a.service ? " for " + a.service : "") + " around the incident."));
        else box.append(el("ul", { class: "changes" }, c.map((x) => el("li", {}, el("span", { class: "time" }, hhmm(x.time) + "Z"), " ", el("span", { class: "chip" }, x.type), " ", x.description, el("span", { class: "muted" }, " · " + x.service + " · by " + x.author)))));
      } else if (s.tool === "read_runbook") {
        box.append(el("pre", {}, r.text || ""));
      } else if (s.tool === "submit_ticket") {
        if (r.accepted) box.append(el("div", { class: "callout okbox" }, el("strong", {}, "Accepted. "), "The ticket validator checked every field and filed it as ticket " + r.ticket_number + ". The ticket is shown below the run."));
        else box.append(el("div", { class: "callout warnbox" }, el("strong", {}, "Rejected by the ticket validator. "), "It sent these errors back so the model could fix them:",
          el("ul", {}, (r.errors || []).map((e) => el("li", {}, el("code", {}, e))))));
      }
      box.append(el("details", { class: "raw" }, el("summary", {}, "Raw arguments and result (JSON)"), el("pre", {}, pretty(a) + "\n\n" + pretty(r))));
      return box;
    }

    function spark(se) {
      const W = 560, H = 140, L0 = 44, R0 = 14, T = 14, B = 26, p = se.points, ratio = R.isRatio(se.metric);
      const t0 = Date.parse(p[0][0]), t1 = Date.parse(p[p.length - 1][0]);
      const lo = ratio ? 0 : se.min;
      let hi = ratio ? Math.min(1, Math.max(0.1, Math.ceil(se.max * 10) / 10)) : se.max;
      if (hi === lo) hi = lo + 1;
      const X = (t) => L0 + (t - t0) / (t1 - t0) * (W - L0 - R0);
      const Y = (v) => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
      const d = p.map((pt, i) => (i ? "L" : "M") + X(Date.parse(pt[0])).toFixed(1) + " " + Y(pt[1]).toFixed(1)).join(" ");
      const inst = (se.labels || {}).instance;
      let marks = "", k = 0;
      for (const a of data.alerts) {
        const t = Date.parse(a.startsAt);
        if (a.instance !== inst || t < t0 || t > t1) continue;
        const x = X(t), right = x > W * 0.55;
        // Each marker label sits one row lower than the previous so neighbours do not overlap.
        marks += '<line x1="' + x.toFixed(1) + '" x2="' + x.toFixed(1) + '" y1="' + T + '" y2="' + (H - B) + '" stroke="var(--bad)" stroke-width="1"/><text x="' + (right ? x - 4 : x + 4).toFixed(1) + '" y="' + (T + 10 + 13 * k) + '"' + (right ? ' text-anchor="end"' : "") + ">" + esc(a.alertname) + " " + hhmm(a.startsAt) + "Z</text>";
        k++;
      }
      const label = R.metricName(se.metric) + " on " + inst + ", " + R.stepResult({ tool: "get_metric", args: {}, result: { series: [se] } }).text;
      const g = svg('<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + esc(label) + '">' +
        '<line x1="' + L0 + '" x2="' + (W - R0) + '" y1="' + Y(lo) + '" y2="' + Y(lo) + '" stroke="var(--line)"/><line x1="' + L0 + '" x2="' + (W - R0) + '" y1="' + Y(hi) + '" y2="' + Y(hi) + '" stroke="var(--line)"/>' +
        '<text x="' + (L0 - 6) + '" y="' + (Y(hi) + 4) + '" text-anchor="end">' + R.fmtVal(se.metric, hi) + '</text><text x="' + (L0 - 6) + '" y="' + (Y(lo) + 4) + '" text-anchor="end">' + R.fmtVal(se.metric, lo) + "</text>" +
        '<text x="' + L0 + '" y="' + (H - 8) + '">' + hhmm(p[0][0]) + 'Z</text><text x="' + (W - R0) + '" y="' + (H - 8) + '" text-anchor="end">' + hhmm(p[p.length - 1][0]) + "Z</text>" + marks +
        '<path d="' + d + '" fill="none" stroke="var(--accent)" stroke-width="2" stroke-linejoin="round"/>' +
        '<g class="hov" visibility="hidden"><line y1="' + T + '" y2="' + (H - B) + '" stroke="var(--muted)" stroke-width="1"/><circle r="4" fill="var(--accent)" stroke="var(--card)" stroke-width="2"/><text class="hovtext" y="' + (H - 8) + '" text-anchor="middle"></text></g>' +
        '<rect x="' + L0 + '" y="0" width="' + (W - L0 - R0) + '" height="' + H + '" fill="transparent"/></svg>');
      const hov = g.querySelector(".hov"), ln = hov.querySelector("line"), dot = hov.querySelector("circle"), tx = hov.querySelector("text");
      const hit = g.querySelector("rect");
      hit.addEventListener("pointermove", (e) => {
        const b = g.getBoundingClientRect(), x = (e.clientX - b.left) / b.width * W;
        let best = 0, bd = Infinity;
        p.forEach((pt, i) => { const dd = Math.abs(X(Date.parse(pt[0])) - x); if (dd < bd) { bd = dd; best = i; } });
        const px = X(Date.parse(p[best][0])), py = Y(p[best][1]);
        ln.setAttribute("x1", px); ln.setAttribute("x2", px); dot.setAttribute("cx", px); dot.setAttribute("cy", py);
        tx.setAttribute("x", Math.min(Math.max(px, L0 + 50), W - R0 - 50));
        tx.textContent = hhmm(p[best][0]) + "Z  " + R.fmtVal(se.metric, p[best][1]);
        hov.setAttribute("visibility", "visible");
      });
      hit.addEventListener("pointerleave", () => hov.setAttribute("visibility", "hidden"));
      return el("div", { class: "spark" }, el("div", { class: "muted small" }, se.metric + (inst ? " on " + inst : "") + " (hover for values)"), g);
    }

    function head(s, i) {
      const kind = R.stepKind(s);
      return el("div", { class: "dh" }, el("span", { class: "muted" }, "Step " + (i + 1)), el("h4", {}, R.stepTitle(s)),
        badge(R.stepLabel(s), kind === "ok" ? "ok" : kind === "warn" ? "warn" : ""));
    }

    function drawAlerts(shownTickets) {
      const tmap = {};
      shownTickets.forEach((t, i) => t.alerts.forEach((a) => (tmap[a] = i + 1)));
      alertsList.replaceChildren(...data.alerts.map((a) => {
        const tags = [];
        if (tmap[a.fingerprint]) tags.push(badge("On ticket " + tmap[a.fingerprint], "acc"));
        if (keyOn()) tags.push(groupOf[a.fingerprint] ? badge("Key: fault " + groupOf[a.fingerprint]) : badge("Key: unrelated", "muted"));
        return el("li", {}, el("span", {}, badge(a.severity, sevClass[a.severity] || "")),
          el("span", {}, el("strong", {}, a.alertname), el("br"), el("span", { class: "time" }, a.service + " · " + hhmm(a.startsAt) + "Z")),
          el("span", { class: "sum" }, a.summary), el("span", { class: "tags" }, tags));
      }));
    }

    function drawRun() {
      const tr = run().trace, rn = run();
      meter.replaceChildren(...tr.map((s, i) => el("span", { class: i < S.shown ? R.stepKind(s) : null })));
      const inv = tr.filter((s) => s.tool !== "submit_ticket").length, sub = tr.length - inv;
      stats.replaceChildren(
        el("span", {}, inv + " investigation calls and " + sub + " ticket submission" + (sub === 1 ? "" : "s") + " (the agent may make up to 8 calls)"),
        el("span", {}, "Recorded: " + rn.latency_s.toFixed(1) + " s · " + num(rn.tokens_in) + " tokens in · " + num(rn.tokens_out) + " out"));
      const sel = S.sel < 0 || S.sel >= S.shown ? S.shown - 1 : S.sel;
      const intro = el("p", { class: "muted" }, "The agent receives the " + data.alerts.length + " alerts above. Press Next step to see its first tool call.");
      if (!S.oneCol) {
        tr.forEach((s, i) => {
          const b = L.btns[i];
          if (i < S.shown) {
            const sm = R.stepResult(s), ic = svg(ICON[s.tool] || ICON.search_logs);
            ic.setAttribute("class", "ico");
            b.classList.remove("pend"); b.removeAttribute("aria-disabled");
            b.replaceChildren(el("span", { class: "n" }, i + 1), ic, el("span", {}, R.stepTitle(s)), el("span", { class: "out " + sm.tone }, short(sm.text, 90)));
            if (i === sel) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current");
          } else {
            b.classList.add("pend"); b.setAttribute("aria-disabled", "true"); b.removeAttribute("aria-current");
            b.replaceChildren("Step " + (i + 1) + " · not replayed yet");
          }
        });
        L.det.replaceChildren(...(sel < 0 ? [intro] : [head(tr[sel], sel), detail(tr[sel])]));
      } else {
        body.replaceChildren(el("div", { class: "one" }, S.shown === 0 ? intro : null,
          tr.slice(0, S.shown).map((s, i) => el("div", { class: "card detail" }, head(s, i), detail(s))),
          S.shown > 0 && !done() ? el("p", { class: "muted" }, "Step " + (S.shown + 1) + " of " + total() + " comes next.") : null));
      }
    }

    function drawTickets(shownTickets) {
      const out = [];
      if (shownTickets.length) out.push(el("h3", {}, shownTickets.length > 1 ? "Tickets the agent filed" : "Ticket the agent filed"));
      shownTickets.forEach((t, i) => {
        const rows = keyOn() ? R.checkTicket(t, data.groups, data.unrelated) : [];
        const glyph = { match: "✓", partial: "!", miss: "✕" };
        out.push(el("div", { class: "card ticket" },
          el("h4", {}, "Ticket " + (i + 1) + ": " + t.title),
          el("div", { class: "badges" }, badge(t.severity), badge(words(t.cause)), badge("confidence " + t.confidence)),
          el("p", {}, t.cause_summary),
          el("div", {}, el("strong", { class: "small" }, "Quoted evidence"),
            el("div", { class: "ev" }, t.evidence.map((e) => { const k = keyOn() && keyLines.includes(e.line); return el("div", { class: k ? "kev" : null, title: k ? "Answer-key evidence line" : null }, e.file.replace("logs/", "") + ": " + e.line); }))),
          el("div", {}, el("strong", { class: "small" }, "Next steps"), el("ul", { class: "next" }, t.next_steps.map((x) => el("li", {}, x)))),
          rows.length ? el("ul", { class: "check", "aria-label": "Check against the answer key" }, el("li", { class: "chh" }, el("strong", {}, "Answer-key check")),
            rows.map((r) => el("li", {}, el("span", { class: "mk " + r.mark }, glyph[r.mark] + " " + r.mark), el("span", { class: "muted" }, r.name), el("span", {}, r.text))))
            : el("p", { class: "muted" }, "The answer-key check appears when the run ends.")));
      });
      if (done() && !run().tickets.length) {
        out.push(el("div", { class: "callout badbox" }, el("strong", {}, "This run filed no ticket. "),
          "The key's " + data.groups.map((g) => words(g.cause) + " fault (" + g.alerts.length + " alerts)").join(" and ") + " went unreported." + (run().error ? " Run error: " + run().error : "")));
      }
      tickets.replaceChildren(...out);
    }

    function update() {
      const t = total(), shownTickets = R.revealedTickets(run(), S.shown);
      reset.setAttribute("aria-disabled", String(S.shown === 0));
      back.setAttribute("aria-disabled", String(S.shown === 0));
      next.setAttribute("aria-disabled", String(S.shown >= t));
      play.textContent = S.timer ? "Pause" : "Play";
      counter.textContent = "Step " + S.shown + " of " + t;
      drawAlerts(shownTickets); drawRun(); drawTickets(shownTickets);
    }

    build(); update();
    return {
      box, tickets, alertsList,
      // Plays run 1 once when the page first opens, unless the visitor asks for less motion.
      start() { if (!autoplayed && !calm.matches) { autoplayed = true; startPlay(); } else autoplayed = true; },
    };
  }

  async function evaluation() {
    setNav("evaluation");
    const ev = await getJSON("data/eval.json");
    const t = ev.test, a = t.agent.overall, b = t.baseline.overall, d = ev.dev.agent.overall;
    const rows = [
      ["Cause accuracy (headline)", pct(a.cause_accuracy), pct(b.cause_accuracy)],
      ["Grouping pairwise F1", a.grouping_f1.toFixed(3), b.grouping_f1.toFixed(3)],
      ["Evidence rate", pct(a.evidence_rate), pct(b.evidence_rate)],
      ["Severity match", pct(a.severity_match), pct(b.severity_match)],
      ["Latency per run", a.latency_s.toFixed(1) + " s", b.latency_s < 0.01 ? "under 0.01 s" : b.latency_s.toFixed(2) + " s"],
      ["Cost per run", "$0 (free trial key)", "$0"]];
    app.replaceChildren(el("div", {},
      el("h2", {}, "Held-out scores"),
      el("p", { class: "lede" }, "Scored once on the " + t.incidents.length + " held-out incidents, " + t.runs + " runs each (" + a.runs + " runs), with " + t.model + " on " + t.date + ". The held-out split was not used to tune anything."),
      scoresSection(ev),
      el("div", { class: "tablewrap" }, el("table", {},
        el("thead", {}, el("tr", {}, ["Score", "Agent", "Rule baseline"].map((h) => el("th", {}, h)))),
        el("tbody", {}, rows.map((r) => el("tr", {}, r.map((c) => el("td", {}, c))))))),
      el("p", {}, "Severity is the weak spot: the agent often rates P1 where the answer key says P2. The agent quoted " + a.fabricated_lines + " evidence lines out of " + a.quoted_lines + " that are not in the logs. Latency was measured with three runs in parallel on a shared trial key."),
      el("h2", {}, "Per incident (agent / baseline)"),
      el("div", { class: "tablewrap" }, el("table", {},
        el("thead", {}, el("tr", {}, ["Incident", "Cause accuracy", "Grouping F1", "Evidence rate", "Severity match"].map((h) => el("th", {}, h)))),
        el("tbody", {}, t.incidents.map((id) => {
          const x = t.agent.per_incident[id], y = t.baseline.per_incident[id];
          return el("tr", {}, el("td", {}, el("a", { href: "#/incident/" + id }, id)),
            el("td", {}, pct(x.cause_accuracy) + " / " + pct(y.cause_accuracy)),
            el("td", {}, x.grouping_f1.toFixed(2) + " / " + y.grouping_f1.toFixed(2)),
            el("td", {}, pct(x.evidence_rate) + " / " + pct(y.evidence_rate)),
            el("td", {}, pct(x.severity_match) + " / " + pct(y.severity_match)));
        })))),
      el("h2", {}, "Tuning set"),
      el("p", {}, "On the 10 tuning incidents the final prompt scored " + pct(d.cause_accuracy) + " cause accuracy and " + pct(d.severity_match) + " severity match. Those incidents shaped the prompt, so read the held-out table instead."),
      el("h2", {}, "How the scores are defined"),
      el("ul", {},
        el("li", {}, "Cause accuracy: share of true groups whose matching ticket has the true cause. A ticket matches the true group it shares most alerts with."),
        el("li", {}, "Grouping pairwise F1: F1 over pairs of alerts placed on the same ticket, against pairs in the same true group."),
        el("li", {}, "Evidence rate: share of true groups whose ticket quotes at least one answer-key log line exactly."),
        el("li", {}, "Severity match: share of true groups whose ticket has the true severity."),
        el("li", {}, "Rule baseline: alerts of the same service within 10 minutes form a group; keywords in alerts and nearby log lines choose the cause."))));
  }

  function about() {
    setNav("about");
    app.replaceChildren(el("div", {},
      el("h2", {}, "What this is"),
      el("p", {}, "An agent that reads a batch of Prometheus Alertmanager alerts, investigates with four tools (search_logs, get_metric, recent_changes, read_runbook; up to 8 calls), groups related alerts and files one validated ticket per group."),
      el("p", {}, "This page is a replay. It is a static site with no server and no model key; every run you see was recorded earlier and saved as a file. Nothing you do here calls a model."),
      el("h2", {}, "The data"),
      el("ul", {},
        el("li", {}, "All 25 incidents are generated by a script, modeled on public postmortem patterns, with realistic nginx, PostgreSQL and systemd log formats."),
        el("li", {}, "Names, hosts and addresses are invented. No company or customer data is included."),
        el("li", {}, "The answer keys come from the generator, so the score measures this set, not real production traffic."),
        el("li", {}, "10 incidents were used to tune the prompt; 15 were held out and scored once.")),
      el("h2", {}, "AI assistance"),
      el("p", {}, "This project was developed by Kaya Acarbay with AI coding assistants, including the code, the data generator and this page. The owner checks the answer keys and the ticket format. The agent being demonstrated calls an AI model (NVIDIA's Nemotron 3.5 Super VL through an OpenAI-compatible interface)."),
      el("h2", {}, "Limits"),
      el("p", {}, "Severity matching is weak. Latency was measured on a shared free trial key. Three runs per incident is a small sample, so single percentages move by several points between runs."),
      el("p", {}, el("a", { href: "#/evaluation" }, "See the scores"))));
  }

  function route() {
    const h = location.hash.replace(/^#\/?/, "");
    const go = h.startsWith("incident/") ? demo(h.slice(9)) : h === "evaluation" ? evaluation() : h === "about" ? Promise.resolve(about()) : demo(null);
    go.catch((e) => app.replaceChildren(el("p", { class: "bad" }, "Could not load the page: " + e.message)));
  }
  window.addEventListener("hashchange", () => { route(); window.scrollTo(0, 0); });
  route();
})();
