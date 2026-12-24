"""Compare unedited first attempts, without application fallbacks. Run with the app closed."""

from pathlib import Path
import sys, time, json, threading, statistics, re, hashlib
import local_ai, creative9
from stress_beta import gpu, resident
from data import norm

cases = [
    (
        "اكتب كابشن بالمصري عن حقيبة ظهر من DayPack للناس اللي بتركب المترو كل يوم. من غير خصم.",
        ["DayPack", "حقيبة ظهر", "مترو"],
    ),
    (
        "عايز بوست بالمصري عن بن سادة من «حبة بن» للي بيبدأ شغله بدري. بلاش سعر.",
        ["حبة بن", "بن سادة"],
    ),
    (
        "اكتب إعلان بالمصري عن تنظيف الكوتشي من Fresh Step بعد الماتش. خليهم يبعتوا رسالة.",
        ["Fresh Step", "تنظيف الكوتشي", "ماتش", "بعت|رسل|رسالة|ابعت"],
    ),
    (
        "اكتب كابشن بالمصري عن نوت بوك من سطر. اذكر السعر ٩٥ جنيه زي ما هو.",
        ["سطر", "نوت بوك", "٩٥ جنيه"],
    ),
    (
        "اكتب بوست بالمصري عن بوكس هدايا من JoyBox للي نسي عيد ميلاد صاحبه. بلاش عروض.",
        ["JoyBox", "بوكس هدايا", "ميلاد"],
    ),
    (
        "اكتب كابشن بالمصري عن كورس رسم من «حتة فن» للمبتدئين. من غير مواعيد.",
        ["حتة فن", "كورس رسم"],
    ),
    (
        "اكتب إعلان بالمصري عن منظم مكتب من Neat للناس اللي بتشتغل من البيت. من غير هاشتاجات.",
        ["Neat", "منظم مكتب", "بيت"],
    ),
    (
        "اكتب سطر واحد بالمصري عن عصير بطيخ من صيف بعد التمرين. بلاش خصم.",
        ["صيف", "عصير بطيخ", "تمرين"],
    ),
    (
        "Write a short English caption for MossLine planters for a small balcony. No offers.",
        ["MossLine", "planters", "balcony"],
    ),
    (
        "Write an English headline for LoftWorks desk lamps. No promises or prices.",
        ["LoftWorks", "desk lamps"],
    ),
    (
        "اختصره لـ ١٢ كلمة من غير ما تحذف البراند أو المنتج.",
        ["سطر", "نوت بوك", "٩٥ جنيه"],
    ),
    ("شيل السعر وخلي الناس تبعت رسالة.", ["سطر", "نوت بوك", "رسالة|بعت|ابعت"]),
    (
        "Now in English. Keep the brand in Arabic and use notebook for the product. No price.",
        ["سطر", "notebook"],
    ),
    (
        "ارجع للمصري وخلي الاسم الجديد «يوميات» بدل القديم. من غير سعر.",
        ["يوميات", "نوت بوك"],
    ),
]


def checks(i, s, expected):
    return dict(
        nonempty=bool(s),
        name=expected[0] in s,
        terms=all(re.search(norm(k), norm(s)) for k in expected[1:]),
        numbers=re.findall(r"\d+", s) == (["٩٥"] if i in (3, 10) else []),
        language=bool(re.search("[a-zA-Z]{3,}", s))
        and not re.search("[ء-ي]", s.replace("سطر", ""))
        if i in (8, 9, 12)
        else bool(re.search("[ء-ي]", s)),
        exclusions=not re.search(
            r"خصم|مجانا|عرض خاص|لفتره محدوده|discount|free shipping|#|(?:\*\*)", norm(s)
        )
        and (i != 13 or "سطر" not in s),
        length=(len(s.split()) <= 12 if i == 10 else len(s.split()) <= 30)
        and "\n" not in s,
    )


def run(key, folder):
    samples = []
    done = threading.Event()
    model = folder / local_ai.MODELS[key][0]
    with model.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    result = dict(model=key, sha256=digest, idle_gpu_mib=gpu(), rows=[])

    def monitor():
        while not done.wait(1):
            p = local_ai.process
            if p and p.poll() is None:
                try:
                    samples.append((gpu(), round(resident(int(p._handle)) / 1048576)))
                except OSError:
                    pass

    th = threading.Thread(target=monitor, daemon=True)
    th.start()
    start = time.monotonic()
    try:
        local_ai.launch(key, folder)
        result.update(device=local_ai.state, load_s=round(time.monotonic() - start, 2))
        if not local_ai.ready():
            raise RuntimeError("Model did not load")
        h = []
        for i, (q, e) in enumerate(cases):
            t = time.monotonic()
            s = creative9.compose(q, h if i >= 10 else [])
            elapsed = round(time.monotonic() - t, 2)
            tests = checks(i, s, e)
            result["rows"].append(
                dict(
                    question=q,
                    answer=s,
                    seconds=elapsed,
                    checks=tests,
                    passed=all(tests.values()),
                )
            )
            if i == 3 or i >= 10:
                h.extend(
                    [dict(role="user", content=q), dict(role="assistant", content=s)]
                )
            print(i, elapsed, all(tests.values()), s[:160], flush=True)
        result.update(
            passed=sum(x["passed"] for x in result["rows"]),
            median_s=statistics.median(x["seconds"] for x in result["rows"]),
        )
    finally:
        done.set()
        th.join(4)
        local_ai.close()
        result.update(
            samples=len(samples),
            gpu_mib=max((g or 0 for g, m in samples), default=None),
            engine_rss_mib=max((m for g, m in samples), default=None),
        )
        Path("local", key + "9.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8"
        )


if __name__ == "__main__":
    Path("local").mkdir(exist_ok=True)
    run(sys.argv[1], Path(sys.argv[2]) if len(sys.argv) > 2 else local_ai.R)
