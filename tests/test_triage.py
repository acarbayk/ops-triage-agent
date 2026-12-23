"""Intent source: the agent-and-eval brief (four tools over incident files, Pydantic ticket,
8 tool calls per run, scores: cause accuracy, pairwise grouping F1, evidence rate, severity
match, rule baseline). Fixtures are the committed dev incidents."""

import json
import re
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from triage.agent import MAX_TOOL_CALLS, Settings, run_agent
from triage.baseline import group_alerts, run_baseline
from triage.incident import list_incidents, load_incident
from triage.scoring import match_tickets, pairwise_f1, score_run
from triage.ticket import CAUSES, Ticket
from triage.tools import Toolbox

DEV = list_incidents("dev")


def ticket_for(group, **over):
    t = {
        "title": "Checkout failing", "severity": group["severity"], "services": ["shop-api"],
        "start_time": "2026-11-04T03:12:00Z", "alerts": group["alerts"], "cause": group["cause"],
        "cause_summary": "Because.", "confidence": 0.9, "evidence": group["evidence"],
        "next_steps": ["Look"],
    }
    t.update(over)
    return t


def run_of(tickets):
    return {"tickets": tickets, "latency_s": 1.0, "cost_usd": 0.0, "tokens_in": 0,
            "tokens_out": 0, "tool_calls": 0, "error": None}


# --- tools on real incident files -------------------------------------------------

def test_search_logs_finds_every_answer_key_evidence_line_verbatim():
    for inc in DEV:
        box = Toolbox(inc)
        for g in inc.truth()["groups"]:
            for ev in g["evidence"]:
                hits = box.search_logs(re.escape(ev["line"]))["matches"]
                assert {"file": ev["file"], "line": ev["line"]} in hits, (inc.id, ev["line"])


def test_search_logs_filters_by_file_and_reports_total():
    box = Toolbox(load_incident("dev", "dev-01"))
    out = box.search_logs("No space left on device", file="postgresql")
    assert out["total_matches"] == len(out["matches"]) >= 2
    assert {m["file"] for m in out["matches"]} == {"logs/postgresql.log"}


def test_search_logs_caps_matches_but_counts_all():
    box = Toolbox(load_incident("dev", "dev-01"))
    out = box.search_logs("HTTP")
    assert len(out["matches"]) == 25 and out["total_matches"] > 25


def test_get_metric_shows_the_disk_filling_in_dev_01():
    out = Toolbox(load_incident("dev", "dev-01")).get_metric("filesystem_avail", instance="db-1")
    series = out["series"][0]
    assert series["metric"] == "node_filesystem_avail_ratio"
    assert series["max"] > 0.15 and series["min"] < 0.05
    assert len(series["points"]) <= 30


def test_get_metric_without_a_name_lists_metrics_and_unknown_name_errors():
    box = Toolbox(load_incident("dev", "dev-01"))
    assert any(m.startswith("node_filesystem_avail_ratio") for m in box.get_metric()["available"])
    assert "error" in box.get_metric("no_such_metric")


def test_recent_changes_filters_by_service():
    box = Toolbox(load_incident("dev", "dev-01"))
    assert [c["service"] for c in box.recent_changes()["changes"]] == ["docs-site", "prometheus"]
    assert [c["description"] for c in box.recent_changes("prometheus")["changes"]] == ["Add scrape job for staging-1"]


def test_read_runbook_lists_topics_and_reads_one():
    box = Toolbox(DEV[0])
    topics = box.read_runbook()["topics"]
    assert len(topics) == 12 and "filesystem-space" in topics
    assert "No space left on device" in box.read_runbook("filesystem-space")["text"]
    assert box.read_runbook("nonsense")["error"]


def test_unknown_tool_and_bad_arguments_return_errors():
    box = Toolbox(DEV[0])
    assert "error" in box.call("drop_tables", {})
    assert "error" in box.call("search_logs", {"nope": 1})


# --- ticket -------------------------------------------------------------------------

def test_ticket_accepts_the_documented_shape_and_rejects_bad_values():
    g = DEV[0].truth()["groups"][0]
    assert Ticket.model_validate(ticket_for(g)).cause == "disk_full"
    for bad in ({"severity": "P0"}, {"cause": "gremlins"}, {"title": "x" * 81},
                {"confidence": 1.5}, {"evidence": []}, {"next_steps": ["a"] * 6}):
        with pytest.raises(ValidationError):
            Ticket.model_validate(ticket_for(g, **bad))
    assert len(CAUSES) == 12


# --- scorer ----------------------------------------------------------------------

def test_perfect_tickets_score_one_everywhere():
    inc = load_incident("dev", "dev-08")  # two faults
    s = score_run(inc, run_of([ticket_for(g) for g in inc.truth()["groups"]]))
    assert (s["cause_accuracy"], s["grouping_f1"], s["evidence_rate"], s["severity_match"]) == (1, 1, 1, 1)
    assert s["fabricated_lines"] == 0


def test_wrong_cause_and_severity_cost_that_group_only():
    inc = load_incident("dev", "dev-08")
    g1, g2 = inc.truth()["groups"]
    s = score_run(inc, run_of([ticket_for(g1, cause="cache_down", severity="P4"), ticket_for(g2)]))
    assert s["cause_accuracy"] == 0.5 and s["severity_match"] == 0.5 and s["grouping_f1"] == 1


def test_tickets_given_in_swapped_order_still_match_their_groups():
    inc = load_incident("dev", "dev-08")
    groups = inc.truth()["groups"]
    assert match_tickets(groups, [ticket_for(groups[1]), ticket_for(groups[0])]) == {0: 1, 1: 0}


def test_pulling_an_unrelated_alert_into_a_ticket_lowers_pairwise_f1():
    inc = load_incident("dev", "dev-01")
    g = inc.truth()["groups"][0]  # 3 alerts, 3 true pairs
    noisy = ticket_for(g, alerts=g["alerts"] + [inc.truth()["unrelated_alerts"][0]])  # 6 predicted pairs
    s = score_run(inc, run_of([noisy]))
    assert s["grouping_f1"] == pytest.approx(2 / 3)  # precision 3/6, recall 3/3
    assert s["cause_accuracy"] == 1


def test_splitting_a_group_lowers_recall():
    assert pairwise_f1([["a", "b", "c"]], [["a", "b"], ["c"]]) == pytest.approx(0.5)  # P 1, R 1/3
    assert pairwise_f1([["a", "b", "c"]], [["a"], ["b"], ["c"]]) == 0.0


def test_invented_evidence_line_is_counted_and_earns_no_evidence_credit():
    inc = load_incident("dev", "dev-01")
    g = inc.truth()["groups"][0]
    fake = ticket_for(g, evidence=[{"file": "logs/postgresql.log", "line": "PANIC: the disk is sad"}])
    s = score_run(inc, run_of([fake]))
    assert s["fabricated_lines"] == 1 and s["evidence_rate"] == 0


def test_no_tickets_scores_zero_and_missing_group_is_wrong():
    s = score_run(DEV[0], run_of([]))
    assert (s["cause_accuracy"], s["evidence_rate"], s["severity_match"], s["grouping_f1"]) == (0, 0, 0, 0)


# --- rule baseline ---------------------------------------------------------------------

def test_baseline_groups_same_service_within_ten_minutes_only():
    inc = load_incident("dev", "dev-01")
    groups = group_alerts(inc.alerts)
    names = sorted(sorted(a["labels"]["alertname"] for a in g) for g in groups)
    # DiskSpaceCritical 03:12 and PostgresWriteErrors 03:15 share the postgres service.
    assert ["DiskSpaceCritical", "PostgresWriteErrors"] in names
    assert all(len({a["labels"]["service"] for a in g}) == 1 for g in groups)


def test_baseline_splits_a_service_after_a_ten_minute_gap():
    a = {"labels": {"service": "x"}, "startsAt": "2026-11-04T03:00:00Z", "fingerprint": "1"}
    b = {"labels": {"service": "x"}, "startsAt": "2026-11-04T03:10:00Z", "fingerprint": "2"}
    c = {"labels": {"service": "x"}, "startsAt": "2026-11-04T03:20:01Z", "fingerprint": "3"}
    assert [[x["fingerprint"] for x in g] for g in group_alerts([a, b, c])] == [["1", "2"], ["3"]]


def test_baseline_names_disk_full_for_dev_01_and_outputs_valid_tickets():
    inc = load_incident("dev", "dev-01")
    run = run_baseline(inc)
    assert "disk_full" in {t["cause"] for t in run["tickets"]}
    for t in run["tickets"]:
        Ticket.model_validate(t)


# --- agent loop with a scripted model (the loop's own budget and validation rules) ---

def call(i, name, args):
    return SimpleNamespace(id=f"c{i}", function=SimpleNamespace(name=name, arguments=json.dumps(args)))


class Scripted:
    """Replays model turns; the tests assert on what the agent loop did with them."""

    def __init__(self, turns):
        self.turns = iter(turns)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **_):
        calls = next(self.turns)
        msg = SimpleNamespace(content="", tool_calls=calls or None)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)],
                               usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5))


def test_agent_never_executes_more_than_eight_tool_calls():
    inc = load_incident("dev", "dev-01")
    g = inc.truth()["groups"][0]
    searches = [[call(i, "search_logs", {"query": "ERROR"})] for i in range(9)]
    rec = run_agent(inc, Settings(model="x"), client=Scripted(searches + [[call(99, "submit_ticket", ticket_for(g))], []]))
    assert rec["tool_calls"] <= MAX_TOOL_CALLS == 8
    executed = [t for t in rec["trace"] if "error" not in t["result"]]
    assert len(executed) <= 8


def test_agent_keeps_two_calls_for_tickets_and_rejects_invalid_ones():
    inc = load_incident("dev", "dev-01")
    g = inc.truth()["groups"][0]
    turns = [[call(i, "search_logs", {"query": "ERROR"})] for i in range(7)]
    turns += [[call(50, "submit_ticket", ticket_for(g, severity="P0"))],
              [call(51, "submit_ticket", ticket_for(g))], []]
    rec = run_agent(inc, Settings(model="x"), client=Scripted(turns))
    refused = [t for t in rec["trace"] if "investigation budget" in str(t["result"].get("error", ""))]
    assert len(refused) == 1  # the 7th search came after six calls
    assert [t["result"].get("accepted") for t in rec["trace"] if t["tool"] == "submit_ticket"] == [False, True]
    assert len(rec["tickets"]) == 1 and rec["tickets"][0]["severity"] == g["severity"]


def test_ticket_with_unknown_alert_fingerprint_is_rejected():
    inc = load_incident("dev", "dev-01")
    g = inc.truth()["groups"][0]
    rec = run_agent(inc, Settings(model="x"),
                    client=Scripted([[call(1, "submit_ticket", ticket_for(g, alerts=["deadbeef"]))], []]))
    assert rec["tickets"] == [] and rec["trace"][0]["result"]["accepted"] is False


def test_api_failure_is_recorded_as_a_failed_run_not_raised():
    class Broken:
        chat = SimpleNamespace(completions=SimpleNamespace(create=lambda **_: (_ for _ in ()).throw(RuntimeError("503"))))

    rec = run_agent(DEV[0], Settings(model="x"), client=Broken())
    assert rec["tickets"] == [] and "503" in rec["error"]
