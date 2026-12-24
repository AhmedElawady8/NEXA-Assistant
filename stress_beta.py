"""Windows local benchmark. Isolated SQLite file, bounded load on loopback only."""

import ctypes, json, multiprocessing as mp, os, socket, subprocess, tempfile, time, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median
from math import ceil
import httpx


def resident(handle):
    class Counters(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_uint32), ("faults", ctypes.c_uint32)] + [
            (f"v{i}", ctypes.c_size_t) for i in range(8)
        ]

    c = Counters()
    c.cb = ctypes.sizeof(c)
    if not ctypes.windll.psapi.GetProcessMemoryInfo(
        ctypes.c_void_p(handle), ctypes.byref(c), c.cb
    ):
        raise ctypes.WinError()
    return c.v1


def serve(port, tmp, done):
    import uvicorn, server, local_ai

    server.DB = Path(tmp) / "beta.sqlite"
    instance = uvicorn.Server(
        uvicorn.Config(
            server.app, host="127.0.0.1", port=port, access_log=False, log_level="error"
        )
    )

    def monitor():
        samples = []
        while not done.wait(0.2):
            model = local_ai.process
            m = resident(int(model._handle)) if model and model.poll() is None else 0
            samples.append([time.monotonic(), resident(-1), m])
        Path(tmp, "ram.json").write_text(json.dumps(samples))
        instance.should_exit = True

    threading.Thread(target=monitor, daemon=True).start()
    instance.run()


def gpu():
    try:
        return int(
            subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-gpu=memory.used",
                    "--format=csv,noheader,nounits",
                    "-i",
                    "0",
                ],
                timeout=5,
                creationflags=subprocess.CREATE_NO_WINDOW,
            ).strip()
        )
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def run():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    samples = []
    done = mp.Event()

    def record_gpu():
        while not done.wait(1):
            samples.append(gpu())

    baseline = gpu()
    report = {"gpu_baseline_mib": baseline, "cases": []}
    with (
        tempfile.TemporaryDirectory() as tmp,
        httpx.Client(
            base_url=f"http://127.0.0.1:{port}",
            headers={"x-nexa": "1"},
            timeout=180,
            trust_env=False,
        ) as client,
    ):
        worker = mp.Process(target=serve, args=(port, tmp, done))
        t0 = time.monotonic()
        worker.start()
        watcher = threading.Thread(target=record_gpu, daemon=True)
        watcher.start()
        try:
            while time.monotonic() - t0 < 100:
                try:
                    state = client.get("/status", timeout=2).json()
                    report.setdefault("api_start_s", round(time.monotonic() - t0, 2))
                    if state["ready"]:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(0.25)
            else:
                raise RuntimeError(
                    "Local model not ready. Close other NEXA instances and install models."
                )
            report.update(
                model_ready_s=round(time.monotonic() - t0, 2), model=state["state"]
            )
            print(state, flush=True)

            def upload(name, payload, mapping={}):
                start = time.monotonic()
                result = (
                    client.post(
                        "/import",
                        files={"file": (name, payload)},
                        data={"mapping": json.dumps(mapping)},
                    )
                    .raise_for_status()
                    .json()
                )
                report.setdefault("imports_ms", {}).setdefault(name, []).append(
                    round((time.monotonic() - start) * 1000, 1)
                )
                return result["id"]

            def ask(chat, q, **kw):
                return (
                    client.post(
                        "/ask/" + chat,
                        json={
                            "text": q,
                            "lang": "ar" if ord(q[0]) > 127 else "en",
                            **kw,
                        },
                    )
                    .raise_for_status()
                    .json()
                )

            def batch(label, count, width, fn):
                def job(i):
                    start = time.perf_counter()
                    try:
                        assert fn(i), "unexpected result"
                        err = None
                    except Exception as e:
                        err = type(e).__name__ + " " + str(e)[:100]
                    return (time.perf_counter() - start) * 1000, err

                start = time.monotonic()
                with ThreadPoolExecutor(max_workers=width) as pool:
                    res = list(pool.map(job, range(count)))
                elapsed = time.monotonic() - start
                delays = sorted(t for t, e in res)
                errors = [e for t, e in res if e]
                item = dict(
                    label=label,
                    n=count,
                    parallel=width,
                    errors=len(errors),
                    example=errors[:2],
                    p50_ms=round(median(delays), 1),
                    p95_ms=round(delays[ceil(count * 0.95) - 1], 1),
                    max_ms=round(max(delays), 1),
                    per_second=round(count / elapsed, 2),
                )
                report["cases"].append(item)
                print(item, flush=True)

            mapping = {"product": 0, "sales": 1, "cost": 2}
            raw = (
                "product,sales,cost\n"
                + "".join(f"SKU{i % 12},{i + 1},1\n" for i in range(10000))
            ).encode()
            large = [upload("10000.csv", raw, mapping) for _ in range(4)]
            batch(
                "sales_10000",
                12,
                1,
                lambda i: ask(large[0], "Total sales").get("cents") == 5000500000,
            )
            batch(
                "profit_10000",
                24,
                4,
                lambda i: ask(large[i % 4], "مجمل الربح").get("cents") == 4999500000,
            )
            docs = [
                upload("studio.txt", Path("tests/studio.txt").read_bytes())
                for _ in range(4)
            ]
            batch(
                "search",
                24,
                4,
                lambda i: (
                    ask(docs[i % 4], "Orion price").get("answer")
                    == "The Orion workshop price is 450 EGP."
                ),
            )
            ids = [
                client.post("/new").raise_for_status().json()["id"] for _ in range(8)
            ]

            def brief(i):
                b = dict(
                    product="قهوة",
                    audience="طلبة الجامعة",
                    channel="Instagram",
                    goal="orders",
                    brand=f"Roast{i}",
                )
                r = ask(ids[i % 8], "خطة حملة", brief=b)
                return f"Roast{i}." in r["cards"][1][1]

            batch("brief", 80, 8, brief)
            batch(
                "history",
                32,
                4,
                lambda i: (
                    len(client.get("/chats/" + ids[i % 8]).json()["messages"]) == 10
                ),
            )
            batch(
                "model",
                4,
                2,
                lambda i: (
                    ask(
                        ids[i],
                        "Write a short slogan for a bakery in English. One line only.",
                    ).get("status")
                    == "draft"
                ),
            )
            report["elapsed_s"] = round(time.monotonic() - t0, 2)
        finally:
            done.set()
            worker.join(18)
            watcher.join(6)
            if worker.is_alive():
                worker.terminate()
                worker.join()
        ram = json.loads(Path(tmp, "ram.json").read_text())
        report["ram_mib"] = {
            key: round(max(fn(row) for row in ram) / 1048576, 1)
            for key, fn in [
                ("api_peak", lambda r: r[1]),
                ("model_peak", lambda r: r[2]),
                ("combined_peak", lambda r: r[1] + r[2]),
            ]
        }
        report["ram_samples"] = len(ram)
        report["gpu_peak_mib"] = max(
            [x for x in samples if x is not None], default=None
        )
        report["gpu_samples"] = len(samples)
        Path("local/beta-load.json").write_text(
            json.dumps(report, indent=2), encoding="utf8"
        )
        print(report["ram_mib"], report["gpu_peak_mib"])
        assert not any(c["errors"] for c in report["cases"])


if __name__ == "__main__":
    Path("local").mkdir(exist_ok=True)
    run()
