"""Input contracts for the local analysis service."""

import csv
import io
import re
import zipfile
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader


def norm(s):
    s = str(s).lower().translate(str.maketrans("أإآىة٠١٢٣٤٥٦٧٨٩", "ااايه0123456789"))
    return " ".join(re.sub(r"[ـً-ْ]", "", s).strip(" ؟?!.,،").split())


FIELDS = {
    "product": "product|item|product name|المنتج|اسم المنتج|الصنف",
    "channel": "channel|sales channel|القناة|القناه|قناة البيع|المنصة",
    "sales": "sales|revenue|amount|المبيعات|الإيرادات|قيمة المبيعات|اجمالي المبيعات",
    "cost": "cost|cogs|cost of goods sold|التكلفة|تكلفة المبيعات|التكاليف",
    "date": "date|order date|التاريخ|تاريخ البيع|تاريخ الطلب",
}


def suggest(header):
    return {
        k: next(
            (i for i, x in enumerate(header) if norm(x) in map(norm, v.split("|"))), -1
        )
        for k, v in FIELDS.items()
    }


def read(name, raw, sheet=""):
    ext = Path(name).suffix.lower()
    f = io.BytesIO(raw)
    if ext in (".xlsx", ".docx"):
        with zipfile.ZipFile(f) as z:
            if (
                sum(x.file_size for x in z.infolist()) > 32_000_000
                or len(z.infolist()) > 1000
            ):
                raise ValueError("size")
    if ext == ".pdf":
        pdf = PdfReader(f)
        if pdf.is_encrypted or len(pdf.pages) > 100:
            raise ValueError("pdf")
        pages = [p.extract_text() or "" for p in pdf.pages]
        return dict(
            documents(pages, "page"),
            unreadable=[i for i, t in enumerate(pages, 1) if not t.strip()],
        )
    if ext == ".docx":
        d = Document(f)
        if not d.tables:
            return documents([p.text for p in d.paragraphs], "paragraph")
        blocks = []
        for block in d.iter_inner_content():
            if hasattr(block, "rows"):
                for row in block.rows:
                    blocks.append(" | ".join(cell.text.strip() for cell in row.cells))
            else:
                blocks.append(block.text)
        return documents(blocks, "block")
    if ext == ".txt":
        return documents(raw.decode("utf-8-sig").splitlines(), "line")
    sheets = []
    if ext == ".csv":
        rows = csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    elif ext == ".xlsx":
        book = load_workbook(f, read_only=True, data_only=False, keep_links=False)
        sheets = book.sheetnames
        sheet = sheet or sheets[0]
        ws = book[sheet]
        if (ws.max_row or 0) > 10001 or (ws.max_column or 0) > 64:
            raise ValueError("size")
        rows = ws.values
    else:
        raise ValueError("type")
    data = []
    for i, r in enumerate(rows, 1):
        if i > 10001 or len(r) > 64:
            raise ValueError("size")
        row = [
            ""
            if x is None
            else x.date().isoformat()
            if isinstance(x, datetime)
            else str(x).strip()
            for x in r
        ]
        if any(row):
            data.append((i, row))
    if not data:
        raise ValueError("empty")
    header = data[0][1]
    if not all(header) or len(set(map(norm, header))) != len(header):
        raise ValueError("header")
    if any(len(r) != len(header) for _, r in data):
        raise ValueError("width")
    return dict(
        kind="table",
        header=header,
        rows=data[1:],
        mapping=suggest(header),
        sheets=sheets,
        sheet=sheet,
    )


def documents(parts, unit):
    parts = [(i, x.strip()) for i, x in enumerate(parts, 1) if x.strip()]
    if not parts or sum(len(x) for _, x in parts) > 500000:
        raise ValueError("ocr")
    return dict(kind="text", parts=parts, unit=unit)


def prepare(data, mapping):
    if data["kind"] == "text":
        return data
    m = {k: i for k, i in mapping.items() if k in FIELDS and i >= 0}
    if (
        "sales" not in m
        or len(set(m.values())) != len(m)
        or max(m.values()) >= len(data["header"])
    ):
        raise ValueError("mapping")
    result = []
    errors = []
    seen = set()
    dups = 0
    for i, r in data["rows"]:
        x = {"row": i}
        for k, j in m.items():
            s = r[j]
            if not s or s.startswith("=") or len(s) > 250:
                errors.append((i, k))
                continue
            if k in ("sales", "cost"):
                s = s.replace("٫", ".")
                if not re.fullmatch(r"\d{1,12}(\.\d{1,2})?", s):
                    errors.append((i, k))
                    continue
                x[k] = int(Decimal(s) * 100)
            elif k == "date":
                try:
                    x[k] = date.fromisoformat(s).isoformat()
                except ValueError:
                    errors.append((i, k))
            else:
                x[k] = s
        t = tuple(r)
        dups += t in seen
        seen.add(t)
        result.append(x)
    if errors:
        raise ValueError("cells " + ", ".join(f"{k} @ {i}" for i, k in errors[:6]))
    if not result:
        raise ValueError("empty")
    if any(sum(row.get(k, 0) for row in result) > 10**14 for k in ("sales", "cost")):
        raise ValueError("size")
    return dict(
        kind="table",
        rows=result,
        sheet=data["sheet"],
        columns={k: data["header"][j] for k, j in m.items()},
        duplicates=dups,
    )
