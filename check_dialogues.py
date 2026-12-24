"""Run against a disposable NEXA server on 18766. Every group starts a fresh chat."""

import json
from pathlib import Path
import httpx


def run():
    log = []
    with httpx.Client(
        base_url="http://127.0.0.1:18766", headers={"x-nexa": "1"}, timeout=100
    ) as client:
        for fixture in ("plans", "trips", "catalog"):
            groups = json.loads(
                Path("tests/" + fixture + ".json").read_text(encoding="utf8")
            )
            for index, group in enumerate(groups):
                chat = (
                    client.post(
                        "/import",
                        files={
                            "file": (
                                fixture + ".txt",
                                Path("tests/" + fixture + ".txt").read_bytes(),
                            )
                        },
                    )
                    .raise_for_status()
                    .json()["id"]
                )
                last = None
                try:
                    for q, n, carry in group:
                        r = (
                            client.post(
                                "/ask/" + chat,
                                json={
                                    "text": q,
                                    "lang": "ar" if ord(q[0]) > 127 else "en",
                                },
                            )
                            .raise_for_status()
                            .json()
                        )
                        actual = None
                        if r.get("selected"):
                            hit = r["excerpts"][0]
                            actual = hit["number"]
                            assert hit["text"] == r["answer"]
                            assert (
                                client.get(f"/source/{chat}/{r['id']}/0")
                                .raise_for_status()
                                .json()["match"]
                                == hit["text"]
                            )
                        if r.get("context"):
                            assert r["context"] == last
                        last = r["id"]
                        log.append(
                            dict(
                                file=fixture,
                                group=index + 1,
                                q=q,
                                expected=n,
                                actual=actual,
                                expected_context=carry,
                                context=bool(r.get("context")),
                                elapsed=r["elapsed"],
                            )
                        )
                        if n != actual or carry != bool(r.get("context")):
                            print(log[-1], flush=True)
                    assert len(client.get("/chats/" + chat).json()["messages"]) == len(
                        group
                    )
                finally:
                    client.delete("/chats/" + chat).raise_for_status()
    Path("local/dialogue-check.json").write_text(
        json.dumps(log, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print(len(log), "turns checked")


if __name__ == "__main__":
    run()
