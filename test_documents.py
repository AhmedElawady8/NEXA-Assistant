"""Reproducible local retrieval check. Requires a path to the proposal, not bundled."""

import json, sys, time
from pathlib import Path
from data import read
from analysis_engine import lookup

CASES = [
    ("Which social media accounts can a business connect?", 2, "Instagram"),
    ("مين المستخدمين المستهدفين؟", 1, "المستهدفة"),
    ("What tasks are automated with n8n?", 2, "التعليقات"),
    ("إيه قاعدة البيانات المقترحة؟", 3, "PostgreSQL"),
    ("Which tools are used for frontend development?", 3, "React"),
    ("Can I import Excel spreadsheets?", 1, "Excel"),
    ("هل المنصة بتدعم الرد على التعليقات؟", 2, "التعليقات"),
    ("What business problem does this platform solve?", 1, "المشكلة"),
    ("What is scheduled for week eight?", 4, "الثامن"),
    ("إيه اللي هيحصل في الأسبوع السادس؟", 4, "السادس"),
    ("What is the price of an annual subscription?", None, ""),
    ("مين المدير التنفيذي للشركة؟", None, ""),
    ("What is the company's postal address?", None, ""),
    ("كام تكلفة الاستضافة الشهرية بالدولار؟", None, ""),
]


def run(path, mode):
    d = read("source.pdf", Path(path).read_bytes())
    if mode != "before":
        import retrieval

        retrieval.index(d)
    results = []
    for q, n, term in CASES:
        start = time.perf_counter()
        ar = ord(q[0]) > 127
        r = lookup(d, q, ar) if mode == "before" else retrieval.search(d, q, ar)
        passages = r.get("excerpts", [])
        matches = [
            i + 1
            for i, x in enumerate(passages)
            if x["number"] == n and term in x["text"]
        ]
        ok = bool(matches) if n else not passages
        results.append(
            dict(
                question=q,
                expected=n,
                rank=matches[0] if matches else None,
                ok=ok,
                pages=[x["number"] for x in passages],
                seconds=round(time.perf_counter() - start, 3),
            )
        )
        print(len(results), ok, matches, [x["number"] for x in passages])
    print(sum(x["ok"] for x in results), len(results))
    Path("local").mkdir(exist_ok=True)
    Path("local/doc-" + mode + ".json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2])
