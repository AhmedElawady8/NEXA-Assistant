import io
import os
import tempfile
import unittest
from pathlib import Path

from docx import Document
from fastapi.testclient import TestClient
from openpyxl import Workbook

import server
from analysis_engine import analyze
from data import prepare, read

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = (ROOT / "static/sample.csv").read_bytes()


def dataset(raw=SAMPLE):
    d = read("example.csv", raw)
    return prepare(d, d["mapping"])


cases = [
    ("إجمالي المبيعات كام؟", "What are total sales?", "sales", 592000),
    ("التكلفة كلها كام؟", "What is the total cost?", "cost", 366000),
    ("احسب مجمل الربح", "Calculate gross profit", "profit", 226000),
    (
        "أنهي منتج أعلى بالقيمة؟",
        "Which product leads by sales value?",
        "product",
        207000,
    ),
    ("صافي الربح كام؟", "What is net profit?", None, None),
    ("مبيعات أكتوبر 2026 كام؟", "What were sales in October 2026?", None, None),
    ("مبيعات واتساب", "Sales on WhatsApp", "sales", 155000),
    ("مبيعات إنستجرام", "Revenue from Instagram", "sales", 255000),
    ("مبيعات المتجر", "Store sales", "sales", 182000),
    ("مجمل الربح واتساب", "WhatsApp gross profit", "profit", 58000),
    ("المبيعات حسب القناة", "Sales by channel", "channel", 255000),
    ("مبيعات بن برازيلي", "Sales for بن برازيلي", "sales", 185000),
    ("إجمالي تكلفة بن إثيوبي", "Total cost of بن إثيوبي", "cost", 115000),
    ("أعلى منتج مبيعًا", "Top product by sales", "product", 207000),
    ("المبيعات الشهرية", "Monthly sales", None, None),
    ("كم المبيعات في 2026-02؟", "Revenue in 2026-02", None, None),
    ("قارن آخر شهرين", "Compare last two months", None, None),
    ("توقع المبيعات", "Forecast sales", None, None),
    ("مبيعات فيسبوك", "Facebook sales", None, None),
    ("مبيعات القاهرة", "Cairo sales", None, None),
    ("مبيعات شاي", "Tea sales", None, None),
    ("مبيعات واتساب والمتجر", "WhatsApp and store sales", None, None),
    ("متوسط المبيعات", "Average revenue", None, None),
    ("عدد العملاء", "Customer count", None, None),
    ("ما هو هامش الربح؟", "Profit margin", None, None),
    ("مبيعات امبارح", "Sales yesterday", None, None),
    ("التكلفة حسب القناة", "Cost by channel", None, None),
    ("المبيعات والتكلفة", "Sales and cost", None, None),
    ("ليه المبيعات قلت؟", "Why did sales fall?", None, None),
    ("ملخص الملف", "File summary", "summary", 592000),
]


class Bilingual(unittest.TestCase):
    pass


def make_case(question, lang, metric, amount):
    def test(self):
        out = analyze(dataset(), question, lang)
        if metric:
            self.assertEqual(out.get("plan", {}).get("metric"), metric, out)
            value = (
                out["bars"][0][1] if metric in ("product", "channel") else out["cents"]
            )
            self.assertEqual(value, amount)
            if metric == "product":
                self.assertEqual(out["bars"][0][0], "بن كولومبي")
        else:
            self.assertNotIn("cents", out)

    return test


for i, (a, b, m, v) in enumerate(cases, 1):
    for l, q in [("ar", a), ("en", b)]:
        setattr(Bilingual, f"test_{i:02}_{l}", make_case(q, l, m, v))


class DataTests(unittest.TestCase):
    def test_exact_evidence(self):
        d = dataset(b"sales,date\n10,2025-11-01\n12,2026-01-01\n18,2026-02-23")
        x = analyze(d, "قارن آخر شهرين", "ar")
        self.assertEqual(x["rows"], [3, 4])
        self.assertEqual(x["cents"], 600)

    def test_named_months(self):
        d = dataset(b"sales,date\n10,2025-11-01\n12,2026-01-01\n18,2026-02-23")
        self.assertEqual(analyze(d, "مبيعات فبراير ٢٠٢٦", "ar")["cents"], 1800)
        self.assertEqual(analyze(d, "Sales in January 2026", "en")["cents"], 1200)

    def test_cross_language(self):
        self.assertEqual(
            analyze(dataset(), "إجمالي sales في WhatsApp", "ar")["cents"], 155000
        )

    def test_joined_text(self):
        doc = {
            "kind": "text",
            "unit": "page",
            "parts": [(2, "4.8n8n\nالرد على التعليقات")],
        }
        self.assertIn("التعليقات", analyze(doc, "n8n", "ar")["excerpts"][0]["text"])

    def test_no_partial_profit(self):
        self.assertNotIn("cents", analyze(dataset(), "ربح كل منتج", "ar"))

    def test_switch_filters(self):
        first = analyze(dataset(), "WhatsApp sales", "en")
        self.assertEqual(
            analyze(dataset(), "Sales by product", "en", first["plan"])["count"], 6
        )

    def test_missing(self):
        with self.assertRaises(ValueError):
            dataset(b"sales,cost\n23,")

    def test_impossible_date(self):
        with self.assertRaises(ValueError):
            dataset(b"sales,date\n12,2026-02-30")

    def test_exact_decimal(self):
        self.assertEqual(
            analyze(dataset(b"sales\n0.10\n0.20"), "Sales", "en")["cents"], 30
        )

    def test_negative_profit(self):
        self.assertEqual(
            analyze(dataset(b"sales,cost\n1,1.50"), "Gross profit", "en")["cents"], -50
        )

    def test_tie(self):
        r = analyze(dataset(b"sales,product\n1,A\n1,B"), "Top product", "en")
        self.assertIn("A, B", r["answer"])

    def test_missing_cost(self):
        self.assertNotIn("cents", analyze(dataset(b"sales\n1"), "Gross profit", "en"))

    def test_zero(self):
        d = dataset(b"sales,date\n0,2026-02-01\n2,2026-03-01")
        x = analyze(d, "Compare last two months", "en")
        self.assertIn("undefined", x["formula"])

    def test_dates(self):
        d = dataset(b"sales,date\n1,2026-02-01\n2,2026-03-01")
        self.assertEqual(analyze(d, "Sales in 2026-02", "en")["cents"], 100)
        self.assertEqual(
            analyze(d, "المبيعات حسب الشهر", "ar")["bars"],
            [("2026-02", 100), ("2026-03", 200)],
        )

    def test_followup(self):
        d = dataset()
        prev = analyze(d, "Total sales", "en")
        x = analyze(d, "طب واتساب بس؟", "ar", prev["plan"])
        self.assertEqual(x["rows"], [3, 4])
        self.assertEqual(x["cents"], 155000)

    def test_duplicate(self):
        self.assertEqual(dataset(b"sales\n1\n1")["duplicates"], 1)

    def test_excel(self):
        wb = Workbook()
        ws = wb.create_sheet("Data")
        ws.append(["sales", "cost"])
        ws.append([5.50, 2])
        f = io.BytesIO()
        wb.save(f)
        d = read("demo.xlsx", f.getvalue(), "Data")
        self.assertEqual(prepare(d, d["mapping"])["rows"][0]["sales"], 550)

    def test_formula(self):
        with self.assertRaises(ValueError):
            dataset(b"sales\n=1+1")

    def test_word(self):
        doc = Document()
        doc.add_paragraph("شروط الاسترجاع خلال أسبوع")
        f = io.BytesIO()
        doc.save(f)
        r = analyze(read("file.docx", f.getvalue()), "الاسترجاع", "ar")
        self.assertEqual(r["excerpts"][0]["number"], 1)

    def test_txt_no_match(self):
        self.assertEqual(
            analyze(read("file.txt", b"hello world"), "budget", "en")["status"],
            "clarify",
        )

    def test_ambiguous_header(self):
        with self.assertRaises(ValueError):
            dataset(b"sales,Sales\n2,3")

    def test_broken(self):
        with self.assertRaises(ValueError):
            dataset(b"sales,cost\n2,3,4")


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.orig = server.DB
        server.DB = Path(self.tmp.name) / "temp.sqlite"
        os.environ["NEXA_SKIP_MODEL"] = "1"
        self.client = TestClient(server.app, headers={"X-Nexa": "1"})
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        server.DB = self.orig
        self.tmp.cleanup()

    def test_api(self):
        c = self.client
        files = {"file": ("coffee.csv", SAMPLE)}
        r = c.post("/preview", files=files).json()
        self.assertEqual(r["count"], 6)
        cid = c.post(
            "/import",
            files=files,
            data={"mapping": '{"sales":2,"cost":3,"product":0,"channel":1}'},
        ).json()["id"]
        x = c.post("/ask/" + cid, json={"text": "Total sales", "lang": "en"}).json()
        self.assertEqual(x["cents"], 592000)
        self.assertEqual(len(c.get("/evidence/" + str(x["id"])).json()), 6)
        self.assertEqual(len(c.get("/chats/" + cid).json()["messages"]), 1)
        self.assertEqual(c.delete("/chats/" + cid).status_code, 200)
        self.assertEqual(c.get("/evidence/" + str(x["id"])).status_code, 404)

    def test_block_cross_origin(self):
        self.assertEqual(
            self.client.post(
                "/new", headers={"origin": "https://example.com"}
            ).status_code,
            403,
        )

    def test_corrupt(self):
        self.assertEqual(
            self.client.post(
                "/preview", files={"file": ("bad.xlsx", b"bad")}
            ).status_code,
            400,
        )

    def test_separate(self):
        a = self.client.post("/new").json()["id"]
        b = self.client.post("/new").json()["id"]
        self.client.delete("/chats/" + a)
        self.assertEqual(self.client.get("/chats/" + b).status_code, 200)


if __name__ == "__main__":
    unittest.main()
