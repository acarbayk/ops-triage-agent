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
    if (step.tool === "submit_ticket") return step.result && step.result.accepted ? "submit_ticket (accepted)" : "submit_ticket (rejected, model retries)";
    return step.tool;
  }

  function pct(x) { return (x * 100).toFixed(1) + "%"; }

  root.Replay = { revealedTickets, matchGroup, stepLabel, pct };
  if (typeof module !== "undefined") module.exports = root.Replay;
})(typeof window !== "undefined" ? window : globalThis);
