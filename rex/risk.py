"""Risk Agent: flags what could hurt the submission or the university's standing."""
from __future__ import annotations

from . import methodology as M
from .loader import UniversityData
from .quality import Issue


def assess(data: UniversityData, issues: list[Issue], rankings: list[str], elig: dict | None) -> list[dict]:
    risks: list[dict] = []

    def add(level, title, why, action, source):
        risks.append({"level": level, "risk": title, "why": why, "action": action, "source": source})

    conflicts = sorted({i.row_id.split("/")[0] for i in issues if i.rule == "C4"})
    if conflicts:
        add("High", "Different figures sent to different rankings",
            f"Items {', '.join(conflicts)} have different values for the same period. Ranking bodies compare public figures, and a mismatch can trigger data validation or a query.",
            "Agree one figure per item and period, record the decision, then resubmit.", "Quality rule C4")

    jumps = [i for i in issues if i.rule == "C5" and (r := data.row(i.row_id)) and r.submitted]
    for i in jumps:
        add("Medium", f"Large change in a submitted figure ({i.row_id})",
            i.message + " Large jumps are commonly queried by ranking bodies during validation.",
            "Keep written evidence for the change before submission.", "Quality rule C5")

    estimates = [i.row_id for i in issues if i.rule == "L2"]
    if estimates:
        add("Medium", "Estimates marked for submission",
            f"Rows {', '.join(estimates)} are estimates. Submitting estimates as facts risks later correction.",
            "Replace with published or approved internal figures.", "Quality rule L2")

    if "QS" in rankings:
        for rid, ind in (("RP-01/QS", "Academic Reputation (30%)"), ("RP-02/QS", "Employer Reputation (15%)")):
            r = data.row(rid)
            if r is None or not r.has_value or (r.number() or 0) == 0:
                add("High", f"No survey contact list for {ind}",
                    f"{rid} is empty. Reputation indicators carry the largest QS weights and depend on survey responses.",
                    "Prepare and submit the contact list in the next QS Hub window.", "Risk rule R5")

    if "THE" in rankings and elig is not None and elig.get("eligible") is False:
        add("High", "May not meet THE eligibility",
            f"Publications over five years: {elig['publications_5y']:g}. THE 2027 requires more than {M.THE_MIN_PUBLICATIONS_5Y}.",
            "Check the Scopus affiliation profile for missing publications.", "THE 2027 methodology")

    critical_missing = [i for i in issues if i.rule == "L1" and i.ranking == "THE"]
    if "THE" in rankings and len(critical_missing) > M.THE_MAX_CRITICAL_MISSING:
        add("High", "Too many missing THE values",
            f"{len(critical_missing)} required THE values are empty. THE allows no more than {M.THE_MAX_CRITICAL_MISSING} missing critical values.",
            "Fill the empty rows before the THE portal closes.", "THE 2027 methodology")

    licensed = [r.row_id for r in data.raw if r.ranking in rankings and r.licensed == "نعم" and not r.has_value]
    if licensed:
        add("Low", "Values that need a licensed bibliometric source are empty",
            f"{len(licensed)} rows need Scopus or SciVal access: {', '.join(licensed[:6])}{'...' if len(licensed) > 6 else ''}.",
            "Decide who extracts these values and under which licence.", "Template note on licensed sources")
    return risks
