"""Runs the agents in order. The run stops at the human approval step;
finalise() continues only with the actions a person approved."""
from __future__ import annotations

from . import methodology as M
from . import planner, quality, rankings, report, risk
from .llm import LLM
from .loader import load_workbook
from .log import RunLog


def analyse(goal: str, source, llm: LLM) -> dict:
    log = RunLog()

    with log.step("Main Agent", "Plan the task") as h:
        plan, method = planner.plan(goal, llm)
        h["detail"] = (f"Rankings: {', '.join(plan['rankings']) or 'none'}; max cost: {plan['max_cost']}; "
                       f"method: {'Gemini' if method == 'llm' else 'rules (no model)'}")
    if plan["unsupported"]:
        log.add("Main Agent", "Scope check",
                f"Not supported yet: {', '.join(M.PLANNED[r] for r in plan['unsupported'])}. These are left out and reported.",
                "declined")

    with log.step("Data Tool", "Read data template") as h:
        data = load_workbook(source)
        h["detail"] = f"{data.name}: {len(data.raw)} raw rows, {sum(1 for p in data.published if p.score is not None)} published scores"

    with log.step("Data Quality Agent", "Check raw data") as h:
        issues = [i for i in quality.check(data) if i.ranking in plan["rankings"] + ["مشترك"]]
        crit = sum(1 for i in issues if i.severity == "critical")
        h["detail"] = f"{crit} critical, {len(issues) - crit} warning"
        h["status"] = "attention" if crit else "ok"

    headrooms, derived = {}, []
    for rk in plan["rankings"]:
        with log.step(f"{rk} Agent", "Derive ratios and score headroom") as h:
            d = rankings.derive(data, rk)
            hr = rankings.headroom(data, rk)
            derived += d
            headrooms[rk] = hr
            scored = [x for x in hr if x["score"] is not None]
            h["detail"] = (f"{sum(1 for x in d if x.value is not None)}/{len(d)} ratios derived; "
                           f"{len(scored)}/{len(hr)} published scores; method: {M.SOURCES[rk]['edition']}")

    elig = None
    if "THE" in plan["rankings"]:
        with log.step("THE Agent", "Check THE eligibility") as h:
            elig = rankings.eligibility(data)
            h["detail"] = f"Publications (5 years): {elig['publications_5y']}; threshold > {elig['threshold']}; eligible: {elig['eligible']}"

    with log.step("Main Agent", "Rank opportunities") as h:
        recs = planner.prioritise(headrooms, issues, plan["max_cost"])
        h["detail"] = f"{len(recs)} candidate actions ({sum(1 for r in recs if r['type'] == 'Data fix')} data fixes)"

    with log.step("Risk Agent", "Assess risks") as h:
        risks = risk.assess(data, issues, plan["rankings"], elig)
        h["detail"] = f"{len(risks)} risks ({sum(1 for r in risks if r['level'] == 'High')} high)"

    log.add("Main Agent", "Wait for human approval", "Stopped. A person must approve actions before the report is written.", "waiting")
    import time as _t
    log.analysis_done = _t.perf_counter()
    return {"goal": goal, "plan": plan, "data": data, "issues": issues, "headrooms": headrooms,
            "derived": derived, "recs": recs, "risks": risks, "elig": elig, "log": log}


def finalise(state: dict, approved_ids: list[str], llm: LLM, reviewer_role: str = "") -> dict:
    log: RunLog = state["log"]
    approved = [r for r in state["recs"] if r["id"] in approved_ids]
    rejected = [r for r in state["recs"] if r["id"] not in approved_ids]
    review_s = None
    if getattr(log, "analysis_done", None) is not None:
        import time as _t
        review_s = round(_t.perf_counter() - log.analysis_done, 1)
    log.add("Human reviewer", "Approve actions",
            f"{reviewer_role or 'Reviewer'} approved {len(approved)} of {len(state['recs'])}: {', '.join(approved_ids) or 'none'}",
            "approved" if approved else "none approved")

    f = report.facts(state["data"].name, state["plan"], state["issues"], state["headrooms"], approved, state["risks"], state["elig"])
    with log.step("Report Agent", "Write bilingual summary") as h:
        summary, method, note = report.summarise(f, llm)
        h["detail"] = note
        h["status"] = "ok" if method == "llm" else "fallback"
    with log.step("Report Agent", "Build report") as h:
        md = report.markdown(f, summary, state["issues"], state["headrooms"], state["derived"],
                             approved, rejected, state["risks"], log.entries, state["plan"])
        h["detail"] = f"{len(md):,} characters"
    md = report.markdown(f, summary, state["issues"], state["headrooms"], state["derived"],
                         approved, rejected, state["risks"], log.entries, state["plan"])
    return {"summary": summary, "markdown": md, "approved": approved, "rejected": rejected,
            "tokens_in": llm.input_tokens, "tokens_out": llm.output_tokens,
            "cost_usd": llm.cost_usd, "llm_calls": llm.calls, "model": llm.last_model,
            "total_ms": log.total_ms,
            "agent_ms": round(sum(e.get("ms", 0) or 0 for e in log.entries), 1),
            "review_s": review_s}
