// Replay logic against a real recorded run: a ticket appears only at its accepted submit step.
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const R = require("../site/replay.js");
const d = JSON.parse(fs.readFileSync(path.join(__dirname, "../site/data/test-01.json"), "utf8"));
const run = d.runs[0];
// test-01 run 1: 3 investigation calls, a rejected submit, then the accepted submit.
assert.strictEqual(run.trace.length, 5);
assert.strictEqual(R.revealedTickets(run, 4).length, 0);
assert.strictEqual(R.revealedTickets(run, 5).length, 1);
assert.strictEqual(R.stepLabel(run.trace[3]), "submit_ticket (rejected)");
assert.strictEqual(R.stepLabel(run.trace[4]), "submit_ticket (accepted)");
const g = R.matchGroup(run.tickets[0], d.groups);
assert.strictEqual(g.cause, "memory_exhaustion");
assert.strictEqual(R.matchGroup({ alerts: ["nope"] }, d.groups), null);
assert.strictEqual(R.pct(0.941176), "94.1%");

// Step titles and one-line results as the step list shows them (test-01 run 1, recorded).
assert.deepStrictEqual(run.trace.map(R.stepTitle), ["Searched the logs", "Read the memory metric on worker-1", "Checked recent changes to report-worker", "Submitted a ticket", "Submitted a ticket"]);
assert.strictEqual(R.stepResult(run.trace[1]).text, "memory available fell from 55% to 2%");
assert.strictEqual(R.stepResult(run.trace[2]).text, "No changes in the window");
assert.deepStrictEqual(R.stepResult(run.trace[3]), { text: "Rejected: next_steps: Input should be a valid list", tone: "warn" });
assert.deepStrictEqual(R.stepResult(run.trace[4]), { text: "Accepted as ticket 1", tone: "ok" });
assert.match(R.stepResult(run.trace[0]).text, /^\d+ matching lines? in systemd\.log/);
assert.deepStrictEqual(run.trace.map(R.stepKind), ["inv", "inv", "inv", "warn", "ok"]);

// A tool error is a warn step, whatever the tool: test-06 run 1 opens a runbook that does not exist.
const d6 = JSON.parse(fs.readFileSync(path.join(__dirname, "../site/data/test-06.json"), "utf8"));
const err = d6.runs[0].trace.find((s) => s.result && s.result.error && s.result.topics);
assert.strictEqual(R.stepKind(err), "warn");
assert.strictEqual(R.stepResult(err).text, "The tool said: no runbook database");

// Answer-key check: test-06 run 1 says cpu saturation where the key says scheduled job overload.
const rows = R.checkTicket(d6.runs[0].tickets[0], d6.groups, d6.unrelated);
assert.deepStrictEqual(rows.map((r) => [r.name, r.mark]), [["Cause", "miss"], ["Severity", "partial"], ["Alerts", "match"], ["Unrelated alerts", "match"], ["Evidence", "miss"]]);
assert.strictEqual(rows[0].text, "cpu saturation; the key says scheduled job overload");
// test-01 run 1 matches its key on cause and alerts.
const ok = R.checkTicket(run.tickets[0], d.groups, d.unrelated);
assert.strictEqual(ok[0].mark, "match");
assert.strictEqual(ok[2].mark, "match");
assert.deepStrictEqual(R.checkTicket({ alerts: ["nope"], evidence: [] }, d.groups, d.unrelated).map((r) => r.mark), ["miss"]);
assert.strictEqual(R.keyLines(d.groups).length, d.groups.reduce((n, g) => n + g.evidence.length, 0));
console.log("ok");
