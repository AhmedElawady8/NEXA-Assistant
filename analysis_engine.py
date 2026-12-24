"""Deterministic, bounded queries. Model output is never executed."""

import math
import re
from collections import Counter

from data import norm
import periods

LABELS = {
    "sales": ("إجمالي المبيعات", "Total sales"),
    "cost": ("إجمالي التكلفة", "Total cost"),
    "profit": ("مجمل الربح", "Gross profit"),
    "channel": ("المبيعات حسب القناة", "Sales by channel"),
    "product": ("المبيعات حسب المنتج", "Sales by product"),
    "month": ("المبيعات حسب الشهر", "Sales by month"),
    "compare": (
        "تغير المبيعات بين آخر شهرين متاحين",
        "Sales change between latest two recorded months",
    ),
    "summary": ("ملخص الملف", "File overview"),
}
SAFE_WORDS = set(
    norm("""
اجمالي مجموع كل كام كم قيمه بالقيمه قيمتها احسب احسبلي ما هو هي اعرض اعرضلي وريني قولي ايه
انهي انهو اي من فضلك ممكن لو سمحت المبيعات مبيعات البيع مبيعا اتباع اكثر اكتر اكبر اعلي افضل
التكلفه التكلفه تكلفه التكاليف تكاليف كلها البضاعه المباعه مجمل الربح الاجمالي ربح
المنتج المنتجات منتج منتجات صنف الصنف الاصناف حسب قناه القناه القنوات قنوات منصه المنصه المنصات
للقنوات لكل تقسيم ترتيب رتب تحليل حلل الايراد الايرادات ايرادات ايراد قارن اخر شهرين بين
مقارنه تغير نمو شهري بالشهر الشهر شهريا الشهور ملخص لخص الملف البيانات كامله الكليه
علي عبر في بس فقط طب طيب و عن بتاع بتاعت بدل نفس تمام وطب وطيب لسنه عام سنه شهر يوم
خلال حتي الي لحد مع مقابل بين كمان نفس الفتره الفلتر برضه برضو برده خلال ال الارباح
period filter too also between through total sum all grand calculate compute show me what is are were was the my our of for by which
كم بلغت بلغ حقق حققت يعمل عامله عامل قد ايه عايز اعرف جابت جاب حققنا اديني عندي قيمتها بيبيع باع حققوا نوع
give tell can you get did earn earned generated bring make split across
product products item items leads top highest best selling seller sales value revenue amount
cost costs cogs goods sold gross profit file summary summarize overview give please list
breakdown per each channel channels monthly month months latest last two compare change
growth between how much and in from on via only about same again then this during
""").split()
)


def lookup(d, q, ar):
    """Rank source passages without generating unsupported paraphrases."""

    def tokens(x):
        raw = set(re.findall(r"\w+", norm(x))) - set(
            "the is a of in to what are how about and ما في عن من هو هي كم ايه الذي التي هذا هذه هل اشرح لي اذكر".split()
        )
        return {t.removeprefix("ال") if len(t) > 4 else t for t in raw}

    words = tokens(q)
    candidates = []
    df = Counter()
    for num, text in d["parts"]:
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        for i, line in enumerate(lines):
            for pos in range(0, len(line), 600):
                segment = line[pos : pos + 600]
                termset = tokens(segment)
                common = words & termset
                common.update(x for x in words if len(x) >= 3 and x in norm(segment))
                df.update(common)
                if common:
                    snippet = segment
                    if len(line) < 200 and i + 1 < len(lines):
                        snippet += (
                            "\n"
                            + "\n".join(
                                lines[i + 1 : i + 7 if len(line) < 60 else i + 2]
                            )[:300]
                        )
                    candidates.append((num, snippet, common, len(termset)))
    hits = []
    for num, snippet, common, size in candidates:
        weight = sum(1 + math.log((len(candidates) + 1) / (1 + df[x])) for x in common)
        bonus = 2 if norm(q) in norm(snippet) else 0
        hits.append((weight / (1 + size / 80) + bonus, num, snippet))
    if not hits:
        return dict(
            status="clarify",
            answer="لم أجد كلمات مطابقة. جرّب تعبيرًا من الملف."
            if ar
            else "No matching terms. Try words from the file.",
        )
    hits.sort(key=lambda t: -t[0])
    return dict(
        status="excerpt",
        answer="مقتطفات مطابقة للكلمات، راجع النص الأصلي."
        if ar
        else "Keyword matches. Check the original text.",
        excerpts=[dict(number=n, text=t[:900], unit=d["unit"]) for _, n, t in hits[:4]],
    )


def analyze(d, question, lang, prior=None):
    ar = lang == "ar"

    def say(a, b):
        return a if ar else b

    def stop(a, b):
        return dict(status="clarify", answer=say(a, b))

    if d["kind"] == "text":
        return lookup(d, question, ar)
    q = norm(question)
    if re.match(r"^(سؤال جديد|موضوع جديد|new question|start over)\b", q):
        q = re.sub(
            r"^(سؤال جديد|موضوع جديد|new question|start over)\s*[:،,]?\s*", "", q
        )
        prior = None
    q = re.sub(r"^(and|then) ", "what about ", q)
    q = re.sub(r"^(و)(مجمل|تكلفه|مبيعات|تكاليف|المنتجات|التكاليف|انستغرام)", r"و \2", q)
    rows = d["rows"]
    cols = d["columns"]
    q = re.sub(
        r"\b(والتكلفه|والمبيعات|والربح|والمتجر|والقناه|والمنتج|والمخزون|وواتساب|وانستجرام)\b",
        lambda m: "و " + m[0][1:],
        q,
    )
    q = re.sub(
        r"\bو(?=يناير|فبراير|مارس|ابريل|مايو|يونيو|يوليو|اغسطس|سبتمبر|اكتوبر|نوفمبر|ديسمبر|الربع)",
        "و ",
        q,
    )
    for i, (arabic, english) in enumerate(
        zip(
            "يناير فبراير مارس ابريل مايو يونيو يوليو اغسطس سبتمبر اكتوبر نوفمبر ديسمبر".split(),
            "january february march april may june july august september october november december".split(),
        ),
        1,
    ):
        q = re.sub(
            r"\b(?:"
            + arabic
            + "|"
            + english
            + "|"
            + english[:3]
            + r")\s+((?:19|20)\d\d)\b",
            lambda m: m[1] + f"-{i:02d}",
            q,
        )
    has = lambda pattern: bool(re.search(pattern, q))
    if has("صافي|net profit|net income"):
        return stop(
            "صافي الربح يحتاج المصروفات وباقي البنود. أقدر أحسب مجمل الربح لو التكلفة متاحة.",
            "Net profit requires expenses and other items. Try gross profit if costs are available.",
        )
    q = re.sub(r"\b(?:نسبه نمو المبيعات|sales growth rate)\b", "growth", q)
    if has(
        r"توقع|forecast|predict|why|ليه|سبب|بكره|tomorrow|quantity|وحدات|بالعدد|كميه|عدد|متوسط|average|margin|هامش|سعر|price|نسبه|%|discount|خصم|اعلان|ميزانيه|budget|customers|عميل|عملاء|orders|طلبات|median|tax|ضريب|excluding|بدون|ماعدا|except|اقل|lowest|minimum|ارخص|ارباح|امبارح|النهارده|today|yesterday|last week|الاسبوع|الشهر (ده|اللي فات)|this month|last month"
    ):
        return stop(
            "الطلب ده خارج مقاييس الملف المدعومة. جرّب المبيعات أو التكلفة أو مجمل الربح أو ترتيب المنتجات بالقيمة.",
            "Unsupported request. Try sales, cost, gross profit or product rankings by value.",
        )
    q = re.sub(r"\bمجمل ربح\b", "مجمل الربح", q)
    q = re.sub(r"\b(واتس اب|واتس آب|واتس|whats app)\b", "واتساب", q)
    top = re.search(
        r"\b(?:اعلي|اكتر|افضل|اول|top) (\d{1,3}) (?=منتج|اصناف|قنوات|product|channel|item)",
        q,
    )
    limit = None
    if top:
        limit = int(top[1])
        if not 1 <= limit <= 50:
            return stop("اختار عدد بين ١ و٥٠.", "Choose a number from 1 to 50.")
        q = q[: top.start()] + "top " + q[top.end() :]
    try:
        q, window = periods.parse(q)
    except ValueError:
        return stop(
            "راجع الفترة. مثال «من يناير 2026 إلى مارس 2026» أو «قارن 2026-01 مع 2026-03».",
            "Check the dates. Try “from January 2026 to March 2026” or “compare 2026-01 vs 2026-03”.",
        )
    if window and window["mode"] == "pair" and not has("قارن|مقارنه|compare"):
        q = "compare " + q
    filters = {}
    remainder = " " + q + " "
    aliases = {
        "whatsapp": "واتساب",
        "واتس اب": "واتساب",
        "instagram": "انستجرام",
        "انستغرام": "انستجرام",
        "store": "المتجر",
        "facebook": "فيسبوك",
    }
    for key in ["channel", "product"]:
        if key not in cols:
            continue
        values = {norm(r[key]): r[key] for r in rows}
        matches = {
            v
            for v in values
            if v and v in q and re.search(r"(?<!\w)" + re.escape(v) + r"(?!\w)", q)
        }
        for a, b in aliases.items():
            if key == "channel" and (
                " " + a + " " in remainder or " " + b + " " in remainder
            ):
                matched = {v for v in values if aliases.get(v, v) == b}
                if not matched:
                    return stop(
                        "القناة دي مش موجودة في البيانات.",
                        "This channel is absent from the file.",
                    )
                matches.update(matched)
                remainder = remainder.replace(" " + a + " ", " ").replace(
                    " " + b + " ", " "
                )
        if len(matches) > 1:
            return stop("حدد قيمة واحدة لكل فلتر.", "Select one value per filter.")
        if matches:
            filters[key] = matches.pop()
            if len({r[key] for r in rows if norm(r[key]) == filters[key]}) > 1:
                return stop(
                    "فيه أسماء متشابهة. وحّد الكتابة في الملف الأول.",
                    "Several labels normalize to the same name. Standardize the source labels first.",
                )
            remainder = remainder.replace(" " + filters[key] + " ", " ")
    clear_channel = has(r"\b(?:all channels|كل القنوات)\b")
    clear_product = has(r"\b(?:all products|كل المنتجات)\b")
    byproduct = not clear_product and has(
        r"منتج|صنف|اصناف|product|item|top seller|best seller"
    )
    bychannel = not clear_channel and has(r"قناه|القنوات|قنوات|channel|منصه|منصات")
    profit = has(r"مجمل الربح|الربح الاجمالي|gross profit")
    cost = has(r"cost|تكلف|تكاليف|cogs")
    money = has(r"مبيعات|مبيعا|sales|revenue|ايراد|بيع|اتباع")
    if "product" in filters and not has("حسب|لكل|by product|per product"):
        byproduct = False
    if "channel" in filters and not has("حسب|لكل|by channel|per channel"):
        bychannel = False
    timing = has(r"شهري|بالشهر|حسب الشهر|by month|monthly")
    comparison = has(r"قارن|مقارنه|تغير|compare|growth|نمو")
    if (
        comparison
        and not (window and window["mode"] == "pair")
        and not has("اخر شهرين|last two months|latest two|latest 2")
    ):
        return stop(
            "جرّب «قارن يناير 2026 مع مارس 2026» أو «قارن آخر شهرين».",
            "Try “Compare January 2026 vs March 2026” or “Compare last two months”.",
        )
    if (
        sum(map(bool, [cost, profit, money])) > 1
        or (cost or profit)
        and (byproduct or bychannel or timing or comparison)
        or (byproduct and bychannel)
        or (byproduct or bychannel)
        and (timing or comparison)
    ):
        return stop(
            "حدد مقياسًا واحدًا. التقسيم متاح للمبيعات فقط.",
            "Choose one metric. Breakdowns currently cover sales only.",
        )
    metric = (
        "compare"
        if comparison
        else "month"
        if timing
        else "profit"
        if profit
        else "cost"
        if cost
        else "product"
        if byproduct
        else "channel"
        if bychannel
        else "summary"
        if has("ملخص|لخص|overview|summary|summarize")
        else "sales"
        if money
        else None
    )
    follow = bool(
        prior
        and (
            ((filters or window or clear_channel or clear_product) and not metric)
            or has(
                r"^و |^طب |^طيب |what about|how about|same|again|بدل|then|نفس الفتره"
            )
        )
    )
    if follow:
        filters = {**prior["filters"], **filters}
        old_date = filters.pop("date", None)
        if not window:
            window = prior.get("window")
            if not window and old_date:
                window = periods.parse(old_date)[1]
        if not metric:
            metric = prior["metric"]
            limit = prior.get("limit")
        if clear_channel:
            filters.pop("channel", None)
        if clear_product:
            filters.pop("product", None)
    if not follow and has("نفس الفتره|same period|same filter"):
        return stop(
            "حدد الفترة أو الفلتر المطلوب.", "Specify the period or filter first."
        )
    if limit and metric not in ("product", "channel"):
        return stop("حدد المنتجات أو القنوات.", "Specify products or channels.")
    if window and window["mode"] == "pair" and metric != "compare":
        return stop(
            "ابدأ بسؤال جديد وحدد فترة واحدة.", "Start a new question with one period."
        )
    if (
        not filters
        and not window
        and has(r"\b(on|from|for|via|in|علي|عبر|بس|فقط|في|لقناه|بتاع|لمنتج)\b")
        and not has(
            "في الملف|in the file|في المبيعات|في البيانات|in sales|by value|for each"
        )
    ):
        return stop(
            "مش قادر أحدد الفلتر. اكتب الاسم زي ما هو في الملف.",
            "Unknown filter. Use the exact name from the file.",
        )
    if (
        not metric
        or set(remainder.split()) - SAFE_WORDS
        or (metric != "profit" and has("ربح|profit"))
        or (metric != "compare" and has("اخر شهرين|last two months"))
    ):
        return dict(
            status="unknown",
            answer=say(
                "اختار مقياس من الأسئلة المقترحة.",
                "Choose a metric from the suggestions.",
            ),
        )
    result = calculate(d, metric, filters, window, lang, limit)
    if follow and result.get("plan"):
        result["followup"] = True
    return result


def calculate(d, metric, filters, window, lang, limit=None):
    ar = lang == "ar"

    def say(a, b):
        return a if ar else b

    def stop(a, b):
        return dict(status="clarify", answer=say(a, b))

    rows, cols = d["rows"], d["columns"]
    required = {
        "profit": ["sales", "cost"],
        "cost": ["cost"],
        "product": ["product", "sales"],
        "channel": ["channel", "sales"],
        "month": ["date", "sales"],
        "compare": ["date", "sales"],
    }.get(metric, ["sales"])
    missing = [
        x
        for x in required + list(filters) + (["date"] if window else [])
        if x not in cols
    ]
    if missing:
        return dict(
            status="clarify",
            answer=say("عمود مطلوب غير متاح — ", "Missing column — ")
            + ", ".join(sorted(set(missing))),
        )
    selected = [
        r
        for r in rows
        if all(
            r[k].startswith(v) if k == "date" else norm(r[k]) == v
            for k, v in filters.items()
        )
    ]
    selected = periods.select(selected, window)
    if not selected:
        return stop("لا توجد صفوف مطابقة.", "No matching records.")
    total = lambda k: sum(r[k] for r in selected)
    sales = total("sales")
    amount = sales
    bars = []
    formula = "Σ " + cols["sales"]
    if metric == "profit":
        amount -= total("cost")
        formula += (
            f" − Σ {cols['cost']} = {sales / 100:,.2f} − {total('cost') / 100:,.2f}"
        )
    if metric == "cost":
        amount = total("cost")
        formula = "Σ " + cols["cost"]
    if metric == "summary":
        bars = [(LABELS["sales"][not ar], sales)]
        if "cost" in cols:
            bars.extend(
                [
                    (LABELS["cost"][not ar], total("cost")),
                    (LABELS["profit"][not ar], sales - total("cost")),
                ]
            )
        formula = say(
            "مجمل الربح = المبيعات − التكلفة عند توافرها",
            "Gross profit = sales − cost when available",
        )
    if metric in ["product", "channel", "month", "compare"]:
        groups = Counter()
        pair = metric == "compare" and window and window["mode"] == "pair"
        if pair:
            for name in window["names"]:
                lo, hi = periods.bounds(name)
                subset = [r for r in selected if lo <= r["date"] <= hi]
                if not subset:
                    return stop(
                        "إحدى الفترتين بلا بيانات. لا يمكن اعتبارها صفرًا.",
                        "One period has no records. Missing sales cannot be assumed zero.",
                    )
                groups[name] = sum(r["sales"] for r in subset)
        else:
            for r in selected:
                groups[
                    r["date"][:7] if metric in ("month", "compare") else r[metric]
                ] += r["sales"]
        bars = (
            sorted(groups.items())
            if metric in ("month", "compare")
            else groups.most_common()
        )
        if metric == "compare":
            if len(bars) < 2:
                return stop("يلزم شهران على الأقل.", "At least two months required.")
            bars = bars[-2:]
            prev, last = bars[0][1], bars[1][1]
            amount = last - prev
            months = {m for m, _ in bars}
            if not pair:
                selected = [r for r in selected if r["date"][:7] in months]
            formula = f"{last / 100:,.2f} − {prev / 100:,.2f} · " + (
                f"{amount / prev:+.2%}"
                if prev
                else say(
                    "النسبة غير معرفة لأن الأساس صفر",
                    "Rate undefined because baseline is zero",
                )
            )
            formula += say(" · الفترات قد تكون جزئية", " · Periods may be partial")
        else:
            formula += say(" بحسب ", " grouped by ") + (cols.get(metric) or "YYYY-MM")
    fmt = lambda n: (
        f"{n // 100:,}.{n % 100:02}" if n >= 0 else f"−{(-n) // 100:,}.{(-n) % 100:02}"
    )
    answer = LABELS[metric][not ar]
    if metric == "compare" and pair:
        answer = say("تغير المبيعات من الأقدم للأحدث", "Sales change, earlier to later")
    if limit:
        answer += say(" · أول ", " · Top ") + str(limit)
    if metric in ("channel", "product"):
        leaders = [k for k, v in bars if v == bars[0][1]]
        answer += (
            " · "
            + say("الأعلى بالقيمة", "Top by value")
            + " — "
            + ", ".join(leaders[:5])
            + (" …" if len(leaders) > 5 else "")
            + " · "
            + fmt(bars[0][1])
            + " EGP"
        )
    else:
        answer += (
            (" · " + LABELS["sales"][not ar] if metric == "summary" else "")
            + " · "
            + fmt(amount)
            + " EGP"
        )
    result = dict(
        status="computed",
        answer=answer,
        count=len(selected),
        formula=formula,
        plan=dict(metric=metric, filters=filters, window=window, limit=limit),
        bars=bars[: limit or 50],
        groups=len(bars),
        rows=[r["row"] for r in selected],
        cents=amount,
    )
    if metric == "compare":
        result["change"] = f"{amount / prev:+.2%}" if prev else None
    return result
