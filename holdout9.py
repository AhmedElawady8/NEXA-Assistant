"""Separate acceptance set with literal brand, product, context and route checks."""

import httpx
import sys, re, json
from pathlib import Path
from data import norm


def run(label):
    cases = json.loads(Path("tests/holdout9.json").read_text(encoding="utf8"))
    rows = []
    with httpx.Client(
        base_url="http://127.0.0.1:18766",
        timeout=170,
        trust_env=False,
        headers={"x-nexa": "1"},
    ) as c:
        assert c.get("/status").json()["ready"]
        for q, name, item, context in cases:
            cid = c.post("/new").raise_for_status().json()["id"]
            try:
                lang = "en" if q[0].isascii() else "ar"
                r = (
                    c.post("/ask/" + cid, json={"text": q, "lang": lang})
                    .raise_for_status()
                    .json()
                )
                text = r["answer"]
                clean = norm(text)
                checks = dict(
                    draft=r["status"] == "draft",
                    brand=name in text,
                    product=norm(item) in clean,
                    situation=bool(re.search(norm(context), clean)),
                    numbers=re.findall(r"\d+", text) == re.findall(r"\d+", q),
                    no_offer=not re.search(
                        r"خصم|مجانا|ببلاش|مضمون|discount|limited.time|free shipping",
                        clean,
                    ),
                    cta="رساله" not in norm(q)
                    or bool(re.search("بعت|راسل|رساله", clean)),
                    language=bool(re.search("[ء-ي]", text)) == (lang == "ar"),
                )
                row = dict(
                    q=q,
                    lang=lang,
                    answer=text,
                    route=r.get(
                        "copy_source", "model" if r["status"] == "draft" else "clarify"
                    ),
                    seconds=r["elapsed"],
                    checks=checks,
                    passed=all(checks.values()),
                )
                rows.append(row)
                print(row["passed"], row["route"], text, flush=True)
                Path("local", label + ".json").write_text(
                    json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8"
                )
            finally:
                c.delete("/chats/" + cid).raise_for_status()


if __name__ == "__main__":
    run(sys.argv[1])
