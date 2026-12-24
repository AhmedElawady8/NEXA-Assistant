"""Fresh bilingual regression scenarios. Values in piastres; IDs refer to physical CSV rows."""

import unittest
from pathlib import Path
from analysis_engine import analyze
from data import read, prepare

raw = read("quarter.csv", Path(__file__).with_name("quarter.csv").read_bytes())
DATA = prepare(raw, raw["mapping"])
SCENARIOS = [
    ("مبيعات الربع الأول ٢٠٢٦", "Sales in Q1 2026", 115000, [3, 4, 5, 6, 7, 8]),
    (
        "إجمالي التكلفة في الربع الأول 2026",
        "Costs for 2026 Q1",
        69000,
        [3, 4, 5, 6, 7, 8],
    ),
    ("مجمل الربح في Q1 2026", "Gross profit for Q1 2026", 46000, [3, 4, 5, 6, 7, 8]),
    (
        "مبيعات من يناير 2026 إلى فبراير 2026",
        "Sales from January 2026 to February 2026",
        75000,
        [3, 4, 5, 6],
    ),
    (
        "مبيعات من 2026-01-16 لحد 2026-02-01",
        "Sales between 2026-01-16 and 2026-02-01",
        38000,
        [4, 5],
    ),
    (
        "قارن مبيعات يناير 2026 وفبراير 2026",
        "Compare January 2026 vs February 2026",
        15000,
        [3, 4, 5, 6],
    ),
    (
        "قارن مارس 2026 مع فبراير 2026",
        "Compare March 2026 with February 2026",
        -5000,
        [5, 6, 7, 8],
    ),
    (
        "مبيعات واتس آب في الربع الأول 2026",
        "Revenue via WhatsApp in Q1 2026",
        69000,
        [3, 6, 7],
    ),
    ("مجمل ربح شاي", "Gross profit for شاي", 24000, [4, 6]),
    ("مبيعات المتجر في 2026", "Store sales in 2026", 8000, [8]),
    ("مبيعات قهوة في فبراير 2026", "Revenue for قهوة in Feb 2026", 18000, [5]),
    ("التكلفة في 2026-04", "Cost in 2026-04", 1000, [9]),
    ("مجمل الربح في أبريل 2026", "Gross profit in April 2026", -1000, [9]),
    ("إجمالي المبيعات في 2025", "Total revenue in 2025", 5000, [2]),
    ("مبيعات ابريل ٢٠٢٦", "Sales April 2026", 0, [9]),
    ("إجمالي sales على إنستجرام", "Total مبيعات on Instagram", 38000, [4, 5, 9]),
    ("مبيعات واتساب في يناير 2026", "WhatsApp sales January 2026", 10000, [3]),
    ("مبيعات من 2026-02 إلى 2026-01", "Sales from 2026-02 to 2026-01", None, []),
    ("مبيعات 2026-02-29", "Revenue on 2026-02-29", None, []),
    ("مبيعات Q5 2026", "Sales Q5 2026", None, []),
    ("قارن يناير 2026 ويناير 2026", "Compare Jan 2026 vs Jan 2026", None, []),
    ("مبيعات الربع الأول", "Q1 sales", None, []),
    ("مبيعات شاي في 2026-04", "Sales for شاي in 2026-04", None, []),
    ("صافي الربح في 2026", "Net income for 2026", None, []),
    ("مبيعات سوق دبي", "Sales for Dubai market", None, []),
    ("مبيعات 2026-01 و2026-02", "Sales in 2026-01 and 2026-02", None, []),
    ("مبيعات من 2026 إلى 2026-03", "Sales from 2026 to 2026-03", None, []),
    ("قارن 2026-01 مع 2026-06", "Compare 2026-01 vs 2026-06", None, []),
    ("مبيعات بعد 2026-01-15", "Sales after 2026-01-15", None, []),
    ("التكلفة الشهر الجاي", "Cost next month", None, []),
]


class Dates(unittest.TestCase):
    pass


def make_case(q, lang, amount, ids):
    def test(self):
        out = analyze(DATA, q, lang)
        self.assertEqual(out.get("cents"), amount, out)
        self.assertEqual(out.get("rows", []), ids, out)

    return test


for i, (a, b, n, ids) in enumerate(SCENARIOS, 1):
    for lang, q in [("ar", a), ("en", b)]:
        setattr(Dates, f"test_{i:02}_{lang}", make_case(q, lang, n, ids))


class Scope(unittest.TestCase):
    def ask(self, q, previous=None):
        return analyze(DATA, q, "ar", previous and previous["plan"])

    def test_top_ar(self):
        x = self.ask("أعلى ٢ منتجات في الربع الأول 2026")
        self.assertEqual(x["bars"], [("قهوة", 60000), ("شاي", 47000)])

    def test_top_en(self):
        x = self.ask("top 2 channels in Q1 2026")
        self.assertEqual(x["bars"], [("WhatsApp", 69000), ("Instagram", 38000)])

    def test_change(self):
        x = self.ask("قارن مبيعات يناير 2026 ومارس 2026")
        self.assertEqual(x["rows"], [3, 4, 7, 8])
        self.assertEqual(x["change"], "+33.33%")

    def test_negative(self):
        self.assertEqual(self.ask("Compare last two months")["change"], "-100.00%")

    def test_switch(self):
        x = self.ask("مبيعات واتساب في Q1 2026")
        y = self.ask("طب إنستجرام بس؟", x)
        self.assertEqual(y["rows"], [4, 5])
        self.assertEqual(self.ask("طب مجمل الربح؟", y)["cents"], 17000)
        self.assertEqual(self.ask("Total sales", y)["count"], 8)

    def test_incomplete(self):
        for q in (
            "مبيعات لحد 2026",
            "مبيعات من 2026-01",
            "sales same period",
            "top 51 products",
        ):
            self.assertNotIn("cents", self.ask(q))

    def test_duplicate_names(self):
        data = read("a.csv", b"sales,product\n1,Coffee\n3,coffee")
        self.assertNotIn(
            "cents", analyze(prepare(data, data["mapping"]), "coffee sales", "en")
        )

    def test_filter_contract(self):
        from server import guided, Selection, HTTPException

        x = guided(
            DATA,
            Selection(
                metric="profit",
                start="2026-01-01",
                end="2026-03-31",
                channel="WhatsApp",
            ),
            "en",
        )
        self.assertEqual(x["cents"], 28000)
        self.assertEqual(x["rows"], [3, 6, 7])
        for data in (
            dict(channel="bad"),
            dict(start="2026-01-01"),
            dict(start="2026-02-01", end="2026-01-01"),
        ):
            with self.assertRaises(HTTPException):
                guided(DATA, Selection(metric="sales", **data), "en")
