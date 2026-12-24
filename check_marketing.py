"""Local API smoke and evidence checks. Use NEXA_TEST_DB=1."""

import json
from pathlib import Path
import httpx


def run():
    report = []
    with httpx.Client(
        base_url="http://127.0.0.1:18766", headers={"x-nexa": "1"}, timeout=190
    ) as c:
        assert c.get("/status").json()["ready"]
        for filename, questions in [
            (
                "plans.txt",
                [
                    ("ممكن اعرف باقة Nour بكام؟", 4),
                    ("And support?", 6),
                    ("أطلس بكام؟", 1),
                    ("طب والدعم؟", 3),
                ],
            ),
            (
                "trips.txt",
                [
                    ("رحلة Dahab بكام؟", 1),
                    ("رحلة دهب هتبدأ امتى؟", 2),
                    ("سعر رحلة Luxor", 4),
                ],
            ),
            ("catalog.txt", [("سعر بيكسل", 3), ("camera Sama price", 6)]),
            (
                None,
                [
                    (
                        "اكتب سطر واحد بس بالمصري لإعلان عن قهوة لطلبة الجامعة بدون أي خصومات أو أسعار",
                        None,
                    )
                ],
            ),
            (
                None,
                [
                    (
                        "Write a single short Instagram caption for a tea shop. No discounts or prices.",
                        None,
                    )
                ],
            ),
        ]:
            cid = (
                (
                    c.post("/new")
                    if filename is None
                    else c.post(
                        "/import",
                        files={
                            "file": (filename, Path("tests", filename).read_bytes())
                        },
                    )
                )
                .raise_for_status()
                .json()["id"]
            )
            try:
                for q, n in questions:
                    out = (
                        c.post(
                            "/ask/" + cid,
                            json={"text": q, "lang": "ar" if ord(q[0]) > 127 else "en"},
                        )
                        .raise_for_status()
                        .json()
                    )
                    actual = (
                        out["excerpts"][0]["number"] if out.get("selected") else None
                    )
                    ok = actual == n if filename else out["status"] == "draft"
                    print(q, ok, out["answer"][:150], flush=True)
                    report.append(
                        dict(
                            file=filename,
                            q=q,
                            expected=n,
                            actual=actual,
                            ok=ok,
                            answer=out["answer"],
                            attempts=out.get("attempts"),
                            seconds=out["elapsed"],
                        )
                    )
            finally:
                c.delete("/chats/" + cid)
    Path("local/marketing-check.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    run()
