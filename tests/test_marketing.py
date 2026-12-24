import os, tempfile, unittest, json, random
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import server, marketing, language
from data import read, prepare
from pydantic import ValidationError


def dataset(s):
    data = read("input.csv", s.encode())
    return prepare(data, data["mapping"])


class Strategy(unittest.TestCase):
    def test_copy_review(self):
        self.assertFalse(
            marketing.review("قهوة لطلبة الجامعة بسعر ٩٠ جنيه", "ar", "قهوة للجامعة")
        )
        self.assertFalse(
            marketing.review(
                "قهوة مقرّبة ودافئة لطلبة الجامعة، مقرّبة ودافئة لطلبة الجامعة.",
                "ar",
                "قهوة",
            )
        )
        self.assertTrue(
            marketing.review("1. Coffee to go\n2. A cup for you", "en", "Two slogans")
        )
        self.assertFalse(marketing.review("Guaranteed sales from day one", "en", "tea"))
        self.assertFalse(marketing.review("Coffee for everyone", "ar", "coffee"))
        self.assertTrue(marketing.review("قهوة بسعر ٥٠ جنيه", "ar", "القهوة 50 جنيه"))

    def test_retry(self):
        gen = iter(["Half price at 50% off", "Take a coffee break"])
        out = marketing.draft("coffee", "en", [], lambda *args: next(gen))
        self.assertEqual(out["attempts"], 2)
        self.assertEqual(out["answer"], "Take a coffee break")
        self.assertEqual(
            marketing.draft("tea", "en", [], lambda *args: "Free 99%")["status"],
            "clarify",
        )

    def test_profit_before_sales(self):
        d = dataset("product,sales,cost\nA,100,95\nB,60,40")
        r = marketing.recommend(d, "product", {}, True)
        self.assertEqual(r["ranking"], [("B", 6000, 2000, 1), ("A", 10000, 500, 1)])
        self.assertEqual(r["rows"], [2, 3])
        self.assertEqual(r["decision"], "test")

    def test_scope(self):
        d = dataset("product,sales,cost\nA,100,50\nB,90,40\nC,300,12")
        r = marketing.recommend(
            d, "product", {"plan": {"metric": "sales"}, "rows": [2, 3]}, False
        )
        self.assertEqual(r["decision"], "review")
        self.assertEqual(r["rows"], [2, 3])
        self.assertEqual(len(r["ranking"]), 2)

    def test_sales_only(self):
        d = dataset("product,sales\nA,100\nB,90")
        r = marketing.recommend(d, "product", {}, False)
        self.assertIn("Profitability unknown", r["cards"][-1][1])
        self.assertIsNone(r["ranking"][0][2])
        self.assertEqual(
            marketing.recommend(d, "channel", {}, False)["status"], "clarify"
        )

    def test_loss_and_duplicate(self):
        for lines, expected in [
            ("A,20,30\nB,10,11", "hold"),
            ("A,20,5\nA,20,5\nB,12,2", "review"),
            ("A,0,0\nB,0,0", "hold"),
        ]:
            d = dataset("product,sales,cost\n" + lines)
            self.assertEqual(
                marketing.recommend(d, "product", {}, True)["decision"], expected
            )

    def test_randomized(self):
        rng = random.Random(232)
        for _ in range(80):
            rows = [
                (rng.choice("ABCDE"), rng.randint(0, 999), rng.randint(0, 999))
                for i in range(36)
            ]
            d = dataset(
                "product,sales,cost\n" + "\n".join(f"{p},{s},{c}" for p, s, c in rows)
            )
            r = marketing.recommend(d, "product", {}, False)
            expected = {
                k: sum((s - c) * 100 for p, s, c in rows if p == k) for k, _, _ in rows
            }
            self.assertEqual({g[0]: g[2] for g in r["ranking"]}, expected)
            self.assertEqual(r["ranking"][0][2], max(expected.values()))

    def test_conflicting_names(self):
        for body in ("Noor and Nour", "Sara and Sarah", "Ahmed and Ahmad"):
            lookup = {"Noor": "نور", "Sara": "سارة", "Ahmed": "أحمد"}[body.split()[0]]
            self.assertIsNone(language.resolve(read("a.txt", body.encode()), lookup)[0])

    def test_exact_spelling(self):
        d = read("a.txt", b"Noor and Nour")
        self.assertEqual(language.resolve(d, "Noor"), ("Noor", []))
        self.assertEqual(language.resolve(d, "noorland"), ("noorland", []))

    def test_campaign_grid(self):
        for ar in (True, False):
            for goal in ("orders", "messages", "awareness"):
                for channel in ("Facebook", "Instagram", "TikTok", "WhatsApp"):
                    b = marketing.Brief(
                        product="Café",
                        audience="Local students",
                        goal=goal,
                        channel=channel,
                    )
                    r = marketing.campaign(b, ar)
                    self.assertEqual(r["brief"]["goal"], goal)
                    self.assertIn(channel, r["answer"])
                    self.assertNotEqual(r["cards"][1][1], r["cards"][2][1])
                    self.assertIn("÷", r["cards"][3][1])

    def test_comparison(self):
        a = dict(spend="100.00", revenue=480, orders=0)
        b = dict(spend=100, revenue=100, orders=3)
        pair = marketing.Comparison(a=a, b=b, metric="cpo", comparable=True)
        r = marketing.compare(pair, False)
        self.assertEqual(r["scores"], [None, "33.33"])
        self.assertNotIn("leads", r["answer"])
        pair.metric = "roas"
        self.assertEqual(marketing.compare(pair, True)["scores"], ["4.80", "1.00"])
        pair.comparable = False
        self.assertNotIn("leads", marketing.compare(pair, False)["answer"])

    def test_rounding_and_ties(self):
        a = dict(spend=200, revenue=201, orders=3)
        pair = marketing.Comparison(a=a, b=a, metric="roas", comparable=True)
        r = marketing.compare(pair, False)
        self.assertEqual(r["scores"], ["1.01", "1.01"])
        self.assertIn("Tie", r["answer"])

    def test_reject_bad_input(self):
        for k, v in [
            ("orders", -1),
            ("orders", 1.3),
            ("spend", 0),
            ("revenue", -1),
            ("revenue", "0.003"),
        ]:
            a = dict(spend=10, revenue=1, orders=1)
            a[k] = v
            with self.assertRaises(ValidationError):
                marketing.Arm(**a)

    def test_ad_guard(self):
        for q in ["احسب ROAS", "عائد الإعلان", "أصرف كام؟", "ad spend", "budget"]:
            self.assertEqual(marketing.intent(q), "ads")

    @patch.dict(os.environ, NEXA_SKIP_MODEL="1", NEXA_SKIP_SEARCH="1")
    def test_api(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(server, "DB", Path(tmp) / "t.sqlite"),
            TestClient(server.app, headers={"X-Nexa": "1"}) as c,
        ):
            f = Path(__file__).with_name("quarter.csv")
            cid = (
                c.post(
                    "/import",
                    files={"file": (f.name, f.read_bytes())},
                    data={
                        "mapping": json.dumps(
                            {
                                "product": 1,
                                "channel": 2,
                                "sales": 3,
                                "cost": 4,
                                "date": 0,
                            }
                        )
                    },
                )
                .raise_for_status()
                .json()["id"]
            )

            def ask(q):
                return c.post("/ask/" + cid, json={"text": q}).raise_for_status().json()

            for q, value in [
                ("بعنا بكام في الربع الأول 2026", 115000),
                ("طب واتساب بس؟", 69000),
                ("طب انستا بس؟", 38000),
                ("مجمل ربحنا كام", 47000),
                ("Coffee sales", 65000),
                ("مبيعات يناير 2026", 30000),
            ]:
                r = ask(q)
                self.assertEqual(r.get("cents"), value, (q, r))
            out = ask("أروّج لأنهي منتج؟")
            self.assertEqual(out["context"], r["id"])
            self.assertEqual(out["ranking"][0], ["شاي", 20000, 10000, 1])
            self.assertEqual(
                [r["row"] for r in c.get("/evidence/" + str(out["id"])).json()], [3, 4]
            )
            self.assertEqual(ask("عائد الإعلان")["status"], "clarify")
            self.assertEqual(ask("أنهي قناة؟")["status"], "clarify")
            self.assertEqual(
                c.post(
                    "/ask/" + cid,
                    json={
                        "text": "plan",
                        "brief": dict(
                            product="a", audience="b", goal="orders", channel="Facebook"
                        ),
                    },
                ).status_code,
                400,
            )
