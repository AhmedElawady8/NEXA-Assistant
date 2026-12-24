"""Bounded local endurance test. Uses a temporary database. Stop other local copies first."""

import time, tempfile, threading, json, socket, argparse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from statistics import median
from math import ceil
import multiprocessing as mp
import httpx
from stress_beta import serve, gpu


def run(seconds):
    start = time.perf_counter
    out = Path("local")
    out.mkdir(exist_ok=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    info = {"target_s": seconds, "gpu_idle": gpu(), "errors": [], "snapshots": []}
    ready = mp.Event()
    with (
        tempfile.TemporaryDirectory() as tmp,
        httpx.Client(
            base_url=f"http://127.0.0.1:{port}",
            headers={"x-nexa": "1"},
            trust_env=False,
            timeout=150,
        ) as c,
    ):
        proc = mp.Process(target=serve, args=(port, tmp, ready))
        proc.start()
        delays = {}
        errors = []

        def task(label, fn):
            ts = start()
            try:
                if not fn():
                    raise ValueError("unexpected result")
            except Exception as e:
                errors.append([label, type(e).__name__, str(e)[:80]])
            finally:
                delays.setdefault(label, []).append((start() - ts) * 1000)

        def ask(cid, q, **kw):
            return (
                c.post(
                    "/ask/" + cid,
                    json=dict(text=q, lang="en" if q[0].isascii() else "ar", **kw),
                )
                .raise_for_status()
                .json()
            )

        def upload(name):
            path = Path("tests") / name
            m = (
                {"date": 0, "product": 1, "channel": 2, "sales": 3, "cost": 4}
                if name.endswith(".csv")
                else {}
            )
            return (
                c.post(
                    "/import",
                    files={"file": (name, path.read_bytes())},
                    data={"mapping": json.dumps(m)},
                )
                .raise_for_status()
                .json()["id"]
            )

        def chat():
            return c.post("/new").raise_for_status().json()["id"]

        def draft():
            cid = chat()
            try:
                r = ask(
                    cid,
                    "Write a single short English slogan for a music studio. No offers.",
                )
                return r["status"] == "draft" and len(r["answer"]) > 3
            finally:
                c.delete("/chats/" + cid).raise_for_status()

        def history():
            cid = upload("beta-store.csv")
            try:
                x = ask(cid, "Sales in Q3 2026")
                y = ask(cid, "طب واتساب بس؟")
                saved = c.get("/chats/" + cid).raise_for_status().json()
                ok = (
                    x.get("cents") == 439650
                    and y.get("cents") == 195100
                    and len(saved["messages"]) == 2
                    and y["context"] == x["id"]
                )
            finally:
                c.delete("/chats/" + cid).raise_for_status()
            return ok and c.get("/chats/" + cid).status_code == 404

        try:
            ts = start()
            while start() - ts < 120:
                try:
                    state = c.get("/status", timeout=2).json()
                    if state["ready"]:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(0.25)
            else:
                raise RuntimeError("No model")
            info["ready_s"] = round(start() - ts, 2)
            ids = [upload("beta-store.csv"), upload("studio.txt"), chat()]
            print("ready", info["ready_s"], flush=True)
            begin = start()
            epoch = time.monotonic()
            i = 0
            check = 0
            with ThreadPoolExecutor(max_workers=4) as pool:
                while start() - begin < seconds:
                    i += 1
                    jobs = [
                        (
                            "sales",
                            lambda: ask(ids[0], "Total sales").get("cents") == 449650,
                        ),
                        (
                            "source",
                            lambda: (
                                ask(ids[1], "Orion price").get("answer")
                                == "The Orion workshop price is 450 EGP."
                            ),
                        ),
                        (
                            "plan",
                            lambda: (
                                ask(
                                    ids[2],
                                    "حملة",
                                    brief=dict(
                                        product="شنط",
                                        brand="Alto",
                                        audience="موظفين",
                                        goal="messages",
                                        channel="Facebook",
                                    ),
                                )["cards"][1][1].count("Alto")
                                == 1
                            ),
                        ),
                        ("lifecycle", history),
                    ]
                    futures = [pool.submit(task, k, f) for k, f in jobs]
                    for f in futures:
                        f.result()
                    if start() - begin >= check:
                        task("generation", draft)
                        snap = dict(
                            seconds=round(start() - begin, 2),
                            cycles=i,
                            gpu_mib=gpu(),
                            errors=len(errors),
                            db_bytes=Path(tmp, "beta.sqlite").stat().st_size,
                        )
                        print(snap, flush=True)
                        info["snapshots"].append(snap)
                        (out / "soak-progress.json").write_text(
                            json.dumps(info, indent=2)
                        )
                        check += 30
                    time.sleep(min(1.5, max(0, seconds - (start() - begin))))
            info["duration_s"] = round(start() - begin, 2)
            info["cycles"] = i
            info["errors"] = errors
            info["checks"] = {
                k: dict(
                    n=len(v),
                    p50_ms=round(median(v), 1),
                    p95_ms=round(sorted(v)[ceil(len(v) * 0.95) - 1], 1),
                    max_ms=round(max(v), 1),
                )
                for k, v in delays.items()
            }
            info["saved"] = [
                len(c.get("/chats/" + cid).raise_for_status().json()["messages"])
                for cid in ids
            ]
        finally:
            ready.set()
            proc.join(15)
            if proc.is_alive():
                proc.terminate()
                proc.join()
        samples = [
            (t - epoch, (a + m) / 1048576)
            for t, a, m in json.loads(Path(tmp, "ram.json").read_text())
            if t >= epoch
        ]
        info["rss_peak_mib"] = round(max(v for t, v in samples), 1)
        info["rss_by_minute_mib"] = [
            round(median(v for t, v in samples if n <= t < n + 60), 1)
            for n in range(0, seconds, 60)
            if any(n <= t < n + 60 for t, v in samples)
        ]
        (out / "soak.json").write_text(json.dumps(info, indent=2))
        print(info["checks"], info["rss_by_minute_mib"], flush=True)
        assert not errors and info["saved"] == [i] * 3


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=600)
    args = parser.parse_args()
    if not 60 <= args.seconds <= 3600:
        parser.error("Use 60 to 3600 seconds")
    run(args.seconds)
