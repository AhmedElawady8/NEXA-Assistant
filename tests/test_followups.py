from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
import json, tempfile, os
from fastapi.testclient import TestClient
from data import read, prepare
from analysis_engine import analyze
import server, answers


def doc(text):
    return read("sample.txt", text.encode())


class Followups(TestCase):
    def test_unrelated_numbers(self):
        d = doc("Lemon includes 24 seats.")
        for q in ["How much is Lemon?", "When is Lemon?", "Lemon بكام؟"]:
            self.assertFalse(answers.answer(d, q, False, {}).get("selected"), q)

    def test_metrics(self):
        raw = read("q.csv", Path(__file__).with_name("quarter.csv").read_bytes())
        d = prepare(raw, raw["mapping"])
        prev = None
        for q, cents, rows in [
            ("مبيعات واتساب في Q1 2026", 69000, [3, 6, 7]),
            ("And gross profit?", 28000, [3, 6, 7]),
            ("طب إنستجرام بس؟", 17000, [4, 5]),
            ("And costs?", 21000, [4, 5]),
            ("كل القنوات", 69000, [3, 4, 5, 6, 7, 8]),
            ("New question: total sales", 120000, list(range(2, 10))),
            ("What about WhatsApp?", 69000, [3, 6, 7]),
            ("ومجمل الربح؟", 28000, [3, 6, 7]),
        ]:
            r = analyze(d, q, "ar", prev)
            self.assertEqual((r.get("cents"), r.get("rows")), (cents, rows), q)
            prev = r["plan"]

    def test_ambiguous(self):
        d = doc("Sol costs 22 EGP.\nVenus costs 65 EGP.")
        r = answers.answer(d, "What is the price?", False, {})
        self.assertFalse(r.get("selected"))

    def test_missing(self):
        d = doc("Orchid support is available by phone.")
        for q in [
            "What is the price of Orchid?",
            "Where is Orchid?",
            "When does Orchid support start?",
            "What is the phone number for Orchid?",
            "طب سعرها؟",
        ]:
            self.assertFalse(answers.answer(d, q, False, {}).get("selected"), q)

    def test_conditions(self):
        d = doc("تحويل بنكي متاح فقط لعملاء الجملة.")
        r = answers.answer(d, "Bank transfer?", False, {})
        self.assertEqual(r["answer"], d["parts"][0][1])

    def test_conflicting(self):
        d = doc("Luna price 10 EGP\nLuna price 40 EGP")
        with (
            patch("local_ai.ready", return_value=True),
            patch("local_ai.generate", return_value="1"),
        ):
            self.assertFalse(
                answers.answer(d, "What is the Luna price?", False, {}).get("selected")
            )

    def test_context_missing(self):
        for q in ["طب سعرها؟", "And support?", "When does it start?"]:
            self.assertEqual(
                answers.answer(doc("Blue costs 1 EGP"), q, True, {})["status"],
                "clarify",
            )

    @patch.dict(os.environ, NEXA_SKIP_MODEL="1", NEXA_SKIP_SEARCH="1")
    def test_scoped_history(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(server, "DB", Path(temp) / "test.sqlite"),
            TestClient(server.app, headers={"X-Nexa": "1"}) as c,
        ):

            def upload():
                return (
                    c.post(
                        "/import",
                        files={
                            "file": (
                                "catalog.txt",
                                b"Mint price is 30 EGP.\nMint support is by email.\nBlue support by phone.",
                            )
                        },
                    )
                    .raise_for_status()
                    .json()["id"]
                )

            a, b = upload(), upload()

            def ask(cid, q):
                return (
                    c.post("/ask/" + cid, json={"text": q, "lang": "ar"})
                    .raise_for_status()
                    .json()
                )

            first = ask(a, "Mint price")
            self.assertTrue(first["selected"])
            self.assertEqual(ask(b, "والدعم؟")["status"], "clarify")
            follow = ask(a, "والدعم؟")
            self.assertEqual(follow["context"], first["id"])
            self.assertEqual(follow["answer"], "Mint support is by email.")
            self.assertEqual(
                c.get("/chats/" + a).json()["messages"][-1]["context"], first["id"]
            )
            self.assertFalse(ask(a, "What is its warranty?").get("selected"))
            self.assertEqual(ask(a, "And support?")["status"], "clarify")
