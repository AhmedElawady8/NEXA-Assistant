"""Exercise persisted multi-turn marketing revisions through the live local API."""

import sys, re, json, time
from pathlib import Path
import httpx
from data import norm
from compare9 import cases, checks


def run(name):
    rows = []
    with httpx.Client(
        base_url="http://127.0.0.1:18766",
        headers={"x-nexa": "1"},
        trust_env=False,
        timeout=170,
    ) as client:
        for _ in range(150):
            try:
                if client.get("/status").json()["ready"]:
                    break
            except httpx.ConnectError:
                pass
            time.sleep(1)
        else:
            raise RuntimeError("Model not ready")
        print(client.get("/status").json(), flush=True)
        ids = []

        def new():
            ids.append(client.post("/new").raise_for_status().json()["id"])
            return ids[-1]

        def ask(cid, q):
            return (
                client.post("/ask/" + cid, json={"text": q, "lang": "ar"})
                .raise_for_status()
                .json()
            )

        def save(r, passed):
            rows.append(
                {
                    k: r.get(k)
                    for k in [
                        "q",
                        "answer",
                        "status",
                        "attempts",
                        "elapsed",
                        "copy_source",
                    ]
                }
            )
            rows[-1].update(
                passed=bool(passed and r["status"] == "draft"),
                context=bool(r.get("context")),
            )
            print(
                len(rows),
                rows[-1]["passed"],
                r.get("copy_source", "raw"),
                r["answer"][:140],
                flush=True,
            )
            Path("local", name + ".json").write_text(
                json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8"
            )

        prev = None
        try:
            for i, (q, e) in enumerate(cases):
                if i < 10:
                    cid = new()
                if i == 3:
                    revision = cid
                if i >= 10:
                    cid = revision
                r = ask(cid, q)
                save(
                    r,
                    all(checks(i, r["answer"], e).values())
                    and (i < 10 or r.get("context") == prev),
                )
                if i == 3 or i >= 10:
                    prev = r["id"]
            previous_words = len(r["answer"].split())
            r = ask(revision, "اختصره وخليه مناسب لإنستجرام")
            save(
                r,
                r.get("context") == prev
                and "يوميات" in r["answer"]
                and len(r["answer"].split()) < previous_words
                and "نوت بوك" in r["answer"]
                and not re.search(r"سطر|\d", r["answer"]),
            )
            r = ask(
                revision,
                "موضوع جديد. اكتب كابشن بالمصري عن شال من «ليلة شتا» للناس اللي بتخرج بدري.",
            )
            save(
                r,
                not r.get("context")
                and "ليلة شتا" in r["answer"]
                and "شال" in r["answer"]
                and "يوميات" not in r["answer"],
            )
            r = ask(
                new(),
                "اكتب إعلان بالمصري عن صندوق كتب من PageDrop. السعر ١٦٠ جنيه. اذكر السعر.",
            )
            save(r, "PageDrop" in r["answer"] and "١٦٠ جنيه" in r["answer"])
            r = ask(ids[-1], "خلي السعر ٢١٠ جنيه بدل السعر القديم")
            save(
                r,
                "٢١٠ جنيه" in r["answer"]
                and "PageDrop" in r["answer"]
                and "١٦٠" not in r["answer"],
            )
            r = ask(revision, "خليه أقصر وخليهم يبعتوا رسالة.")
            save(
                r,
                "ليلة شتا" in r["answer"]
                and "PageDrop" not in r["answer"]
                and re.search("رساله|بعت", norm(r["answer"])),
            )
            print(sum(r["passed"] for r in rows), len(rows))
        finally:
            for cid in ids:
                client.delete("/chats/" + cid).raise_for_status()


if __name__ == "__main__":
    run(sys.argv[1])
