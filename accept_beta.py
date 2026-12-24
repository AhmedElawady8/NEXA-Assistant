"""Beta acceptance pack on a running, isolated server. Never use the normal user database."""

from pathlib import Path
import json, httpx


def run():
    results = []
    with httpx.Client(
        base_url="http://127.0.0.1:18766", headers={"x-nexa": "1"}, timeout=190
    ) as c:

        def start(name):
            if name == "chat":
                return c.post("/new").raise_for_status().json()["id"]
            path = Path("tests", name)
            mapping = (
                {"date": 0, "product": 1, "channel": 2, "sales": 3, "cost": 4}
                if path.suffix == ".csv"
                else {}
            )
            return (
                c.post(
                    "/import",
                    files={"file": (name, path.read_bytes())},
                    data={"mapping": json.dumps(mapping)},
                )
                .raise_for_status()
                .json()["id"]
            )

        def test(name, queries):
            cid = start(name)
            try:
                for q, expected in queries:
                    r = (
                        c.post(
                            "/ask/" + cid,
                            json=dict(text=q, lang="ar" if ord(q[0]) > 127 else "en"),
                        )
                        .raise_for_status()
                        .json()
                    )
                    if name == "chat":
                        actual = r["status"]
                    elif name.endswith(".csv"):
                        actual = r.get("cents")
                        if "ranking" in r:
                            actual = r["ranking"][0][:3]
                    else:
                        actual = (
                            r["excerpts"][0]["number"] if r.get("selected") else None
                        )
                        if actual:
                            assert (
                                c.get(f"/source/{cid}/{r['id']}/0")
                                .raise_for_status()
                                .json()["match"]
                                == r["answer"]
                            )
                    result = dict(
                        file=name,
                        question=q,
                        expected=expected,
                        actual=actual,
                        pass_check=actual == expected,
                        reply=r["answer"],
                        seconds=r["elapsed"],
                        route=r.get(
                            "copy_source",
                            "model" if r.get("attempts") else r.get("status"),
                        ),
                    )
                    print(q, actual == expected, r["answer"][:110], flush=True)
                    results.append(result)
            finally:
                c.delete("/chats/" + cid).raise_for_status()

        test(
            "beta-store.csv",
            [
                ("بعنا بكام في الربع الثالث 2026؟", 439650),
                ("What should I promote?", ["Matcha", 214650, 122575]),
                ("طب واتساب بس؟", 195100),
                ("And gross profit?", 109025),
                ("طيب وانستا بس؟", 118100),
                ("Total sales", 449650),
                ("مجمل ربحنا كام", 223125),
                ("احسب العائد على الإنفاق الإعلاني ROAS", None),
            ],
        )
        test(
            "beta-studio.docx",
            [
                ("Vega price", 2),
                ("When does registration close?", 3),
                ("باقة Sarah بكام؟", 4),
                ("والدعم؟", 5),
                ("What is the Vega phone number?", None),
            ],
        )
        test(
            "studio.txt",
            [
                ("What is the Orion workshop price?", 1),
                ("ورشة Maryam بكام؟", 4),
                ("ورشة مريم هتبدأ إمتى؟", 5),
                ("What is the Orion address?", None),
            ],
        )
        for q in [
            "اكتب كابشن بالمصري عن شنط للموظفين",
            "اكتب إعلان قصير عن كوكيز لطلبة الجامعة",
            "اكتب بوست عن بوكيه ورد للشباب",
            "اكتب سطر واحد بس بالمصري لإعلان عن قهوة لطلبة الجامعة بدون أي خصومات أو أسعار",
            "اكتب سطر بالمصري لبراند اسمه Luma بيبيع شمع معطر للبيت. جملة واحدة من غير وعود أو عروض.",
            "Write one short headline for a pottery studio. No prices or offers.",
        ]:
            test("chat", [(q, "draft")])
    Path("local/beta-acceptance.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print(sum(r["pass_check"] for r in results), len(results))
    if not all(r["pass_check"] for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    run()
