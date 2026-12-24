import json, time, httpx
from pathlib import Path

with httpx.Client(
    base_url="http://127.0.0.1:18766",
    headers={"x-nexa": "1"},
    timeout=160,
    trust_env=False,
) as c:
    for _ in range(120):
        try:
            st = c.get("/status").json()
            if st["ready"]:
                break
        except httpx.ConnectError:
            pass
        time.sleep(1)
    else:
        raise RuntimeError("not ready")
    print(st)
    rows = []
    for q, n, p, _ in json.loads(Path("tests/holdout9.json").read_text("utf8")):
        cid = c.post("/new").raise_for_status().json()["id"]
        try:
            r = (
                c.post(
                    "/ask/" + cid,
                    json=dict(
                        text=q,
                        lang="en" if q[0].isascii() else "ar",
                        allow_templates=False,
                    ),
                )
                .raise_for_status()
                .json()
            )
            r["q"] = q
            assert r.get("copy_source") not in ("editorial", "local")
            rows.append(
                {
                    k: r.get(k)
                    for k in ["q", "answer", "status", "copy_source", "elapsed"]
                }
            )
            print(r["status"], r["answer"], flush=True)
        finally:
            c.delete("/chats/" + cid)
    Path("local/strict9.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8"
    )
