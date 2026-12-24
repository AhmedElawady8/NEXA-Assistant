import os
from pathlib import Path
import tempfile
from unittest import TestCase, mock
from fastapi.testclient import TestClient
import server


class Trial(TestCase):
    def test_cedar_chat(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(server, "DB", Path(tmp) / "trial.sqlite"),
            mock.patch.dict(os.environ, NEXA_SKIP_MODEL="1"),
            TestClient(server.app, headers={"x-nexa": "1"}) as c,
        ):
            path = Path(__file__).with_name("classes8.txt")
            cid = c.post("/import", files={"file": (path.name, path.read_bytes())}, data={"mapping":"{}"}).json()["id"]
            def ask(q, lang="ar"):
                return c.post("/ask/"+cid, json={"text":q, "lang":lang}).raise_for_status().json()
            first = ask("How much is the Cedar course?", "en")
            self.assertIn("475 EGP", first["answer"])
            reply = ask("وامتى بتبدأ؟")
            self.assertEqual(reply["context"], first["id"])
            self.assertEqual(reply["answer"], "Cedar starts on 12 May.")
            self.assertFalse(ask("اسم المدرس إيه؟").get("selected"))
