(function () {
  const app = document.getElementById("app");
  const R = window.Replay;
  const cache = {};

  function el(tag, attrs, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v);
    }
    for (const kid of kids.flat()) if (kid != null) n.append(kid.nodeType ? kid : document.createTextNode(kid));
    return n;
  }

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
  const words = (c) => c.replace(/_/g, " ");

  async function demo(id) {
    setNav("demo");
    const index = await getJSON("data/index.json");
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

    const out = el("div", {},
      el("p", { class: "lede" }, "Pick one of the 25 sample incidents, then step through a saved run of the agent. Nothing here calls a model: every step was recorded earlier."),
      el("div", { class: "controls" }, el("label", { for: "picker" }, "Incident"), picker),
      el("p", { class: "muted" }, current.split === "test" ? "This incident was held out: it was not used to tune the agent." : "This incident was used to tune the agent, so its result is optimistic."),
      el("h2", {}, "Raw alerts"), alertsTable(data),
      el("h2", {}, "Answer key groups"), groupsView(data),
      el("h2", {}, "Agent run"), replayView(data));
    app.replaceChildren(out);
  }

  function alertsTable(data) {
    const groupOf = {};
    data.groups.forEach((g, i) => g.alerts.forEach((a) => (groupOf[a] = "Group " + (i + 1))));
    return el("div", { class: "tablewrap" }, el("table", {},
      el("thead", {}, el("tr", {}, ["Alert", "Service", "Severity", "Summary", "Starts", "Key"].map((h) => el("th", {}, h)))),
      el("tbody", {}, data.alerts.map((a) => el("tr", {},
        el("td", {}, a.alertname), el("td", {}, a.service), el("td", {}, a.severity), el("td", {}, a.summary),
        el("td", { class: "nowrap", title: a.startsAt }, a.startsAt.slice(5, 16).replace("T", " ") + "Z"),
        el("td", {}, groupOf[a.fingerprint] || "unrelated"))))));
  }

  function groupsView(data) {
    const nodes = data.groups.map((g, i) => el("div", { class: "card" },
      el("strong", {}, "Group " + (i + 1) + ": " + words(g.cause)), " ", badge(g.severity),
      el("div", { class: "muted" }, g.alerts.length + " alerts"),
      el("pre", {}, g.evidence.map((e) => e.line).join("\n"))));
    nodes.push(el("p", { class: "muted" }, data.unrelated.length + " alert(s) belong to no fault and should stay out of every ticket."));
    return el("div", {}, nodes);
  }

  function replayView(data) {
    let runIdx = 0, shown = 0, timer = null;
    const stop = () => { if (timer) { clearInterval(timer); timer = null; } };
    const total = () => data.runs[runIdx].trace.length;
    const runSel = el("select", { "aria-label": "Recorded run" }, data.runs.map((_, i) => el("option", { value: i }, "Run " + (i + 1))));
    const reset = el("button", { onclick: () => { stop(); shown = 0; update(); } }, "Reset");
    const back = el("button", { onclick: () => { stop(); shown--; update(); } }, "Back");
    const next = el("button", { class: "primary", onclick: () => { stop(); shown++; update(); } }, "Next step");
    const play = el("button", { onclick: () => {
      if (timer) { stop(); update(); return; }
      if (shown >= total()) shown = 0;
      timer = setInterval(() => { shown++; if (shown >= total()) stop(); update(); }, 1400);
      update();
    } }, "Play");
    const counter = el("span", { class: "muted", "aria-live": "polite" });
    runSel.addEventListener("change", () => { stop(); runIdx = +runSel.value; shown = 0; update(); });
    const body = el("div", {});
    const box = el("div", {}, el("p", { class: "muted" }, "The model reads the alerts, calls up to 8 tools and files tickets."),
      el("div", { class: "controls" }, runSel, reset, back, next, play, counter), body);

    // The controls and the live counter persist so the pressed button keeps focus; only the trace below is rebuilt.
    function update() {
      const run = data.runs[runIdx];
      reset.disabled = back.disabled = shown === 0;
      next.disabled = shown >= total();
      play.textContent = timer ? "Pause" : "Play";
      counter.textContent = "Step " + shown + " of " + total();

      const steps = run.trace.slice(0, shown).map((s, i) => el("div", { class: "step" + (s.tool === "submit_ticket" && !(s.result && s.result.accepted) ? " rejected" : "") },
        el("strong", {}, (i + 1) + ". " + R.stepLabel(s)),
        el("div", { class: "muted" }, "Arguments"), el("pre", {}, pretty(s.args)),
        el("div", { class: "muted" }, "Result"), el("pre", {}, pretty(s.result))));
      const tickets = R.revealedTickets(run, shown).map((t) => ticketView(t, data.groups));
      const done = shown >= total();
      body.replaceChildren(el("div", {},
        shown === 0 ? el("p", { class: "muted" }, "Press Next step to see the agent's first tool call.") : null,
        steps,
        tickets.length ? el("h3", {}, "Ticket draft" + (tickets.length > 1 ? "s" : "")) : null,
        tickets,
        done && !run.tickets.length ? el("p", { class: "card" }, "This run filed no ticket.") : null,
        done ? el("p", { class: "muted" }, "Run finished in " + run.latency_s + " s using " + run.tokens_in + " tokens in and " + run.tokens_out + " out." + (run.error ? " Run error: " + run.error : "")) : null));
    }
    update();
    return box;
  }

  function ticketView(t, groups) {
    const g = R.matchGroup(t, groups);
    const verdict = !g ? badge("matches no key group", "bad") : [
      badge(t.cause === g.cause ? "cause matches key" : "cause differs from key (" + words(g.cause) + ")", t.cause === g.cause ? "ok" : "bad"), " ",
      badge(t.severity === g.severity ? "severity matches key" : "key severity " + g.severity, t.severity === g.severity ? "ok" : "warn")];
    return el("div", { class: "card" },
      el("strong", {}, t.title),
      el("div", {}, badge(t.severity), " ", badge(words(t.cause)), " ", badge("confidence " + t.confidence)),
      el("div", {}, verdict),
      el("p", {}, t.cause_summary),
      el("div", { class: "muted" }, "Services: " + t.services.join(", ") + " · Alerts: " + t.alerts.length + " · Started " + t.start_time),
      el("h3", {}, "Quoted evidence"), el("pre", {}, t.evidence.map((e) => e.file + ": " + e.line).join("\n")),
      el("h3", {}, "Next steps"), el("ul", {}, t.next_steps.map((s) => el("li", {}, s))));
  }

  async function evaluation() {
    setNav("evaluation");
    const ev = await getJSON("data/eval.json");
    const t = ev.test, a = t.agent.overall, b = t.baseline.overall, d = ev.dev.agent.overall;
    const rows = [
      ["Cause accuracy (headline)", R.pct(a.cause_accuracy), R.pct(b.cause_accuracy)],
      ["Grouping pairwise F1", a.grouping_f1.toFixed(3), b.grouping_f1.toFixed(3)],
      ["Evidence rate", R.pct(a.evidence_rate), R.pct(b.evidence_rate)],
      ["Severity match", R.pct(a.severity_match), R.pct(b.severity_match)],
      ["Latency per run", a.latency_s.toFixed(1) + " s", b.latency_s < 0.01 ? "under 0.01 s" : b.latency_s.toFixed(2) + " s"],
      ["Cost per run", "$0 (free trial key)", "$0"]];
    app.replaceChildren(el("div", {},
      el("h2", {}, "Held-out scores"),
      el("p", { class: "lede" }, "Scored once on the " + t.incidents.length + " held-out incidents, " + t.runs + " runs each (" + a.runs + " runs), with " + t.model + " on " + t.date + ". The held-out split was not used to tune anything."),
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
            el("td", {}, R.pct(x.cause_accuracy) + " / " + R.pct(y.cause_accuracy)),
            el("td", {}, x.grouping_f1.toFixed(2) + " / " + y.grouping_f1.toFixed(2)),
            el("td", {}, R.pct(x.evidence_rate) + " / " + R.pct(y.evidence_rate)),
            el("td", {}, R.pct(x.severity_match) + " / " + R.pct(y.severity_match)));
        })))),
      el("h2", {}, "Tuning set"),
      el("p", {}, "On the 10 tuning incidents the final prompt scored " + R.pct(d.cause_accuracy) + " cause accuracy and " + R.pct(d.severity_match) + " severity match. Those incidents shaped the prompt, so read the held-out table instead."),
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
