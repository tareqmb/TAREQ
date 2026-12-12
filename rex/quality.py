"""Data Quality Agent: checks the raw data before any ranking agent uses it.

Rules C1-C5 are the consistency rules written into template v1.1.
Rules L1-L6 are logical checks added by this agent.
Severity "critical" blocks the indicator it feeds until the data is fixed.
"""
from __future__ import annotations

from dataclasses import dataclass

from .loader import RELIABILITY_EN, UniversityData

CHANGE_LIMIT = 0.30  # template rule: change of more than 30% from the previous cycle


@dataclass
class Issue:
    rule: str
    severity: str  # critical | warning
    row_id: str
    ranking: str
    message: str
    fix: str
    indicators: str = ""

    def as_dict(self):
        return self.__dict__.copy()


def _pairs(data: UniversityData):
    """(part, whole, label) pairs where part must not exceed whole."""
    pairs = []
    for rk in ("QS", "THE"):
        pairs += [
            (f"ST-03/{rk}", f"ST-01/{rk}", "International faculty (headcount) exceeds all faculty (headcount)"),
            (f"ST-11/{rk}", f"ST-02/{rk}", "International faculty (FTE) exceeds all faculty (FTE)"),
            (f"SD-05/{rk}", f"SD-01/{rk}", "International students (headcount) exceed all students (headcount)"),
            (f"SD-10/{rk}", f"SD-02/{rk}", "International students (FTE) exceed all students (FTE)"),
            (f"ST-02/{rk}", f"ST-01/{rk}", "Faculty FTE is larger than faculty headcount"),
            (f"SD-02/{rk}", f"SD-01/{rk}", "Student FTE is larger than student headcount"),
        ]
    pairs += [
        ("FN-03/THE", "FN-02/THE", "Industry research income exceeds total research income"),
        ("FN-02/THE", "FN-01/THE", "Research income exceeds total institutional income"),
    ]
    return pairs


def check(data: UniversityData) -> list[Issue]:
    issues: list[Issue] = []
    rows = [r for r in data.raw if r.ranking in ("QS", "THE", "مشترك")]

    for r in rows:
        v = r.number()
        # C1 value without a reliability level
        if r.has_value and not r.reliability:
            issues.append(Issue("C1", "critical", r.row_id, r.ranking,
                                "Value has no reliability level (Published, Internal approved or Estimate).",
                                "Record where the number came from and set its reliability level.", r.indicators))
        # C2 end year before start year
        if r.start_year and r.end_year and r.end_year < r.start_year:
            issues.append(Issue("C2", "critical", r.row_id, r.ranking,
                                f"End year {r.end_year} is before start year {r.start_year}.",
                                "Correct the period.", r.indicators))
        # C3 approved or frozen without a value
        if r.status in ("معتمد", "مجمّد") and not r.has_value:
            issues.append(Issue("C3", "critical", r.row_id, r.ranking,
                                "Row is marked approved but has no value.",
                                "Enter the value or change the status.", r.indicators))
        # C5 more than 30% change from the previous cycle
        pv = r.previous_value
        try:
            pv = float(pv) if pv not in (None, "") else None
        except (TypeError, ValueError):
            pv = None
        if v is not None and pv and max(abs(v), abs(pv)) >= 10:  # small counts move a lot; skip them
            change = (v - pv) / abs(pv)
            if abs(change) > CHANGE_LIMIT:
                issues.append(Issue("C5", "warning", r.row_id, r.ranking,
                                    f"Value changed {change:+.0%} from the previous cycle ({pv:g} to {v:g}).",
                                    "Confirm the change with the data owner and keep the evidence.", r.indicators))
        # L1 submitted value is missing
        if r.submitted and not r.has_value and r.ranking in ("QS", "THE"):
            issues.append(Issue("L1", "critical", r.row_id, r.ranking,
                                f"Required submission item is empty: {r.item}.",
                                "Collect this value from its approved source.", r.indicators))
        # L2 estimate in a submitted row
        if r.submitted and r.has_value and r.reliability == "تقدير":
            issues.append(Issue("L2", "warning", r.row_id, r.ranking,
                                "An estimate is marked for submission. The template says estimates are not treated as fact.",
                                "Replace it with a published or approved internal figure before submission.", r.indicators))
        # L3 percentage outside 0-100
        if v is not None and "نسبة مئوية" in r.unit and not (0 <= v <= 100):
            issues.append(Issue("L3", "critical", r.row_id, r.ranking,
                                f"Percentage {v:g} is outside 0-100.", "Correct the value.", r.indicators))
        # L4 THE period must end in 2024 where the template says so
        if r.ranking == "THE" and "2024" in r.required_period and r.has_value and r.end_year and r.end_year != 2024:
            issues.append(Issue("L4", "critical", r.row_id, r.ranking,
                                f"THE 2027 asks for a year ending in 2024; this value ends in {r.end_year}.",
                                "Use the figure for the year ending in 2024.", r.indicators))
        # L5 negative number
        if v is not None and v < 0:
            issues.append(Issue("L5", "critical", r.row_id, r.ranking, "Negative value.", "Correct the value.", r.indicators))

    # C4 same item, same period, different values across rankings
    by_key = {}
    for r in rows:
        if r.has_value and r.start_year and r.end_year:
            by_key.setdefault((r.code, r.start_year, r.end_year), []).append(r)
    for (code, s, e), group in by_key.items():
        vals = {r.number() for r in group if r.number() is not None}
        if len(vals) > 1:
            ids = ", ".join(r.row_id for r in group)
            nums = ", ".join(f"{r.row_id}={r.number():g}" for r in group)
            for r in group:
                issues.append(Issue("C4", "critical", r.row_id, r.ranking,
                                    f"Same item and period ({s}-{e}) has different values across rankings: {nums}.",
                                    f"Agree one figure for {code} and use it in {ids}.", r.indicators))

    # L6 part larger than whole
    for part, whole, label in _pairs(data):
        a, b = data.value(part), data.value(whole)
        if a is not None and b is not None and a > b:
            rk = data.row(part).ranking
            issues.append(Issue("L6", "critical", part, rk, f"{label} ({a:g} > {b:g}).",
                                f"Check {part} and {whole} against their definitions.", data.row(part).indicators))
    return issues


def completeness(data: UniversityData) -> dict:
    out = {}
    for rk in ("QS", "THE"):
        rows = [r for r in data.raw if r.ranking == rk]
        with_value = [r for r in rows if r.has_value]
        out[rk] = {
            "rows": len(rows),
            "with_value": len(with_value),
            "by_reliability": {RELIABILITY_EN.get(k, k or "None"): sum(1 for r in with_value if r.reliability == k)
                               for k in {r.reliability for r in with_value}},
        }
    return out


def blocked_indicators(issues: list[Issue]) -> set[str]:
    """Indicator codes fed by rows with a critical issue."""
    blocked = set()
    for i in issues:
        if i.severity == "critical":
            for code in i.indicators.replace("،", ",").split(","):
                code = code.strip()
                if code:
                    blocked.add(code)
    return blocked
