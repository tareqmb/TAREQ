"""Read a university's data from the Rankings Expert data template (v1.1).

The template has Arabic sheet names and headers. This module maps them to
plain English field names so the agents work on one structure.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from io import BytesIO

import openpyxl

RAW_SHEET = "البيانات الخام"
PUBLISHED_SHEET = "النتائج المنشورة"

RAW_HEADERS = {
    "معرّف الصف": "row_id",
    "البيان": "item",
    "الرمز": "code",
    "التصنيف المستهدف": "ranking",
    "المجموعة": "group",
    "الوحدة وأساس العد": "unit",
    "الفترة المطلوبة لهذا التصنيف": "required_period",
    "الدور": "role",
    "المصدر المعتمد": "source",
    "يحتاج اشتراكاً مرخّصاً": "licensed",
    "المؤشرات المستفيدة في هذا التصنيف": "indicators",
    "القيمة": "value",
    "سنة البداية الفعلية": "start_year",
    "سنة النهاية الفعلية": "end_year",
    "مستوى الموثوقية": "reliability",
    "الحالة": "status",
    "قيمة الدورة السابقة": "previous_value",
    "ملاحظات": "notes",
}

# Arabic values used in the template, with English labels for the interface.
ROLE_SUBMITTED = "يُقدَّم"
RELIABILITY_EN = {"منشور": "Published", "داخلي معتمد": "Internal, approved", "تقدير": "Estimate"}
STATUS_EN = {
    "فارغ": "Empty", "مسودة": "Draft", "مدقق": "Checked",
    "معتمد": "Approved", "مجمّد": "Frozen", "معلّق": "On hold",
}


@dataclass
class RawRow:
    row_id: str
    item: str
    code: str
    ranking: str
    unit: str = ""
    required_period: str = ""
    role: str = ""
    licensed: str = ""
    indicators: str = ""
    value: object = None
    start_year: int | None = None
    end_year: int | None = None
    reliability: str = ""
    status: str = ""
    previous_value: object = None
    notes: str = ""
    sheet_row: int = 0

    @property
    def submitted(self) -> bool:
        return self.role == ROLE_SUBMITTED

    @property
    def has_value(self) -> bool:
        return self.value not in (None, "")

    def number(self):
        return _to_float(self.value)


@dataclass
class PublishedScore:
    ranking: str
    edition: str
    code: str
    name: str
    level: str
    score: float | None


@dataclass
class UniversityData:
    name: str
    raw: list[RawRow] = field(default_factory=list)
    published: list[PublishedScore] = field(default_factory=list)
    overall: dict = field(default_factory=dict)  # ranking -> {"rank":..., "score":...}

    def row(self, row_id: str) -> RawRow | None:
        for r in self.raw:
            if r.row_id == row_id:
                return r
        return None

    def value(self, row_id: str):
        r = self.row(row_id)
        return r.number() if r else None

    def scores(self, ranking: str) -> dict:
        return {p.code: p.score for p in self.published if p.ranking == ranking and p.score is not None}


def _to_float(v):
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace(",", "").replace("%", "").strip())
    except ValueError:
        return None


def _to_int(v):
    f = _to_float(v)
    return int(f) if f is not None else None


def load_workbook(source) -> UniversityData:
    """source: a path or bytes of an .xlsx file built on template v1.1."""
    if isinstance(source, (bytes, bytearray)):
        source = BytesIO(source)
    wb = openpyxl.load_workbook(source, data_only=True)
    missing = [s for s in (RAW_SHEET, PUBLISHED_SHEET) if s not in wb.sheetnames]
    if missing:
        raise ValueError(
            "This file is not built on the Rankings Expert template v1.1. "
            f"Missing sheet(s): {', '.join(missing)}"
        )

    ws = wb[RAW_SHEET]
    header = [c.value for c in ws[1]]
    idx = {RAW_HEADERS[h]: i for i, h in enumerate(header) if h in RAW_HEADERS}
    raw: list[RawRow] = []
    for r in ws.iter_rows(min_row=2):
        vals = [c.value for c in r]
        if not vals[idx["row_id"]]:
            continue
        get = lambda k: vals[idx[k]] if k in idx else None  # noqa: E731
        raw.append(RawRow(
            row_id=str(get("row_id")).strip(),
            item=str(get("item") or ""),
            code=str(get("code") or ""),
            ranking=str(get("ranking") or ""),
            unit=str(get("unit") or ""),
            required_period=str(get("required_period") or ""),
            role=str(get("role") or ""),
            licensed=str(get("licensed") or ""),
            indicators=str(get("indicators") or ""),
            value=get("value"),
            start_year=_to_int(get("start_year")),
            end_year=_to_int(get("end_year")),
            reliability=str(get("reliability") or "").strip(),
            status=str(get("status") or "").strip(),
            previous_value=get("previous_value"),
            notes=str(get("notes") or ""),
            sheet_row=r[0].row,
        ))

    name = "University"
    id01 = next((x for x in raw if x.row_id == "ID-01"), None)
    if id01 and id01.has_value:
        name = str(id01.value)

    ws = wb[PUBLISHED_SHEET]
    published: list[PublishedScore] = []
    overall: dict = {}
    section = None
    for r in ws.iter_rows(values_only=True):
        first = r[0]
        if first == "التصنيف":
            section = "scores" if r[2] == "الرمز" else "overall"
            continue
        if section == "overall" and first in ("QS", "THE", "ARWU", "USN", "WEB", "AAU"):
            overall[first] = {"edition": r[1], "rank": r[3], "score": _to_float(r[4])}
        elif section == "scores" and first in ("QS", "THE", "ARWU", "USN", "WEB", "AAU") and r[2]:
            published.append(PublishedScore(
                ranking=first, edition=str(r[1]), code=str(r[2]), name=str(r[3] or ""),
                level=str(r[4] or ""), score=_to_float(r[6]),
            ))
    return UniversityData(name=name, raw=raw, published=published, overall=overall)
