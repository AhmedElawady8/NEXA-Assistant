"""Live end-to-end document evaluation against an isolated local server."""

from pathlib import Path
import httpx, sys, json
from test_documents import CASES

extra = [
    ("How long do I have to send back an unopened item?", 2, "14"),
    ("When will my parcel arrive in Alexandria?", 3, "ثلاثة"),
    ("متى تنتهي صلاحية بطاقة الهدايا؟", 8, "90"),
    ("هل ينفع أدفع بتحويل بنكي؟", 5, "bank transfer"),
    ("What is needed for a damaged package?", 6, "photograph"),
    ("ما هدية العضوية المميزة في ديسمبر؟", 7, "notebook"),
    ("متى تبدأ خدمة العملاء؟", 4, "التاسعة"),
    ("كام سعر تذكرة القطار؟", None, ""),
    ("Where is the closest branch in London?", None, ""),
    ("How much does delivery cost?", None, ""),
]
fresh = [
    ("أين تقام ورشة التصوير؟", 1, "النخيل"),
    ("What time does the photography session start?", 1, "الرابعة"),
    ("هل لازم أجيب كاميرا؟", 3, "كاميرا"),
    ("كم شخص يقدر يحضر؟", 2, "عشرون"),
    ("When does registration close?", 5, "18 August"),
    ("متى يتم إرسال الشهادات؟", 4, "seven days"),
    ("Who can park on site?", 7, "instructors"),
    ("What is the instructor's name?", None, ""),
    ("هل يوجد غداء نباتي؟", None, ""),
    ("How much is the entry fee?", None, ""),
]


def run(pdf):
    c = httpx.Client(
        base_url="http://127.0.0.1:18766", headers={"x-nexa": "1"}, timeout=110
    )
    report = []
    print(c.get("/status").json(), flush=True)
    for path, questions in [
        (Path(pdf), CASES),
        (Path("tests/guide.txt"), extra),
        (Path("tests/events.txt"), fresh),
    ]:
        chat = (
            c.post("/import", files={"file": (path.name, path.read_bytes())})
            .raise_for_status()
            .json()["id"]
        )
        try:
            for q, n, term in questions:
                r = (
                    c.post(
                        "/ask/" + chat,
                        json={"text": q, "lang": "ar" if ord(q[0]) > 127 else "en"},
                    )
                    .raise_for_status()
                    .json()
                )
                hits = r.get("excerpts", [])
                if r.get("selected"):
                    assert r["answer"] == hits[0]["text"]
                rank = next(
                    (
                        i + 1
                        for i, x in enumerate(hits)
                        if x["number"] == n and term in x["text"]
                    ),
                    None,
                )
                for i, x in enumerate(hits):
                    actual = (
                        c.get(f"/source/{chat}/{r['id']}/{i}").raise_for_status().json()
                    )
                    assert (
                        actual["match"] == x["text"] and actual["number"] == x["number"]
                    )
                result = dict(
                    file=path.name,
                    question=q,
                    expected=n,
                    selected=r.get("selected", False),
                    method=r.get("method"),
                    rank=rank,
                    pages=[x["number"] for x in hits],
                    seconds=r["elapsed"],
                    mode=r.get("retrieval", "clarify"),
                )
                print(
                    len(report) + 1,
                    rank,
                    result["selected"],
                    result["pages"],
                    flush=True,
                )
                report.append(result)
        finally:
            c.delete("/chats/" + chat)
    Path("local/document-check.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    run(sys.argv[1])
