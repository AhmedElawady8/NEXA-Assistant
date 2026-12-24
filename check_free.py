"""Bilingual beta regression for new open-ended Egyptian prompts."""

import json, sys, re, time
from pathlib import Path
import httpx
from data import norm


def run(label):
    rows = []
    with httpx.Client(
        base_url="http://127.0.0.1:18766",
        timeout=190,
        headers={"x-nexa": "1"},
        trust_env=False,
    ) as c:
        for _ in range(120):
            if c.get("/status").raise_for_status().json()["ready"]:
                break
            time.sleep(1)
        else:
            raise RuntimeError("The local model is not ready")
        for q, brand, topic in json.loads(
            Path("tests/free_copy.json").read_text(encoding="utf8")
        ):
            cid = c.post("/new").raise_for_status().json()["id"]
            try:
                r = (
                    c.post("/ask/" + cid, json={"text": q, "lang": "ar"})
                    .raise_for_status()
                    .json()
                )
                s = r["answer"]
                checks = dict(
                    draft=r["status"] == "draft",
                    brand=brand in s,
                    topic=norm(topic) in norm(s),
                    numbers=re.findall(r"\d+", norm(q)) == re.findall(r"\d+", norm(s)),
                    no_offer=not re.search(
                        "خصم|مجانا|لفتره محدوده|عرض خاص|هديه مجانيه", norm(s)
                    ),
                )
                rows.append(
                    dict(
                        q=q,
                        answer=s,
                        checks=checks,
                        seconds=r["elapsed"],
                        attempts=r.get("attempts"),
                        route=r.get("copy_source", "model"),
                    )
                )
                print(
                    len(rows),
                    s[:220],
                    [k for k, v in checks.items() if not v],
                    flush=True,
                )
                Path("local", label + ".json").write_text(
                    json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8"
                )
            finally:
                c.delete("/chats/" + cid).raise_for_status()


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "free-check")
