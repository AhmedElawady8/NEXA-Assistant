"""Run only against a test instance on port 18766."""

import httpx, json, time, sys, re
from pathlib import Path
from data import norm

cases = {
    "audit": [
        (
            "audit8.csv",
            [
                ("How much did we sell in September 2026?", 48900),
                ("And gross profit?", 18225),
                ("طب واتساب بس؟", 9025),
                ("Total sales", 98900),
                ("مجمل الربح كام؟", 23100),
            ],
        ),
        (
            "audit8.txt",
            [
                ("Harbor monthly price?", 1),
                ("طب كام مقعد؟", 2),
                ("How can I contact support?", 3),
                ("سعر دورة ضحى كام؟", 4),
                ("وامتى بتبدأ؟", 5),
                ("Is a certificate included?", None),
            ],
        ),
        (
            "chat",
            [
                (
                    "اكتب كابشن بالمصري عن حزام جلد من «خطوة» للناس اللي بتلبس كلاسيك.",
                    ["خطوة", "حزام جلد", "كلاسيك"],
                ),
                (
                    "اكتب سطر بالمصري عن عسل نحل من Honey Hills. السعر ١٨٠ جنيه. اذكر السعر.",
                    ["Honey Hills", "عسل نحل", "١٨٠ جنيه"],
                ),
                (
                    "اكتب إعلان بالمصري عن غسيل العربيات من برق وخلي الناس تبعت رسالة.",
                    ["برق", "غسيل العربيات", "ابعت|رسالة|بعتلنا"],
                ),
                (
                    "عايز بوست بالمصري عن تجهيز الهدايا من «ورق وورد» قبل العيد، من غير خصومات.",
                    ["ورق وورد", "تجهيز الهدايا", "قبل العيد"],
                ),
                (
                    "Write one short English caption for Kivu mugs. No discounts.",
                    ["Kivu", "mug"],
                ),
            ],
        ),
    ],
    "dev": [
        (
            "market8.csv",
            [
                ("مبيعاتنا كام؟", 166075),
                ("And gross profit?", 39050),
                ("طب على انستا بس؟", 13025),
                ("Total sales in February 2026", 86025),
                ("طب واتساب بس؟", 21025),
                ("Net profit after taxes?", None),
            ],
        ),
        (
            "classes8.txt",
            [
                ("How much does Cedar cost?", 1),
                ("وامتى بتبدأ؟", 2),
                ("What about support?", 3),
                ("سعر دورة سلمى كام؟", 4),
                ("And when does it start?", 5),
                ("رقم تليفون سلمى كام؟", None),
                ("Does Cedar include lunch?", None),
            ],
        ),
        (
            "chat",
            [
                (
                    "اكتب كابشن بالمصري عن جراب موبايل من SnapCase للناس اللي موبايلها بيقع. بلاش عروض.",
                    ["SnapCase", "جراب موبايل"],
                ),
                (
                    "عايز بوست بالمصري لبراند اسمه «بيت البن» بيبيع بن محوج. خليهم يبعتوا رسالة.",
                    ["بيت البن", "بن محوج", "رسالة|ابعت|بعتلنا"],
                ),
                (
                    "اكتب إعلان بالمصري عن تنضيف السجاد من CleanStep قبل العيد، من غير أسعار.",
                    ["CleanStep", "تنضيف السجاد", "العيد"],
                ),
                (
                    "اكتب سطر بالمصري عن علبة ألوان من ريشة. السعر ١٢٥ جنيه. اذكر السعر زي ما هو.",
                    ["ريشة", "علبة ألوان", "١٢٥ جنيه"],
                ),
                (
                    "اكتب كابشن بالمصري عن كراسي مكتب من Work Nest للناس اللي بتشتغل من البيت.",
                    ["Work Nest", "كراسي مكتب"],
                ),
                (
                    "اكتب بوست بالمصري عن تأجير فساتين من «ليلة عمر» من غير هاشتاجات.",
                    ["ليلة عمر", "تأجير فساتين"],
                ),
                (
                    "اكتب كابشن بالمصري لبراند اسمه Flow بيعمل زجاجات مياه للجيم. من غير خصومات.",
                    ["Flow", "زجاجات مياه", "جيم"],
                ),
                (
                    "اكتب إعلان بالمصري عن دروس جيتار من وتر للمبتدئين. خليهم يسألوا في رسالة.",
                    ["وتر", "دروس جيتار", "رسالة|ابعت|بعتلنا"],
                ),
                (
                    "Write a short English caption for PineBox lunch boxes. No price or discount.",
                    ["PineBox", "lunch"],
                ),
            ],
        ),
    ],
    "blind": [
        (
            "blind8.csv",
            [
                ("How much did we sell?", 62300),
                ("طب مجمل الربح؟", 12800),
                ("Instagram only?", -4000),
                ("إجمالي المبيعات في مايو 2026", 40065),
                ("And on Instagram?", 0),
                ("What was the ROAS?", None),
            ],
        ),
        (
            "blind8.txt",
            [
                ("Flint monthly price?", 4),
                ("وعدد المقاعد؟", 5),
                ("How do I contact support?", 6),
                ("باقة ياسمين بكام؟", 1),
                ("طب كام مقعد؟", 2),
                ("What is the cancellation fee?", None),
                ("فيه توصيل مجاني؟", None),
            ],
        ),
        (
            "chat",
            [
                (
                    "اكتب إعلان قصير بالمصري عن شنطة سفر من GoLight للناس اللي بتسافر كل أسبوع.",
                    ["GoLight", "شنطة سفر"],
                ),
                (
                    "اكتب بوست بالمصري عن تفصيل ستاير من «دار لون» للعرسان. بلاش خصم أو سعر.",
                    ["دار لون", "تفصيل ستاير"],
                ),
                (
                    "اكتب كابشن بالمصري عن صيانة التكييف من Cool Fix قبل الصيف. خلي العميل يبعت رسالة.",
                    ["Cool Fix", "صيانة التكييف", "الصيف", "رسالة|ابعت|بعتلنا"],
                ),
                (
                    "اكتب سطر واحد بالمصري عن حامل لابتوب من زاوية. السعر ٤٦٠ جنيه. اذكر السعر.",
                    ["زاوية", "حامل لابتوب", "٤٦٠ جنيه"],
                ),
                (
                    "اكتب بوست بالمصري لبراند اسمه Nori بيعمل ساندوتشات للطلبة. من غير هاشتاجات.",
                    ["Nori", "ساندوتشات", "طلبة|طلبه|طالب"],
                ),
                (
                    "اكتب كابشن بالمصري عن تصوير حفلات من «عين تانية» وخلي الناس تبعت رسالة.",
                    ["عين تانية", "تصوير حفلات", "رسالة|ابعت|بعتلنا"],
                ),
                (
                    "عايز إعلان بالمصري عن نباتات زينة من غصن للناس اللي عندها بلكونة صغيرة.",
                    ["غصن", "نباتات زينة", "بلكونة"],
                ),
                (
                    "اكتب كابشن بالمصري عن كورس سباحة من WaveUp للمبتدئين من غير أسعار.",
                    ["WaveUp", "كورس سباحة"],
                ),
                (
                    "Write a short headline in English for LeafWay plant pots. No offers.",
                    ["LeafWay", "pot"],
                ),
            ],
        ),
    ],
}


def run(group, label):
    out = []
    with httpx.Client(
        base_url="http://127.0.0.1:18766",
        headers={"x-nexa": "1"},
        trust_env=False,
        timeout=160,
    ) as c:
        for _ in range(120):
            try:
                if c.get("/status").json()["ready"]:
                    break
            except httpx.ConnectError:
                pass
            time.sleep(1)
        else:
            raise RuntimeError("offline")
        for name, qs in cases[group]:
            chat = name == "chat"
            if not chat:
                m = (
                    dict(date=0, product=1, channel=2, sales=3, cost=4)
                    if name.endswith(".csv")
                    else {}
                )
                cid = (
                    c.post(
                        "/import",
                        files={"file": (name, (Path("tests") / name).read_bytes())},
                        data={"mapping": json.dumps(m)},
                    )
                    .raise_for_status()
                    .json()["id"]
                )
            try:
                for q, e in qs:
                    if chat:
                        cid = c.post("/new").raise_for_status().json()["id"]
                    lang = "en" if q[0].isascii() else "ar"
                    resp = c.post("/ask/" + cid, json={"text": q, "lang": lang})
                    r = resp.json()
                    if chat:
                        c.delete("/chats/" + cid).raise_for_status()
                    s = r.get("answer", "")
                    if chat:
                        a = [t for t in e if not re.search(norm(t), norm(s))]
                        ok = (
                            not a
                            and r.get("status") == "draft"
                            and re.findall(r"\d+", q) == re.findall(r"\d+", s)
                            and not re.search(
                                "خصم|مجانا|عرض خاص|#|discount|free shipping", s.lower()
                            )
                        )
                        if lang == "en" and re.search(
                            r"keep.*(?:hot|cold)|sustainable|waterproof|organic|healthy|certified",
                            s,
                            re.I,
                        ):
                            ok = False
                    elif m:
                        a = r.get("cents")
                        ok = a == e and bool(s)
                    else:
                        a = r["excerpts"][0]["number"] if r.get("selected") else None
                        ok = (
                            a == e
                            and bool(s)
                            and (
                                not a
                                or c.get(f"/source/{cid}/{r['id']}/0").json()["match"]
                                == s
                            )
                        )
                    row = dict(
                        file=name,
                        q=q,
                        lang=lang,
                        expected=e,
                        actual=a,
                        answer=s,
                        passed=ok,
                        route=r.get(
                            "copy_source",
                            "model" if r.get("attempts") else r.get("status"),
                        ),
                        seconds=r.get("elapsed"),
                        status=resp.status_code,
                    )
                    out.append(row)
                    print(len(out), ok, a, row["route"], s[:110], flush=True)
                    Path("local", label + ".json").write_text(
                        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8"
                    )
            finally:
                if not chat:
                    c.delete("/chats/" + cid)


if __name__ == "__main__":
    run(*sys.argv[1:])
