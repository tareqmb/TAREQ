"""Ranking methodologies used by the ranking sub-agents.

Weights are copied from the official sources named in SOURCES and match the
"Published results" sheet of the Rankings Expert data template v1.1.
Lever and cost entries are the project's own expert rule base (v0.1). They are
a heuristic for prioritising work, not part of any ranking body's method.
"""

SOURCES = {
    "QS": {
        "edition": "QS World University Rankings 2027",
        "source": "QS methodology guide (qs.com), page dated 20 May 2026",
        "url": "https://www.qs.com/en-us/insights/world-university-rankings-methodology",
        "score_note": (
            "QS publishes a 0-100 score per indicator. The overall score is the "
            "weighted sum of indicator scores before QS rescales it."
        ),
    },
    "THE": {
        "edition": "THE World University Rankings 2027",
        "source": "THE WUR 2027 methodology (PDF, 8 Sep 2026)",
        "url": "https://www.timeshighereducation.com/sites/default/files/the_2027_wur_methodology_20260908_final.pdf",
        "score_note": (
            "THE publishes a 0-100 score per pillar. The overall score is the "
            "weighted sum of pillar scores."
        ),
    },
}

SUPPORTED = ["QS", "THE"]
PLANNED = {
    "ARWU": "Shanghai Ranking (ARWU)",
    "USN": "U.S. News Best Global Universities",
    "WEB": "Webometrics",
    "AAU": "Arab Ranking of Universities",
}

# code -> (name, level, weight %, parent pillar)
QS_INDICATORS = {
    "QS-1.1": ("Academic Reputation", 30.0, "QS-1"),
    "QS-1.2": ("Citations per Faculty", 20.0, "QS-1"),
    "QS-2.1": ("Employer Reputation", 15.0, "QS-2"),
    "QS-2.2": ("Employment Outcomes", 5.0, "QS-2"),
    "QS-3.1": ("Faculty Student Ratio", 10.0, "QS-3"),
    "QS-4.1": ("International Faculty Ratio", 5.0, "QS-4"),
    "QS-4.2": ("International Student Ratio", 5.0, "QS-4"),
    "QS-4.3": ("International Research Network", 5.0, "QS-4"),
    "QS-4.4": ("International Student Diversity", 0.0, "QS-4"),
    "QS-5.1": ("Sustainability", 5.0, "QS-5"),
}
QS_PILLARS = {
    "QS-1": ("Research and Discovery", 50.0),
    "QS-2": ("Employability and Outcomes", 20.0),
    "QS-3": ("Learning Experience", 10.0),
    "QS-4": ("Global Engagement", 15.0),
    "QS-5": ("Sustainability", 5.0),
}

THE_INDICATORS = {
    "THE-1.1": ("Teaching Reputation", 15.0, "THE-1"),
    "THE-1.2": ("Student Staff Ratio", 4.5, "THE-1"),
    "THE-1.3": ("Doctorate Bachelor Ratio", 2.0, "THE-1"),
    "THE-1.4": ("Doctorate Staff Ratio", 5.5, "THE-1"),
    "THE-1.5": ("Institutional Income", 2.5, "THE-1"),
    "THE-2.1": ("Research Reputation", 18.0, "THE-2"),
    "THE-2.2": ("Research Income", 5.5, "THE-2"),
    "THE-2.3": ("Research Productivity", 5.5, "THE-2"),
    "THE-3.1": ("Citation Impact", 15.0, "THE-3"),
    "THE-3.2": ("Research Strength", 5.0, "THE-3"),
    "THE-3.3": ("Research Excellence", 5.0, "THE-3"),
    "THE-3.4": ("Research Influence", 5.0, "THE-3"),
    "THE-4.1": ("International Students", 2.5, "THE-4"),
    "THE-4.2": ("International Staff", 2.5, "THE-4"),
    "THE-4.3": ("International Co-authorship", 2.5, "THE-4"),
    "THE-5.1": ("Industry Income", 2.0, "THE-5"),
    "THE-5.2": ("Patents", 2.0, "THE-5"),
}
THE_PILLARS = {
    "THE-1": ("Teaching", 29.5),
    "THE-2": ("Research Environment", 29.0),
    "THE-3": ("Research Quality", 30.0),
    "THE-4": ("International Outlook", 7.5),
    "THE-5": ("Industry", 4.0),
}

# THE eligibility (WUR 2027): more than 1,000 relevant publications over five
# years and more than 100 in any single year; no more than two critical values
# missing. Only the five-year total is checked here.
THE_MIN_PUBLICATIONS_5Y = 1000
THE_MAX_CRITICAL_MISSING = 2

# Expert rule base v0.1: the main lever for each scored unit, its cost level
# and how soon a change can show. Cost: Low / Medium / High.
LEVERS = {
    "QS-1.1": ("Submit a complete academic contact list in the QS Hub window and widen academic visibility", "Low", "1-5 cycles (survey responses are pooled over five years)"),
    "QS-1.2": ("Unify Scopus affiliation profiles, then raise research quality", "Low", "Affiliation fix: next cycle; research quality: several cycles"),
    "QS-2.1": ("Submit a complete employer contact list in the QS Hub window", "Low", "1-5 cycles (survey responses are pooled over five years)"),
    "QS-2.2": ("Collect and document graduate employment data with a verifiable source", "Medium", "Next cycle"),
    "QS-3.1": ("Check that faculty FTE follows the QS definition before hiring", "Low", "Definition fix: next cycle; hiring: several cycles"),
    "QS-4.1": ("Count international faculty by the QS definition, then plan recruitment", "Medium", "Definition fix: next cycle; recruitment: several cycles"),
    "QS-4.2": ("International student recruitment", "High", "Several cycles"),
    "QS-4.3": ("Turn one-off collaborations into sustained partnerships (three or more joint papers in five years)", "Medium", "2-3 cycles"),
    "QS-4.4": ("No weight in this edition; monitor only", "Low", "n/a"),
    "QS-5.1": ("Complete the QS Sustainability Rankings submission", "Medium", "Next sustainability cycle"),
    "THE-1": ("Teaching pillar: complete reputation outreach and check staff FTE and doctorate counts", "Medium", "1-3 cycles"),
    "THE-2": ("Research Environment pillar: record all research income and research staff correctly, then grow funded research", "Medium", "Data fix: next cycle; growth: several cycles"),
    "THE-3": ("Research Quality pillar: unify Scopus profiles, then target high-impact output", "High", "Several cycles"),
    "THE-4": ("International Outlook pillar: count international staff and students by THE definitions, grow co-authorship", "Medium", "1-3 cycles"),
    "THE-5": ("Industry pillar: record industry income and patent-cited research completely", "Low", "Next cycle"),
}

COST_FACTOR = {"Low": 1.0, "Medium": 0.6, "High": 0.3}


def scored_units(ranking: str) -> dict:
    """Return the units that carry a published score: QS indicators, THE pillars."""
    if ranking == "QS":
        return {k: (v[0], v[1]) for k, v in QS_INDICATORS.items()}
    if ranking == "THE":
        return dict(THE_PILLARS)
    raise ValueError(f"Unsupported ranking: {ranking}")


def check_weights() -> dict:
    """Sum of weights per ranking; both must be 100."""
    return {
        "QS": round(sum(v[1] for v in QS_INDICATORS.values()), 2),
        "QS_pillars": round(sum(v[1] for v in QS_PILLARS.values()), 2),
        "THE": round(sum(v[1] for v in THE_INDICATORS.values()), 2),
        "THE_pillars": round(sum(v[1] for v in THE_PILLARS.values()), 2),
    }
