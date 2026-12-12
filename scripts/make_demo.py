"""Build the demo workbook from the empty template v1.1.

Every figure here is fictional. Five problems are planted on purpose so the
Data Quality and Risk agents have something real to find in the demo:
  1. ST-02 faculty FTE differs between QS and THE for the same period (C4)
  2. SD-05 international students jump more than 30% (C5)
  3. EM-01 employment rate has no reliability level (C1)
  4. FN-03 industry income is an estimate marked for submission (L2)
  5. RP-02 employer contact list is empty (L1, risk R5)
Run: python -I scripts/make_demo.py  (needs the private template file, not included in this repository)
"""
from pathlib import Path

import openpyxl

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "template_v1.1.xlsx"
OUT = HERE.parent / "data" / "demo_university.xlsx"

PUB, INT, EST = "منشور", "داخلي معتمد", "تقدير"
DRAFT, CHECKED = "مسودة", "مدقق"

# row_id: (value, start, end, reliability, status, previous)
RAW = {
    "ID-01": ("Demo University (fictional)", None, None, PUB, CHECKED, None),
    "ST-01/QS": (1250, 2023, 2024, INT, CHECKED, 1210),
    "ST-01/THE": (1250, 2023, 2024, INT, CHECKED, 1210),
    "ST-02/QS": (1100, 2023, 2024, INT, CHECKED, 1080),
    "ST-02/THE": (1185, 2023, 2024, INT, CHECKED, 1150),  # planted problem 1
    "ST-03/QS": (140, 2023, 2024, INT, CHECKED, 131),
    "ST-03/THE": (140, 2023, 2024, INT, CHECKED, 131),
    "ST-10/THE": (60, 2023, 2024, INT, DRAFT, 55),
    "ST-11/QS": (120, 2023, 2024, INT, CHECKED, 112),
    "ST-11/THE": (120, 2023, 2024, INT, CHECKED, 112),
    "SD-01/QS": (32000, 2023, 2024, PUB, CHECKED, 31400),
    "SD-01/THE": (32000, 2023, 2024, PUB, CHECKED, 31400),
    "SD-02/QS": (30500, 2023, 2024, PUB, CHECKED, 29900),
    "SD-02/THE": (30500, 2023, 2024, PUB, CHECKED, 29900),
    "SD-05/QS": (3100, 2023, 2024, INT, DRAFT, 2950),
    "SD-05/THE": (3100, 2023, 2024, INT, DRAFT, 2100),  # planted problem 2
    "SD-06/QS": (38, 2023, 2024, INT, DRAFT, 36),
    "SD-07/THE": (6200, 2023, 2024, PUB, CHECKED, 6050),
    "SD-08/THE": (85, 2023, 2024, PUB, CHECKED, 79),
    "SD-10/QS": (3000, 2023, 2024, INT, DRAFT, 2860),
    "SD-10/THE": (3000, 2023, 2024, INT, DRAFT, 2860),
    "RS-12.1/QS": (4800, 2020, 2024, PUB, CHECKED, 4450),
    "RS-12.2/QS": (52000, 2020, 2025, PUB, CHECKED, 47800),
    "RS-12.3/QS": (95, 2020, 2024, PUB, CHECKED, 88),
    "RS-13.1/THE": (4600, 2021, 2025, PUB, CHECKED, 4300),
    "RS-13.2/THE": (1.05, 2021, 2025, PUB, CHECKED, 0.98),
    "RS-13.3/THE": (1.8, 2021, 2025, PUB, CHECKED, 1.7),
    "RS-13.4/THE": (410, 2021, 2025, PUB, CHECKED, 380),
    "RS-13.5/THE": (38.5, 2021, 2025, PUB, CHECKED, 36.9),
    "RP-01/QS": (400, 2026, 2026, INT, DRAFT, 360),
    "RP-02/QS": (None, None, None, "", "فارغ", 150),  # planted problem 5
    "EM-01/QS": (61.0, 2024, 2024, "", DRAFT, 58.5),  # planted problem 3
    "FN-01/THE": (95_000_000, 2023, 2024, PUB, CHECKED, 91_000_000),
    "FN-02/THE": (4_500_000, 2023, 2024, INT, CHECKED, 4_100_000),
    "FN-03/THE": (600_000, 2023, 2024, EST, DRAFT, 560_000),  # planted problem 4
    "IN-07/THE": (3, 2021, 2025, PUB, CHECKED, 2),
    "SU-01/QS": (22.0, 2026, 2026, PUB, CHECKED, 19.5),
}

QS_SCORES = {"QS-1.1": 9.8, "QS-1.2": 14.6, "QS-2.1": 11.3, "QS-2.2": 24.0, "QS-3.1": 17.5,
             "QS-4.1": 28.4, "QS-4.2": 21.7, "QS-4.3": 38.9, "QS-4.4": 15.0, "QS-5.1": 12.0}
THE_SCORES = {"THE-1": 21.4, "THE-2": 14.8, "THE-3": 46.2, "THE-4": 61.5, "THE-5": 27.9}
OVERALL = {"QS": "801-850", "THE": "1001-1200"}


def main():
    wb = openpyxl.load_workbook(TEMPLATE)
    ws = wb["البيانات الخام"]
    header = [c.value for c in ws[1]]
    col = {h: i + 1 for i, h in enumerate(header)}
    for r in range(2, ws.max_row + 1):
        rid = ws.cell(r, 1).value
        if rid in RAW:
            v, s, e, rel, st, prev = RAW[rid]
            ws.cell(r, col["القيمة"]).value = v
            ws.cell(r, col["سنة البداية الفعلية"]).value = s
            ws.cell(r, col["سنة النهاية الفعلية"]).value = e
            ws.cell(r, col["مستوى الموثوقية"]).value = rel or None
            ws.cell(r, col["الحالة"]).value = st
            ws.cell(r, col["قيمة الدورة السابقة"]).value = prev
            ws.cell(r, col["ملاحظات"]).value = "بيانات تجريبية مختلقة لجامعة افتراضية"
    ws = wb["النتائج المنشورة"]
    for r in range(1, ws.max_row + 1):
        rk, code = ws.cell(r, 1).value, ws.cell(r, 3).value
        if rk in OVERALL and ws.cell(r, 2).value == "2027" and r < 18:
            ws.cell(r, 4).value = OVERALL[rk]
            ws.cell(r, 11).value = "بيانات تجريبية"
        if code in QS_SCORES:
            ws.cell(r, 7).value = QS_SCORES[code]
        if code in THE_SCORES:
            ws.cell(r, 7).value = THE_SCORES[code]
    OUT.parent.mkdir(exist_ok=True)
    wb.save(OUT)
    print(f"Saved {OUT}")


if __name__ == "__main__":
    main()
