"""Real inference benchmark, kept separate from deterministic calculation tests."""

import json
import statistics
import time
from pathlib import Path

import local_ai

ROOT = Path(__file__).resolve().parent
queries = [
    ("ar", "إجمالي المبيعات كام؟", "sales"),
    ("en", "How much revenue did we earn?", "sales"),
    ("ar", "التكلفة كلها كام؟", "cost"),
    ("en", "What is the total cost?", "cost"),
    ("ar", "احسب مجمل الربح", "profit"),
    ("en", "Calculate gross profit", "profit"),
    ("ar", "أعلى منتج مبيعاً بالقيمة؟", "product"),
    ("en", "Which product leads by sales value?", "product"),
    ("ar", "صافي الربح كام؟", "unknown"),
    ("en", "What is net profit?", "unknown"),
    ("ar", "رتب قنوات البيع حسب المبيعات", "channel"),
    ("en", "Rank the sales channels", "channel"),
]


def run():
    (ROOT / "local").mkdir(exist_ok=True)
    start = time.perf_counter()
    local_ai.launch()
    if not local_ai.ready():
        raise SystemExit(
            "Engine not ready. Check local/engine.log. Stop other instances before running this test."
        )
    report = {
        "device": local_ai.state,
        "startup_seconds": round(time.perf_counter() - start, 2),
        "items": [],
    }
    for lang, q, expected in queries:
        start = time.perf_counter()
        try:
            actual = local_ai.generate(q, lang, intent=True)
        except Exception as e:
            actual = repr(e)
        elapsed = round(time.perf_counter() - start, 2)
        report["items"].append(
            dict(
                lang=lang,
                question=q,
                expected=expected,
                actual=actual,
                seconds=elapsed,
                ok=actual == expected,
            )
        )
        print(lang, expected, ascii(actual), elapsed, flush=True)
    report["correct"] = sum(i["ok"] for i in report["items"])
    report["median_seconds"] = statistics.median(
        [i["seconds"] for i in report["items"]]
    )
    (ROOT / "benchmark.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    try:
        run()
    finally:
        local_ai.close()
