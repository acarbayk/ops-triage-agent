/* Pure replay logic, shared by the page and its node test. */
(function (root) {
  // A ticket becomes visible at the accepted submit_ticket step that names its number.
  function revealedTickets(run, shown) {
    const out = [];
    for (const step of run.trace.slice(0, shown)) {
      if (step.tool === "submit_ticket" && step.result && step.result.accepted) {
        const t = run.tickets[step.result.ticket_number - 1];
        if (t) out.push(t);
      }
    }
    return out;
  }

  // The answer-key group a ticket belongs to is the one sharing most of its alerts.
  function matchGroup(ticket, groups) {
    let best = null, bestN = 0;
    for (const g of groups) {
      const n = g.alerts.filter((a) => ticket.alerts.includes(a)).length;
      if (n > bestN) { best = g; bestN = n; }
    }
    return best;
  }

  function stepLabel(step) {
    if (step.tool === "submit_ticket") return step.result && step.result.accepted ? "submit_ticket (accepted)" : "submit_ticket (rejected)";
    return step.tool;
  }

  function pct(x) { return (x * 100).toFixed(1) + "%"; }
  const words = (c) => String(c).replace(/_/g, " ");
  const hhmm = (iso) => String(iso).slice(11, 16);
  function short(s, n) { s = String(s); return s.length > n ? s.slice(0, n - 1) + "…" : s; }

  // inv = investigation call, ok = accepted ticket, warn = rejected submit or tool error.
  function stepKind(step) {
    const r = step.result || {};
    if (step.tool === "submit_ticket") return r.accepted ? "ok" : "warn";
    return r.error ? "warn" : "inv";
  }

  const isRatio = (m) => /_ratio$/.test(m);
  function fmtVal(metric, v) {
    if (isRatio(metric)) {
      const p = v * 100;
      return (p > 0 && p < 1 ? p.toFixed(1) : Math.round(p)) + "%";
    }
    return Math.abs(v) >= 100 ? String(Math.round(v)) : String(+v.toFixed(2));
  }
  const metricName = (m) => m.replace(/^node_/, "").replace(/_ratio$/, "").replace(/_/g, " ");

  function stepTitle(step) {
    const a = step.args || {};
    switch (step.tool) {
      case "search_logs": return "Searched the logs";
      case "get_metric": return "Read the " + (a.name || "") + " metric" + (a.instance ? " on " + a.instance : "");
      case "recent_changes": return "Checked recent changes" + (a.service ? " to " + a.service : "");
      case "read_runbook": return "Opened the " + (a.topic || "") + " runbook";
      case "submit_ticket": return "Submitted a ticket";
      default: return step.tool;
    }
  }

  // One line saying what a step returned; tone is "warn", "ok" or "" for the page to color it.
  function stepResult(step) {
    const r = step.result || {};
    if (step.tool === "submit_ticket") {
      return r.accepted ? { text: "Accepted as ticket " + r.ticket_number, tone: "ok" }
        : { text: "Rejected: " + (r.errors || []).join("; "), tone: "warn" };
    }
    if (r.error) return { text: "The tool said: " + r.error, tone: "warn" };
    if (step.tool === "search_logs") {
      const files = [];
      for (const m of r.matches || []) {
        const f = m.file.replace("logs/", "");
        if (!files.includes(f)) files.push(f);
      }
      const n = r.total_matches != null ? r.total_matches : (r.matches || []).length;
      return { text: n ? n + (n === 1 ? " matching line" : " matching lines") + " in " + files.join(", ") : "No matching lines", tone: "" };
    }
    if (step.tool === "get_metric") {
      const se = (r.series || [])[0];
      if (!se) return { text: "No data", tone: "" };
      const first = se.points[0][1], up = se.max - first > first - se.min;
      return { text: metricName(se.metric) + (up ? " rose from " : " fell from ") + fmtVal(se.metric, first) + " to " + fmtVal(se.metric, up ? se.max : se.min), tone: "" };
    }
    if (step.tool === "recent_changes") {
      const c = r.changes || [];
      return { text: c.length ? c.length + " change" + (c.length > 1 ? "s" : "") + ", the latest: " + short(c[c.length - 1].description, 60) : "No changes in the window", tone: "" };
    }
    if (step.tool === "read_runbook") return { text: String(r.text || "").split("\n")[0], tone: "" };
    return { text: "", tone: "" };
  }

  function keyLines(groups) {
    const out = [];
    for (const g of groups) for (const e of g.evidence) out.push(e.line);
    return out;
  }

  // Compares one ticket with the answer key. Each row is {name, mark: match|partial|miss, text}.
  function checkTicket(ticket, groups, unrelated) {
    const g = matchGroup(ticket, groups);
    if (!g) return [{ name: "Answer key", mark: "miss", text: "matches no fault in the key" }];
    const cov = g.alerts.filter((a) => ticket.alerts.includes(a)).length;
    const extra = ticket.alerts.filter((a) => !g.alerts.includes(a)).length;
    const un = ticket.alerts.filter((a) => unrelated.includes(a)).length;
    const kl = g.evidence.map((e) => e.line);
    const quoted = ticket.evidence.filter((e) => kl.includes(e.line)).length;
    return [
      ticket.cause === g.cause ? { name: "Cause", mark: "match", text: words(ticket.cause) + ", as in the key" }
        : { name: "Cause", mark: "miss", text: words(ticket.cause) + "; the key says " + words(g.cause) },
      ticket.severity === g.severity ? { name: "Severity", mark: "match", text: ticket.severity + ", as in the key" }
        : { name: "Severity", mark: "partial", text: ticket.severity + "; the key says " + g.severity },
      cov === g.alerts.length && !extra ? { name: "Alerts", mark: "match", text: "all " + cov + " alerts of the fault, nothing extra" }
        : { name: "Alerts", mark: "partial", text: cov + " of " + g.alerts.length + " alerts of the fault" + (extra ? ", " + extra + " extra" : "") },
      !un ? { name: "Unrelated alerts", mark: "match", text: "all " + unrelated.length + " left out" }
        : { name: "Unrelated alerts", mark: "miss", text: un + " put on this ticket" },
      quoted ? { name: "Evidence", mark: quoted === kl.length ? "match" : "partial", text: "quotes " + quoted + " of the " + kl.length + " answer-key log lines" }
        : { name: "Evidence", mark: "miss", text: "quotes none of the " + kl.length + " answer-key log lines" },
    ];
  }

  root.Replay = { revealedTickets, matchGroup, stepLabel, pct, words, hhmm, short, stepKind, isRatio, fmtVal, metricName, stepTitle, stepResult, keyLines, checkTicket };
  if (typeof module !== "undefined") module.exports = root.Replay;
})(typeof window !== "undefined" ? window : globalThis);
