import io, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from docx import Document
import data, retrieval, server


class EvidenceTests(unittest.TestCase):
    def test_word_order(self):
        doc = Document()
        doc.add_paragraph("Plan")
        row = doc.add_table(rows=1, cols=2).rows[0]
        row.cells[0].text = "Budget"
        row.cells[1].text = "950"
        doc.add_paragraph("Approved")
        buf = io.BytesIO()
        doc.save(buf)
        self.assertEqual(
            data.read("a.docx", buf.getvalue())["parts"],
            [(1, "Plan"), (2, "Budget | 950"), (3, "Approved")],
        )

    @patch.dict(os.environ, NEXA_SKIP_SEARCH="1")
    def test_fallback(self):
        d = data.documents(["", "Email promotion"], "line")
        retrieval.index(d)
        self.assertEqual(d["search_mode"], "keywords")
        self.assertEqual(
            retrieval.search(d, "promotion", False)["excerpts"][0]["number"], 2
        )
        self.assertEqual(retrieval.search(d, "القطارات", True)["status"], "clarify")

    @patch.dict(os.environ, NEXA_SKIP_MODEL="1", NEXA_SKIP_SEARCH="1")
    def test_source_binding(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(server, "DB", Path(temp) / "test.sqlite"),
            TestClient(server.app, headers={"X-Nexa": "1"}) as c,
        ):

            def upload():
                return (
                    c.post(
                        "/import", files={"file": ("test.txt", b"\nEmail promotion")}
                    )
                    .raise_for_status()
                    .json()["id"]
                )

            a, b = upload(), upload()
            mid = (
                c.post("/ask/" + a, json=dict(text="promotion", lang="en"))
                .raise_for_status()
                .json()["id"]
            )
            url = f"/source/{a}/{mid}/0"
            self.assertEqual(c.get(url).json()["match"], "Email promotion")
            self.assertNotIn("vectors", c.get("/chats/" + a).json())
            for wrong in (f"/source/{b}/{mid}/0", url[:-1] + "-1", url[:-1] + "1"):
                self.assertEqual(c.get(wrong).status_code, 404)
            c.delete("/chats/" + a)
            self.assertEqual(c.get(url).status_code, 404)
