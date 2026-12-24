"""Smoke test two real model calls through the app in an isolated database."""

import json
import re
import time
import tempfile
from pathlib import Path
from fastapi.testclient import TestClient
import local_ai
import server

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        server.DB = Path(tmp) / "check.db"
        (server.ROOT / "local").mkdir(exist_ok=True)
        with TestClient(server.app, headers={"x-nexa": "1"}) as c:
            for _ in range(90):
                if local_ai.ready():
                    break
                time.sleep(1)
            if not local_ai.ready():
                raise RuntimeError("Engine failed")
            report = []
            for lang, q, pattern in [
                ("ar", "اقترح شعارًا عربيًا قصيرًا لمقهى. أجب بسطر واحد فقط.", r"[ء-ي]"),
                (
                    "en",
                    "Write a single short slogan for a coffee shop. Only one line.",
                    r"[a-zA-Z]",
                ),
            ]:
                cid = c.post("/new").json()["id"]
                r = c.post("/ask/" + cid, json={"text": q, "lang": lang})
                assert r.status_code == 200, r.text
                data = r.json()
                assert data["status"] == "draft" and re.search(pattern, data["answer"])
                report.append(data)
                print(lang, data["elapsed"], ascii(data["answer"][:160]), flush=True)
                c.delete("/chats/" + cid)
            (server.ROOT / "live-check.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
            )
