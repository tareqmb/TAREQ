"""Run: python -m pytest -q  (or python -I tests/test_pipeline.py)"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from rex import methodology as M, pipeline, report  # noqa: E402
from rex.llm import LLM  # noqa: E402

DEMO = str(ROOT / "data" / "demo_university.xlsx")


class FakeLLM(LLM):
    """Stands in for Gemini so the model path can be tested without a key."""
    def __init__(self, reply):
        super().__init__(api_key=None)
        self.reply = reply

    @property
    def available(self):
        return True

    def generate_json(self, prompt, system):
        return self.reply


def test_weights_sum_to_100():
    assert all(abs(v - 100) < 1e-9 for v in M.check_weights().values())


def test_demo_planted_problems_found():
    st = pipeline.analyse("QS and THE, low cost", DEMO, LLM(api_key=None))
    found = {(i.rule, i.row_id) for i in st["issues"]}
    for want in [("C4", "ST-02/THE"), ("C5", "SD-05/THE"), ("C1", "EM-01/QS"), ("L2", "FN-03/THE"), ("L1", "RP-02/QS")]:
        assert want in found, want


def test_unsupported_ranking_declined():
    st = pipeline.analyse("Check QS and the Shanghai ranking", DEMO, LLM(api_key=None))
    assert "ARWU" in st["plan"]["unsupported"]
    assert any(e["status"] == "declined" for e in st["log"].entries)


def test_report_waits_for_approval_and_uses_only_approved():
    st = pipeline.analyse("QS and THE", DEMO, LLM(api_key=None))
    assert st["log"].entries[-1]["status"] == "waiting"
    res = pipeline.finalise(st, ["R01"], LLM(api_key=None), "Tester")
    assert [r["id"] for r in res["approved"]] == ["R01"]
    assert "R02 |" not in res["markdown"].split("## Approved actions")[1].split("##")[0]


def test_number_guard_rejects_invented_numbers():
    st = pipeline.analyse("QS and THE", DEMO, LLM(api_key=None))
    bad = FakeLLM({"en": "Rank will rise to 350 next year.", "ar": "سترتفع المرتبة إلى 350."})
    res = pipeline.finalise(st, ["R01"], bad, "Tester")
    assert "350" not in res["summary"]["en"]
    assert any("Number check rejected" in e["detail"] for e in st["log"].entries)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok", name)
