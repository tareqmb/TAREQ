"""Ranking Agents (QS and THE).

Each agent does two things:
1. Derives the raw ratios behind its indicators from the template data.
2. Reads the published scores and works out, for each scored unit, how many
   overall points are still available (weight x distance to 100).

The agents do not predict a rank. Ranking bodies normalise scores against all
universities, which this prototype cannot see.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import methodology as M
from .loader import UniversityData


@dataclass
class Derived:
    ranking: str
    indicator: str
    name: str
    value: float | None
    formula: str
    note: str = ""


def _div(a, b):
    if a is None or b in (None, 0):
        return None
    return a / b


def derive(data: UniversityData, ranking: str) -> list[Derived]:
    v = data.value
    out: list[Derived] = []
    if ranking == "QS":
        out += [
            Derived("QS", "QS-3.1", "Students per faculty (FTE)", _div(v("SD-02/QS"), v("ST-02/QS")), "SD-02/QS / ST-02/QS"),
            Derived("QS", "QS-1.2", "Citations per faculty (FTE)", _div(v("RS-12.2/QS"), v("ST-02/QS")), "RS-12.2/QS / ST-02/QS",
                    "QS also normalises citations by subject area."),
            Derived("QS", "QS-4.1", "International faculty share (FTE)", _div(v("ST-11/QS"), v("ST-02/QS")), "ST-11/QS / ST-02/QS"),
            Derived("QS", "QS-4.2", "International student share (headcount)", _div(v("SD-05/QS"), v("SD-01/QS")), "SD-05/QS / SD-01/QS"),
            Derived("QS", "QS-4.3", "Sustained international research partners", v("RS-12.3/QS"), "RS-12.3/QS"),
            Derived("QS", "QS-2.2", "Graduate employment rate (%)", v("EM-01/QS"), "EM-01/QS"),
            Derived("QS", "QS-1.1", "Academic contacts submitted", v("RP-01/QS"), "RP-01/QS"),
            Derived("QS", "QS-2.1", "Employer contacts submitted", v("RP-02/QS"), "RP-02/QS"),
        ]
    elif ranking == "THE":
        staff = v("ST-02/THE")
        research_staff = (staff or 0) + (v("ST-10/THE") or 0) if staff is not None else None
        out += [
            Derived("THE", "THE-1.2", "Students per academic staff (FTE)", _div(v("SD-02/THE"), staff), "SD-02/THE / ST-02/THE"),
            Derived("THE", "THE-1.3", "Doctorates per bachelor's degree awarded", _div(v("SD-08/THE"), v("SD-07/THE")), "SD-08/THE / SD-07/THE"),
            Derived("THE", "THE-1.4", "Doctorates awarded per academic staff", _div(v("SD-08/THE"), staff), "SD-08/THE / ST-02/THE",
                    "THE also normalises by subject."),
            Derived("THE", "THE-1.5", "Institutional income per academic staff (local currency)", _div(v("FN-01/THE"), staff), "FN-01/THE / ST-02/THE",
                    "THE converts with PPP."),
            Derived("THE", "THE-2.2", "Research income per academic staff (local currency)", _div(v("FN-02/THE"), staff), "FN-02/THE / ST-02/THE",
                    "THE converts with PPP and normalises by subject."),
            Derived("THE", "THE-2.3", "Publications per academic and research staff", _div(v("RS-13.1/THE"), research_staff),
                    "RS-13.1/THE / (ST-02/THE + ST-10/THE)"),
            Derived("THE", "THE-4.1", "International student share", _div(v("SD-05/THE"), v("SD-01/THE")), "SD-05/THE / SD-01/THE"),
            Derived("THE", "THE-4.2", "International staff share", _div(v("ST-03/THE"), v("ST-01/THE")), "ST-03/THE / ST-01/THE"),
            Derived("THE", "THE-4.3", "International co-authorship (%)", v("RS-13.5/THE"), "RS-13.5/THE"),
            Derived("THE", "THE-5.1", "Industry income per academic staff (local currency)", _div(v("FN-03/THE"), staff), "FN-03/THE / ST-02/THE",
                    "THE converts with PPP."),
            Derived("THE", "THE-5.2", "Patents citing the university's research", v("IN-07/THE"), "IN-07/THE"),
        ]
    return out


def headroom(data: UniversityData, ranking: str) -> list[dict]:
    """For each scored unit: published score, weight and overall points still available."""
    units = M.scored_units(ranking)
    scores = data.scores(ranking)
    rows = []
    for code, (name, weight) in units.items():
        s = scores.get(code)
        rows.append({
            "ranking": ranking,
            "code": code,
            "name": name,
            "weight_pct": weight,
            "score": s,
            "points_available": None if s is None else round(weight * (100 - s) / 100, 2),
            "weighted_contribution": None if s is None else round(weight * s / 100, 2),
        })
    return rows


def what_if(ranking: str, code: str, gain_points: float) -> float:
    """Overall score change if the unit's published score rises by gain_points."""
    units = M.scored_units(ranking)
    return round(units[code][1] * gain_points / 100, 2)


def eligibility(data: UniversityData) -> dict:
    pubs = data.value("RS-13.1/THE")
    return {
        "publications_5y": pubs,
        "threshold": M.THE_MIN_PUBLICATIONS_5Y,
        "eligible": None if pubs is None else pubs > M.THE_MIN_PUBLICATIONS_5Y,
    }
