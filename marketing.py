"""Auditable recommendations computed on the exact rows of the last analysis."""

import re
from decimal import Decimal, ROUND_HALF_UP
from collections import defaultdict
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict
from data import norm
import egyptian
import copy_editor


def review(text, lang, given):
    if not re.search(r"[ء-ي]" if lang == "ar" else r"[a-zA-Z]", text):
        return False
    clean = norm(text)
    if copy_editor.BAN.search(norm(given)) and copy_editor.OFFERS.search(clean):
        return False
    if lang == "ar" and re.search(
        r"مقربه|مقرره للطلاب|بدون خصومات|من غير اسعار|بالمصري|كمساعد ذكاء", clean
    ):
        return False
    for claim in (
        "خصم",
        "مجانا",
        "لفتره محدوده",
        "شحن مجاني",
        "discount",
        "free shipping",
        "limited time",
    ):
        if claim in clean and claim not in norm(given):
            return False
    words = re.findall(r"\w+", clean)
    chunks = [tuple(words[i : i + 4]) for i in range(len(words) - 3)]
    if len(set(chunks)) != len(chunks):
        return False
    # Ignore numbered list markers, but keep amounts, percentages and multipliers.
    facts = re.sub(r"(?m)^\s*\d{1,2}[.)]\s+", "", text)

    def numbers(s):
        return set(re.findall(r"\d+(?:[.,]\d+)?(?:\s*(?:%|٪|egp|جنيه|×))?", norm(s)))

    if numbers(facts) - numbers(given):
        return False
    if re.search(
        r"guaranteed (sales|returns|profit)|ارباح مضمونه|مبيعات مضمونه", clean
    ):
        return False
    return True


def draft(q, lang, history, generate, *, allow_templates=True):
    if lang == "ar" and allow_templates:
        local = egyptian.short_request(q)
        if local:
            return local
    given = q + " " + " ".join(m["content"] for m in history if m["role"] == "user")
    creative = (
        lang == "ar"
        and copy_editor.AD.search(norm(q))
        and not re.search("فصحي|رسمي|بالانجليزي|استراتيجيه|خطه|اسالني", norm(q))
    )
    brand = copy_editor.brief(q) if creative else ""
    item = copy_editor.english_item(q) if lang == "en" else ""
    for attempt in range(2):
        extra = (
            ""
            if not attempt
            else (
                " اكتب صياغة جديدة بالمصري من غير تكرار أو أرقام أو وعود. "
                if lang == "ar"
                else " Rewrite concisely without repeated phrases, numbers or promises."
            )
        )
        request = (
            copy_editor.prompt(q, brand, attempt)
            if creative and allow_templates
            else q + extra
        )
        if item:
            request += f' Include the exact words "{item}" once. One line only.'
        text = generate(
            request,
            lang,
            history,
        )
        original = text
        if item and (
            item not in text
            or "\n" in text
            or re.search(
                r"\b(healthy|guaranteed|best|perfect|premium|organic|durable|waterproof|sustainable|eco-friendly|recycled|certified|easy to use|crafted|designed to|keeps?|lasts?|made (?:from|of)|proven|protects?|insulated)\b",
                text,
                re.I,
            )
        ):
            continue
        if creative:
            text = copy_editor.edit_line(q, text, brand)
            if norm(text) == norm(copy_editor.grounded(q, brand) or ""):
                continue
            if not copy_editor.validate(q, text, brand):
                continue
        if review(text, lang, given):
            result = dict(status="draft", answer=text, attempts=attempt + 1)
            if text != original:
                result["copy_source"] = "edited"
            return result
    if (
        allow_templates
        and item
        and review(item, lang, q)
        and not re.search(
            r"\b(no|without|only|under|discount|price|free)\b", item, re.I
        )
    ):
        return dict(
            status="draft",
            attempts=2,
            copy_source="editorial",
            answer=f"Take a closer look at {item}.",
        )
    if creative and allow_templates:
        copy = copy_editor.grounded(q, brand)
        if copy and review(copy, lang, given):
            return dict(
                status="draft", attempts=2, copy_source="editorial", answer=copy
            )
    return dict(
        status="clarify",
        attempts=2,
        answer="المسودة ماعدّتش فحص الجودة. حدّد المنتج والجمهور أو استخدم خطة الحملة."
        if lang == "ar"
        else "Draft failed the quality check. Specify a product and audience or use Build campaign.",
    )


class Arm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    spend: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    revenue: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    orders: int = Field(ge=0, le=10000000, strict=True)


class Comparison(BaseModel):
    model_config = ConfigDict(extra="forbid")
    a: Arm
    b: Arm
    metric: Literal["roas", "cpo"]
    comparable: bool = Field(strict=True)


def compare(pair, ar):
    def t(x, y):
        return x if ar else y

    def rounded(x):
        return x.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)

    cards = []
    scores = []
    for name, r in zip("AB", [pair.a, pair.b]):
        roas = rounded(r.revenue / r.spend)
        cpo = rounded(r.spend / r.orders) if r.orders else None
        scores.append(roas if pair.metric == "roas" else cpo)
        cost = f"{cpo:,.2f} EGP" if cpo is not None else t("غير معرّفة", "undefined")
        cards.append(
            (
                name,
                f"ROAS {roas:,.2f}×  ·  " + t("تكلفة الطلب ", "Cost per order ") + cost,
            )
        )
    label = (
        t("العائد على الإنفاق الإعلاني", "Return on ad spend")
        if pair.metric == "roas"
        else t("تكلفة الطلب", "Cost per order")
    )
    if not pair.comparable:
        title = t(
            "وحّد فترة القياس وطريقة الإسناد قبل المقارنة",
            "Align periods and attribution before comparing",
        )
    elif None in scores:
        title = t(
            "مفيش طلبات في إحدى النسختين، المقارنة غير متاحة",
            "Zero orders in at least one variant. Cannot compare costs",
        )
    elif scores[0] == scores[1]:
        title = t("تعادل عند دقة العرض", "Tie at displayed precision")
    else:
        lead = "AB"[scores.index((max if pair.metric == "roas" else min)(scores))]
        title = label + " · " + lead + t(" متقدمة في العينة", " leads in this sample")
    for name, r in zip("AB", [pair.a, pair.b]):
        cards.append(
            (
                t("بيانات ", "Inputs ") + name,
                t("إنفاق، إيراد منسوب، طلبات", "Spend, attributed revenue, orders")
                + f" · {r.spend:,.2f} EGP / {r.revenue:,.2f} EGP / {r.orders}",
            )
        )
    cards.append(
        (
            t("طريقة الحساب", "Calculation"),
            t(
                "العائد = الإيراد المنسوب ÷ الإنفاق. تكلفة الطلب = الإنفاق ÷ الطلبات. دي مقارنة وصفية، ما بتثبتش الربحية أو إن الإعلان سبّب المبيعات.",
                "ROAS = attributed revenue ÷ spend. Cost per order = spend ÷ orders. This descriptive comparison does not establish profitability or causation.",
            ),
        )
    )
    return dict(
        status="computed",
        answer=title,
        cards=cards,
        comparison=pair.model_dump(mode="json"),
        scores=[str(x) if x is not None else None for x in scores],
    )


class Brief(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    product: str = Field(min_length=1, max_length=80)
    audience: str = Field(min_length=1, max_length=120)
    brand: str = Field(default="", max_length=50)
    detail: str = Field(default="", max_length=100)
    goal: Literal["orders", "messages", "awareness"]
    channel: Literal["Instagram", "Facebook", "WhatsApp", "TikTok"]


def campaign(b, ar):
    p, a = b.product, b.audience

    def t(x, y):
        return x if ar else y

    creative = {
        "orders": (
            t("اطلب دلوقتي", "Order now"),
            t(
                "طلبات مؤكدة ÷ زيارات صفحة الطلب",
                "Confirmed orders ÷ visits to the order page",
            ),
            t(
                "وضح طريقة الطلب والتوصيل قبل زر الشراء.",
                "Explain ordering and delivery before the buy button.",
            ),
        ),
        "messages": (
            t("ابعتلنا سؤالك", "Message us"),
            t(
                "محادثات مؤهلة ÷ نقرات بدء المحادثة",
                "Qualified conversations ÷ clicks to start a chat",
            ),
            t(
                "اسأل عن الاحتياج وسجّل المحادثات الجادة بمعيار موحّد.",
                "Ask about the need and apply the same qualification criteria to both variants.",
            ),
        ),
        "awareness": (
            t(
                "شاركها مع حد يهمه الموضوع",
                "Share with someone who might be interested",
            ),
            t("مشاركات ÷ حسابات تم الوصول إليها", "Shares ÷ accounts reached"),
            t(
                "اعرض استخدامًا حقيقيًا للمنتج وراقب المشاركات.",
                "Show a real use case and track shares.",
            ),
        ),
    }
    cta, kpi, step = creative[b.goal]
    fmt = {
        "Instagram": t(
            "ريل قصير بلقطة استخدام واضحة", "A short Reel showing the product in use"
        ),
        "TikTok": t(
            "فيديو رأسي يبدأ بموقف يومي",
            "Vertical video opening with an everyday situation",
        ),
        "Facebook": t(
            "منشور بصورة المنتج وسؤال واحد", "A product photo with a single question"
        ),
        "WhatsApp": t(
            "رسالة قصيرة لمن وافقوا على التواصل",
            "A short message for opted-in contacts",
        ),
    }[b.channel]
    if b.channel == "WhatsApp":
        kpi = {
            "messages": t(
                "ردود مؤهلة ÷ رسائل تم تسليمها",
                "Qualified replies ÷ delivered messages",
            ),
            "awareness": t(
                "رسائل مقروءة ÷ رسائل تم تسليمها عند توفر إيصالات القراءة",
                "Read messages ÷ delivered messages where read receipts are available",
            ),
            "orders": t(
                "طلبات مؤكدة برابط تتبع ÷ رسائل تم تسليمها",
                "Confirmed orders via tracked link ÷ delivered messages",
            ),
        }[b.goal]
    label = p + (" by " + b.brand if b.brand else "")
    note = (b.detail.rstrip(".") + ". ") if b.detail else ""
    copies = (
        egyptian.versions(p, a, cta, b.brand, b.detail)
        if ar
        else [
            f"Looking for {label}? {note}{cta}.",
            f"What matters most when choosing {label}? {note}{cta}.",
        ]
    )
    cards = [
        (t("التنفيذ", "Format"), fmt + ". " + step),
        ("A", copies[0]),
        ("B", copies[1]),
        (
            t("القياس", "Measurement"),
            kpi
            + ". "
            + t(
                "قسّم الجمهور عشوائيًا لمجموعتين منفصلتين وثبّت المدة والمحتوى وغيّر الافتتاحية بس.",
                "Randomly split the audience into two separate groups. Keep timing and content fixed except for the opening.",
            ),
        ),
    ]
    return dict(
        status="draft",
        brief=b.model_dump(),
        answer=f"{p} · {b.channel} · {a}",
        cards=cards,
    )


def intent(q):
    s = norm(q)
    if re.search(
        r"\b(roas|roi|ad spend|ميزانيه|الميزانيه|budget|عائد الاعلان|عائد الاعلانات|تكلفه اكتساب العميل|اصرف كام|ادفع كام)\b",
        s,
    ):
        return "ads"
    if re.fullmatch(
        r"(?:طب |طيب |ممكن |please )?(?:توصيه تسويقيه|تنصحني بايه|اعمل ايه|اركز علي ايه|اروج لايه|اسوق لايه|اروج لانهي منتج|انهي منتج اروجله|recommend a product|marketing recommendation|what should i promote|what do you recommend|what should i do)(?: دلوقتي| بقي| next)?",
        s,
    ):
        return "product"
    if re.fullmatch(
        r"(?:طب |طيب |and )?(?:والقنوات|القنوات|انهي قناه|اروج فين|اسوق فين|اركز علي انهي قناه|توصيه للقنوات|which channel|what about channels|recommend a channel|where should i promote)",
        s,
    ):
        return "channel"


def recommend(d, mode, previous, ar):
    def t(x, y):
        return x if ar else y

    def stop(x, y):
        return dict(status="clarify", answer=t(x, y))

    if mode == "ads":
        return stop(
            "ملف المبيعات ما بيحددش الإنفاق الإعلاني ولا الإيراد المنسوب للإعلان. مقدرش أحسب العائد أو أحدد ميزانية منه.",
            "This sales file lacks ad spend and attributed revenue. I cannot infer ad returns or a budget.",
        )
    plan = previous.get("plan")
    if previous and not plan:
        return stop(
            "حدد المبيعات المطلوبة الأول عشان نطبّق التوصية على نفس الصفوف.",
            "Run a sales analysis first to establish the intended scope.",
        )
    ids = set(previous.get("rows", []))
    rows = [r for r in d["rows"] if not plan or r["row"] in ids]
    if mode not in d["columns"]:
        return stop(
            "اختار عمود المنتج أو القناة المطلوب عند رفع الملف.",
            "Map the requested product or channel column on import.",
        )
    groups = defaultdict(list)
    for r in rows:
        groups[r[mode]].append(r)
    if len(groups) < 2:
        return stop(
            "المقارنة محتاجة اختيارين على الأقل. وسّع الفلاتر واعرض المبيعات تاني.",
            "At least two options are needed. Broaden the filters and run sales again.",
        )
    if len({norm(k) for k in groups}) != len(groups):
        return stop(
            "وحّد الأسماء المتشابهة في الملف قبل المقارنة.",
            "Resolve duplicate label variants before comparing.",
        )
    gross = "cost" in d["columns"]

    def totals(rs):
        sales = sum(r["sales"] for r in rs)
        return sales, sales - sum(r["cost"] for r in rs) if gross else None

    ranked = sorted(
        [(name, *totals(rs), len(rs)) for name, rs in groups.items()],
        key=lambda g: (-(g[2] if gross else g[1]), g[0]),
    )
    name, sales, profit, n = ranked[0]
    index = 2 if gross else 1
    basis = t("مجمل الربح", "gross profit") if gross else t("المبيعات", "sales")
    value = ranked[0][index]
    tied = value == ranked[1][index]
    weak = n < 3 or any(g[3] < 3 for g in ranked)
    if value <= 0:
        decision = "hold"
        title = t("راجع الأرقام قبل الترويج", "Review the figures before promotion")
        action = t(
            "مفيش نتيجة موجبة للمقياس. راجع الأسعار والتكلفة وجودة البيانات قبل أي إنفاق.",
            "No positive result. Review pricing, costs and data quality before spending.",
        )
    elif tied or d.get("duplicates"):
        decision = "review"
        title = t("الترتيب يحتاج مراجعة", "Review the ranking")
        action = (
            t(
                "فيه صفوف محتمل تكون مكررة. راجعها قبل اختيار مرشح.",
                "Possible duplicate rows. Verify them before choosing.",
            )
            if d.get("duplicates")
            else t(
                "فيه تعادل في الصدارة. اجمع مشاهدات إضافية قبل الترجيح.",
                "The leaders are tied. Collect more observations before choosing.",
            )
        )
    else:
        decision = "test"
        title = t("مرشح للتجربة", "Candidate to test") + " · " + name
        action = (
            t(
                "جرّب افتتاحيتين لنفس المنتج على مجموعتين متشابهتين. ثبّت السعر والقناة وقارن الطلبات المؤكدة لكل زيارة.",
                "Test two hooks for the same product with comparable groups. Hold price and channel fixed. Compare confirmed orders per visit.",
            )
            if mode == "product"
            else t(
                "قارن القناة بقناة تانية بنفس العرض والمدة. سجّل الإنفاق والطلبات المنسوبة لكل قناة قبل نقل الميزانية.",
                "Compare against another channel with the same offer and duration. Track spend and attributed orders before reallocating budget.",
            )
        )
    caveat = (
        t("الترتيب تاريخي حسب ", "Historical ranking by ")
        + basis
        + t("، ومش دليل على عائد الإعلان.", ". This does not measure ad returns.")
    )
    if not gross:
        caveat += t(
            " التكلفة مش متاحة، الربحية غير معروفة.",
            " Cost unavailable. Profitability unknown.",
        )
    if weak:
        caveat += t(
            " فيه مجموعة بأقل من ٣ صفوف. قارن بحذر.",
            " At least one group has fewer than three rows. Treat this as exploratory.",
        )
    out = dict(
        status="computed",
        answer=title,
        decision=decision,
        ranking=ranked[:5],
        dimension=mode,
        cards=[
            (t("الخطوة المقترحة", "Next step"), action),
            (t("حدود البيانات", "Limitations"), caveat),
        ],
        rows=[r["row"] for r in rows],
        count=len(rows),
        bars=[],
        groups=len(groups),
        formula=t("ترتيب حسب ", "Ranked by ")
        + basis
        + (" · Σ Sales − Σ Cost" if gross else " · Σ Sales"),
        plan=plan or dict(metric="sales", filters={}, window=None, limit=None),
    )
    return out
