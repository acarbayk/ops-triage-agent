# Writing the rule baseline and the scorer (round 3)

Open this folder in VS Code (File > Open Folder, the folder that holds `README.md`). You will edit two files:
`triage/baseline.py` (about 3.5 hours) and `triage/scoring.py` (about 3 hours). Each function there is a stub:
it has its name, its inputs, the shape of what it returns and a docstring saying what it should do. Replace
the body, one function at a time, in the order below. Run the pytest line after each one.

Everything outside these two files is finished and must not change. Two numbers must stay true when you are
done: the baseline scores 41.2% cause accuracy on the test split, and re-scoring the saved agent runs gives
94.1%. The guard tests check both.

Run all tests any time with `python -m pytest -q`. Twelve fail on purpose until you finish.

## Part 1: the baseline (`triage/baseline.py`)

`WINDOW`, `KEYWORDS`, `DEFAULT_CAUSE` and `SEVERITY` are given. Use them; do not edit them.

1. **`group_alerts`**. Sort the alerts by `startsAt`. Put them in one dict keyed by the alert's `labels["service"]`. Within a service, start a new group when the next alert starts more than `WINDOW` after the previous alert in the group. Use `parse_time` from `triage.incident` to turn the text into a time.

        python -m pytest -q -k "baseline_groups or baseline_splits"

2. **`_alert_text`**. One line: the alert name and the `summary` annotation, joined by a space, in lower case. Some alerts have no summary; the answer must not crash.
3. **`_log_lines_near`**. Collect the `HH:MM` of every minute from `start` to `end`. Read each file in `LOG_FILES` through `incident.log_lines`. Keep a line when the first `HH:MM:SS` in it (a regular expression helps) has a minute in your set.
4. **`classify`**. For each cause and pattern in `KEYWORDS`: add 3 for every alert whose text matches, add 1 for every nearby log line (window: first alert start to start plus `WINDOW`) that matches, and remember the first matching log line per cause. The winner is the highest vote; a tie goes to the cause listed first; no votes at all means `DEFAULT_CAUSE`. Evidence is that cause's first matching line, or an empty list.
5. **`run_baseline`**. For each group, build one ticket dict with the keys of `triage.ticket.Ticket` (`title`, `severity`, `services`, `start_time`, `alerts`, `cause`, `cause_summary`, `confidence`, `evidence`, `next_steps`). The severity is the smallest `SEVERITY` value among the group's alerts (P1 sorts before P2); an unknown severity counts as P3. Finish by returning the run record shown in the docstring.

        python -m pytest -q tests/test_triage.py -k baseline
        python -m triage baseline dev-01

    Two more baseline tests, in `tests/test_guard_saved_runs.py`, score the baseline's tickets, so they pass
    only once Part 2 is done.

Try it on your own incidents too: `python -m triage baseline work-01` prints the tickets. Compare its cause
with the one in your `truth.json`. Where the rules guess wrong, ask why.

## Part 2: the scorer (`triage/scoring.py`)

Start with cause accuracy because it is the headline number.

1. **`match_tickets`**. Make every (true group, ticket) pair with the number of alerts they share. Sort so the biggest overlap comes first. Walk the list; give a group its ticket when both are still free and the overlap is above zero.

        python -m pytest -q -k swapped_order

2. **`score_run`, part A: cause accuracy.** Get `incident.truth()["groups"]`, match, and count the groups whose matched ticket has the true `cause`. A group without a ticket counts as wrong. Fill the other keys with the stub's zeros for now.

        python -m pytest -q -k no_tickets

3. **`_pairs` and `pairwise_f1`**. All pairs of fingerprints inside each group (`itertools.combinations`), as a set. Precision is hits over predicted pairs, recall is hits over true pairs, F1 combines them. Handle the empty cases from the docstring.

        python -m pytest -q -k splitting_a_group

4. **`score_run`, part B.** Add severity match, evidence rate (a true evidence line counts when the ticket quotes the same file and line), grouping F1, and the fabricated-line count using `log_lines_of`.

        python -m pytest -q -k "perfect_tickets or invented_evidence or wrong_cause or unrelated_alert"

    The last two need part B: one checks severity and grouping, the other the grouping F1 that `score_run`
    now reports.

5. **`log_lines_of`**: write it when part B asks for it.
6. **`per_incident`** and **`overall`**. The first is a mean per key. The second weights by group counts: add up correct groups over all runs, then divide by total groups (not the mean of the percentages). `cause_accuracy_per_run` needs the runs grouped by `run_index`.

        python -m pytest -q tests/test_guard_saved_runs.py

## Finish

    python -m pytest -q

All tests must pass. Then commit in VS Code (Source Control panel, write a message such as
`feat: write the rule baseline and the scorer`, press Commit). Do not push.
