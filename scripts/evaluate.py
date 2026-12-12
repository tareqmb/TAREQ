"""Measure the Data Quality Agent on seeded errors.

Method
1. Load the demo file and repair its five planted problems, giving a clean baseline.
2. For each trial, copy the clean data and plant 3 errors of random types on random rows.
3. Run the quality check and compare what it flags with what was planted.

Reported: detection rate per error type, false alarms (flags on rows with no planted error),
and time per check. A fixed seed makes the numbers repeatable.
Run: python -I scripts/evaluate.py [trials]
"""
from __future__ import annotations

import copy
import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from rex import quality  # noqa: E402
from rex.loader import load_workbook  # noqa: E402

SEED = 2027
ERRORS_PER_TRIAL = 3


def clean_baseline():
    d = load_workbook(str(ROOT / "data" / "demo_university.xlsx"))
    d.row("ST-02/THE").value = d.row("ST-02/QS").value
    d.row("SD-05/THE").previous_value = 2950
    d.row("EM-01/QS").reliability = "داخلي معتمد"
    d.row("FN-03/THE").reliability = "داخلي معتمد"
    r = d.row("RP-02/QS")
    r.value, r.start_year, r.end_year, r.reliability = 150, 2026, 2026, "داخلي معتمد"
    assert not quality.check(d), "baseline is not clean"
    return d


def numeric_rows(d, submitted_only=False):
    return [r for r in d.raw if r.ranking in ("QS", "THE") and r.number() is not None and r.row_id != "ID-01"
            and (r.submitted or not submitted_only)]


# Each planter changes one row and returns (row_id, rule that should catch it) or None.
def p_no_reliability(d, rng):
    r = rng.choice(numeric_rows(d)); r.reliability = ""; return r.row_id, "C1"

def p_end_before_start(d, rng):
    r = rng.choice([x for x in numeric_rows(d) if x.start_year and x.end_year])
    r.start_year, r.end_year = r.end_year + 1, r.end_year; return r.row_id, "C2"

def p_jump(d, rng):
    r = rng.choice([x for x in numeric_rows(d) if x.previous_value and abs(x.number()) >= 10])
    r.value = r.number() * rng.choice([1.5, 1.8, 0.5]); return r.row_id, "C5"

def p_missing_submitted(d, rng):
    pool = [x for x in numeric_rows(d, True)]
    if not pool: return None
    r = rng.choice(pool); r.value = None; return r.row_id, "L1"

def p_estimate(d, rng):
    pool = numeric_rows(d, True)
    if not pool: return None
    r = rng.choice(pool); r.reliability = "تقدير"; return r.row_id, "L2"

def p_negative(d, rng):
    r = rng.choice(numeric_rows(d)); r.value = -abs(r.number()) - 1; return r.row_id, "L5"

def p_conflict(d, rng):
    pairs = [(a, b) for a in numeric_rows(d) for b in numeric_rows(d)
             if a.code == b.code and a.row_id < b.row_id and a.start_year == b.start_year and a.end_year == b.end_year]
    if not pairs: return None
    a, b = rng.choice(pairs); b.value = b.number() * 1.07; return b.row_id, "C4"

def p_part_whole(d, rng):
    rk = rng.choice(["QS", "THE"]); r = d.row(f"ST-11/{rk}")
    if d.value(f"ST-02/{rk}") is None: return None
    r.value = d.value(f"ST-02/{rk}") + 5; return r.row_id, "L6"

def p_plausible_typo(d, rng):
    # A wrong but believable figure (+20%, under the 30% change rule) on a row with no twin.
    # No rule is designed to catch this; it measures the limit of rule-based checking.
    codes = {}
    for x in numeric_rows(d):
        codes.setdefault(x.code, []).append(x)
    pool = [x for x in numeric_rows(d) if len(codes[x.code]) == 1 and x.code not in ("ST-11", "ST-02", "ST-01", "ST-03",
            "SD-01", "SD-02", "SD-05", "SD-10", "FN-01", "FN-02", "FN-03")]
    r = rng.choice(pool); r.value = r.number() * 1.2; return r.row_id, "none"

PLANTERS = [p_no_reliability, p_end_before_start, p_jump, p_missing_submitted, p_estimate,
            p_negative, p_conflict, p_part_whole, p_plausible_typo]


def main(trials: int = 200):
    rng = random.Random(SEED)
    base = clean_baseline()
    per_type = {p.__name__[2:]: [0, 0] for p in PLANTERS}  # caught, planted
    false_alarms, total_flags, times = 0, 0, []
    for _ in range(trials):
        d = copy.deepcopy(base)
        planted, used = [], set()
        for p in rng.sample(PLANTERS, ERRORS_PER_TRIAL):
            # avoid two errors on the same row, which would hide one another
            for _try in range(10):
                snap = copy.deepcopy(d)
                got = p(d, rng)
                if got and got[0] not in used:
                    planted.append((p.__name__[2:], *got)); used.add(got[0]); break
                d = snap
        t = time.perf_counter()
        issues = quality.check(d)
        times.append((time.perf_counter() - t) * 1000)
        flagged = {(i.row_id, i.rule) for i in issues}
        flagged_rows = {i.row_id for i in issues}
        for name, row_id, rule in planted:
            per_type[name][1] += 1
            # caught = the planted row is flagged by any rule (the person is sent to the right row)
            if row_id in flagged_rows:
                per_type[name][0] += 1
        # rows flagged that had nothing planted and are not the partner of a planted conflict or pair
        partners = set()
        for name, row_id, rule in planted:
            code = row_id.split("/")[0]
            partners |= {r.row_id for r in d.raw if r.code == code}
            if rule == "L6":
                partners.add(row_id.replace("ST-11", "ST-02"))
        for rid in flagged_rows:
            total_flags += 1
            if rid not in used and rid not in partners:
                false_alarms += 1
    covered = {k: v for k, v in per_type.items() if k != "plausible_typo"}
    caught = sum(c for c, _ in covered.values()); planted_n = sum(n for _, n in covered.values())
    out = {
        "trials": trials, "errors_per_trial": ERRORS_PER_TRIAL, "seed": SEED,
        "detection_rate_rule_covered_errors": round(caught / planted_n, 3),
        "note": "plausible_typo is outside rule coverage on purpose: it shows what a person must still check.",
        "per_type": {k: {"caught": c, "planted": n, "rate": round(c / n, 3) if n else None} for k, (c, n) in per_type.items()},
        "flagged_rows": total_flags, "false_alarms": false_alarms,
        "false_alarm_share": round(false_alarms / total_flags, 3) if total_flags else 0,
        "check_ms_avg": round(sum(times) / len(times), 2),
    }
    print(json.dumps(out, indent=2))
    (ROOT / "data" / "evaluation.json").write_text(json.dumps(out, indent=2))
    return out


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 200)
