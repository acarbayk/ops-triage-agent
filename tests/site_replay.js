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
assert.strictEqual(R.stepLabel(run.trace[3]), "submit_ticket (rejected, model retries)");
assert.strictEqual(R.stepLabel(run.trace[4]), "submit_ticket (accepted)");
const g = R.matchGroup(run.tickets[0], d.groups);
assert.strictEqual(g.cause, "memory_exhaustion");
assert.strictEqual(R.matchGroup({ alerts: ["nope"] }, d.groups), null);
assert.strictEqual(R.pct(0.941176), "94.1%");
console.log("ok");
