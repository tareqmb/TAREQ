"""Report Agent: writes the summary and builds the final report.

The model only rewrites facts it is given. A number check rejects any summary
that contains a number not found in those facts; the run then uses the
rule-based summary and the log records why.
"""
from __future__ import annotations

import json
import re
from datetime import date

from . import methodology as M
from .llm import LLM

SUMMARY_SYSTEM = """You write the executive summary for "Rankings Expert", a multi-agent assistant for university ranking offices.
Use only the facts in the JSON you are given. Do not add numbers, ranks, dates or claims that are not in it.
Do not predict a rank. Plain, direct sentences; no marketing language.
Return JSON with two keys: "en" (English, at most 120 words) and "ar" (Modern Standard Arabic, at most 120 words).
Both say the same thing: what was checked, the main data problems, the approved actions, and what to do first."""

_NUM = re.compile(r"(?<![A-Za-z\-])\d+(?:[.,]\d+)?")
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def facts(university: str, plan: dict, issues, headrooms, approved, risks, elig) -> dict:
    return {
        "university": university,
        "rankings_checked": plan["rankings"],
        "rankings_not_supported_yet": [M.PLANNED[r] for r in plan["unsupported"]],
        "data_issues": {
            "critical": sum(1 for i in issues if i.severity == "critical"),
            "warning": sum(1 for i in issues if i.severity == "warning"),
            "examples": [f"{i.row_id}: {i.message}" for i in issues[:4]],
        },
        "approved_actions": [
            {"id": r["id"], "type": r["type"], "ranking": r["ranking"], "unit": r["unit"], "action": r["action"],
             "cost": r["cost"], "points_available": r["points_available"]}
            for r in approved
        ],
        "top_risks": [f"{r['level']}: {r['risk']}" for r in risks[:3]],
        "the_eligibility": elig,
    }


def _numbers_in(obj) -> set[str]:
    text = json.dumps(obj, ensure_ascii=False)
    return {_norm(n) for n in _NUM.findall(text)}


def _norm(n: str) -> str:
    n = n.replace(",", "")
    try:
        f = float(n)
    except ValueError:
        return n
    return f"{f:g}"


def check_numbers(text: str, allowed: set[str]) -> list[str]:
    """Numbers in text that are not in the facts. Small counting words 1-10 are allowed."""
    found = {_norm(n) for n in _NUM.findall(text.translate(_AR_DIGITS))}
    small = {str(i) for i in range(0, 11)}
    return sorted(n for n in found if n not in allowed and n not in small)


def rule_summary(f: dict) -> dict:
    rk = " and ".join(f["rankings_checked"]) or "no ranking"
    di = f["data_issues"]
    acts = f["approved_actions"]
    if acts:
        a = acts[0]
        first = f"{a['unit']} ({a['ranking']}): {a['action'].rstrip('.')}"
        first_ar = (f"تصحيح البيان {a['unit']} في بيانات {a['ranking']}" if a["type"] == "Data fix"
                    else f"العمل على مؤشر {a['unit']} في {a['ranking']}")
    else:
        first, first_ar = "no action was approved", "لم يُعتمد أي إجراء"
    en = (f"{f['university']} was checked against {rk}. The data check found {di['critical']} critical and "
          f"{di['warning']} warning issues. {len(acts)} actions were approved. First step: {first}.")
    rk_ar = " و".join(f["rankings_checked"]) or "لا تصنيف"
    ar = (f"فُحصت بيانات {f['university']} وفق تصنيف {rk_ar}. عدد المشكلات الحرجة في البيانات: {di['critical']}، "
          f"وعدد التنبيهات: {di['warning']}. عدد الإجراءات المعتمدة: {len(acts)}. والخطوة الأولى: {first_ar}.")
    return {"en": en, "ar": ar}


def summarise(f: dict, llm: LLM) -> tuple[dict, str, str]:
    """Return (summary, method, note)."""
    if not llm.available:
        return rule_summary(f), "rules", "No API key; rule-based summary."
    out = llm.generate_json(json.dumps(f, ensure_ascii=False), SUMMARY_SYSTEM)
    if not isinstance(out, dict) or not out.get("en") or not out.get("ar"):
        return rule_summary(f), "rules", "Model gave no valid answer; rule-based summary."
    allowed = _numbers_in(f)
    bad = check_numbers(out["en"] + " " + out["ar"], allowed)
    if bad:
        return rule_summary(f), "rules", f"Number check rejected the model summary (unsupported numbers: {', '.join(bad[:5])})."
    return {"en": out["en"].strip(), "ar": out["ar"].strip()}, "llm", "Model summary passed the number check."


def markdown(f: dict, summary: dict, issues, headrooms, derived, approved, rejected, risks, log_entries, plan) -> str:
    L = []
    L.append(f"# Rankings Expert report: {f['university']}")
    L.append(f"Date: {date.today().isoformat()}  \nRankings: {', '.join(plan['rankings'])}  \nGoal: {plan['understood_goal']}")
    L.append("> Demo data. All figures for the demo university are fictional. Scores are not rank predictions.")
    L.append("## Summary\n" + summary["en"])
    L.append('<div dir="rtl">\n\n## الملخص\n' + summary["ar"] + "\n\n</div>")
    L.append("## Approved actions")
    if approved:
        L.append("| ID | Type | Ranking | Unit | Action | Cost | Overall points available |\n|---|---|---|---|---|---|---|")
        for r in approved:
            pa = "" if r["points_available"] is None else f"{r['points_available']:g}"
            L.append(f"| {r['id']} | {r['type']} | {r['ranking']} | {r['unit']} | {r['action']} | {r['cost']} | {pa} |")
    else:
        L.append("None.")
    if rejected:
        L.append("Not approved by the reviewer: " + ", ".join(r["id"] for r in rejected) + ".")
    L.append("## Data quality findings")
    for i in issues:
        L.append(f"- **{i.severity.upper()} {i.rule}** {i.row_id}: {i.message} Fix: {i.fix}")
    L.append("## Risks")
    for r in risks:
        L.append(f"- **{r['level']}**: {r['risk']}. {r['why']} Action: {r['action']}")
    L.append("## Score headroom")
    for rk, rows in headrooms.items():
        L.append(f"### {rk} ({M.SOURCES[rk]['edition']})")
        L.append("| Code | Unit | Weight % | Published score | Overall points available |\n|---|---|---|---|---|")
        for h in rows:
            s = "" if h["score"] is None else f"{h['score']:g}"
            pa = "" if h["points_available"] is None else f"{h['points_available']:g}"
            L.append(f"| {h['code']} | {h['name']} | {h['weight_pct']:g} | {s} | {pa} |")
        L.append(f"Source: {M.SOURCES[rk]['source']}. {M.SOURCES[rk]['score_note']}")
    L.append("## Derived ratios")
    for d in derived:
        val = "missing" if d.value is None else f"{d.value:,.3f}".rstrip("0").rstrip(".")
        L.append(f"- {d.ranking} {d.indicator} {d.name}: {val} ({d.formula}). {d.note}")
    if plan["unsupported"]:
        L.append("## Not covered in this prototype")
        L.append(", ".join(M.PLANNED[r] for r in plan["unsupported"]) + " are planned and not built yet.")
    L.append("## Execution log")
    L.append("| # | Agent | Action | Detail | Status | ms |\n|---|---|---|---|---|---|")
    for e in log_entries:
        L.append(f"| {e['step']} | {e['agent']} | {e['action']} | {str(e['detail']).replace('|', '/')} | {e['status']} | {e['ms']} |")
    return "\n\n".join(L)
