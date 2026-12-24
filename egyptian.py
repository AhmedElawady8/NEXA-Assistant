"""Local Egyptian ad copy for short, well-specified requests and campaign briefs."""

import re
from data import norm


# Each pair distills one buying situation into two openings. Keep the CTA fixed.
def openings(product, audience):
    p, a = norm(product), norm(audience)
    student = bool(re.search("طلبه|طلاب|جامع|مذاكر|student", a))
    work = bool(re.search("موظف|شغل|مكتب|office|work", a))
    if re.search("قهوه|بن |كوفي|coffee|اسبرسو", p):
        if student:
            return "فاضل شوية على المحاضرة الجاية؟", "السكشن خلص ولسه اليوم طويل؟"
        if work:
            return (
                "أول ميتينج خلص؟ خدلك بريك.",
                "قبل ما تفتح الإيميل، إيه رأيك في فنجان؟",
            )
        return "بتحب قهوتك سادة ولا مظبوط؟", "أول رشفة في اليوم ليها طعم تاني."
    if re.search("شنط|حقيب|backpack|bag", p):
        if student:
            return "المحاضرة خلصت ولسه وراك تمرين؟", "كتب وكشكول وزمزمية، هتشيلهم فين؟"
        if work:
            return (
                "بتنزل الشغل واللابتوب في إيدك؟",
                "كل يوم بتدوّر على مفاتيحك وسط حاجات الشغل؟",
            )
        return (
            "إيه أول حاجة بتحطها في شنطتك قبل ما تنزل؟",
            "وأنت خارج، بتحب تاخد معاك إيه؟",
        )
    if re.search("ورد|بوكيه|زهور|flower", p):
        return (
            "محتار تجيب إيه في الزيارة الجاية؟",
            "آخر مرة فرّحت حد من غير مناسبة كانت إمتى؟",
        )
    if re.search("حلويات|كيك|كوكيز|بسكوت|مخبوز|كرواسون|cookie|cake", p):
        return "عليك الحلو في لَمّة النهارده؟", "هتاخد إيه معاك وإنت رايح لصحابك؟"
    if re.search("تصوير|كاميرا|photography|camera", p):
        return (
            "كل صورة بتطلع غير اللي في بالك؟",
            "بتشوف لقطة حلوة ومش عارف تصوّرها إزاي؟",
        )
    if re.search("كورس|ورشه|دوره|course|workshop", p):
        return "بتأجّل أول خطوة كل مرة؟", "نفسك تبدأ ومش عارف تبدأ منين؟"
    if student:
        return "يومك في الجامعة زحمة؟", "عندك بريك بين المحاضرات؟"
    if work:
        return "بتبدأ يوم الشغل بإيه؟", "عندك دقيقة قبل ما ترجع لشغلك؟"
    return "بتقارن بين كذا اختيار؟", "إيه أهم حاجة بتدور عليها قبل ما تختار؟"


def versions(product, audience, cta, brand="", detail=""):
    intro = openings(product, audience)
    label = product + (" من " + brand if brand else "")
    if re.search("ورشه|كورس|دوره", norm(product)) and cta == "اطلب دلوقتي":
        cta = "احجز مكانك"
    subject = (
        f"جرّب {label}"
        if re.search("قهوه|بن |شاي|حلويات|بسكوت|كوكيز|coffee", norm(product))
        else f"شوف {label}"
    )
    if re.search("قهوه|شاي|coffee", norm(product)) and re.search(
        "طلبه|طلاب|جامع|student", norm(audience)
    ):
        subject = f"خدلك بريك مع {label}" if brand else f"خدلك بريك مع كوباية {label}"
    if re.search("ورشه|كورس|دوره|خدمه", norm(product)):
        subject = f"اعرف تفاصيل {label}"
    if norm(product) in {"شنط","شنط شغل","شنط لابتوب"}:
        subject = f"اختار من {label} اللي يناسب يومك" if brand else "شوف شنطنا واختار اللي يناسب يومك"
    if norm(product)=="كوكيز":
        subject=f"خد معاك علبة {label}"
    if norm(product) in {"بوكيه ورد","ورد"}:
        subject=f"اختار بوكيه ورد من {brand}" if brand else "اختار بوكيه ورد على ذوقك"
    message = (
        subject + "." + (f" {detail.rstrip(' .،')}." if detail else "") + f" {cta}."
    )
    return [f"{x} {message}" for x in intro]


def short_request(q):
    """Only route a simple one-line brief. Leave constraints and rewrites to the model."""
    raw = re.sub(r"[ً-ْـ]", "", q.strip(" .؟!"))
    if not re.search("إعلان|اعلان|كابشن|بوست", raw):
        return
    if re.search(
        r"[\d\n%]|بالانجليزي|بالفصحى|رسمي|هاشتاج|باسم|نسختين|خصم(?!ات)|وعد|اذكر|متكتبش|بدون ذكر|بلاش",
        raw,
    ):
        return
    raw = re.sub(
        r"(?:بدون|من غير) (?:أي |اي )?(?:خصومات|أسعار|اسعار)(?: أو أسعار| أو خصومات| ولا أسعار)?$",
        "",
        raw,
    )
    raw = re.sub(r"بالمصري|بالعامية|من فضلك", "", raw)
    raw = " ".join(raw.split())
    m = re.fullmatch(
        r"(?:اكتب(?:لي| لي)? |عايز |عاوز )?(?:سطر واحد (?:بس )?ل)?(?:إعلان|اعلان|كابشن|بوست)(?: قصير| في سطر واحد| في سطر)? (?:عن |لـ? ?)(.{2,50}?) (?:لـ? ?)(طلبة الجامعة|طلاب الجامعة|لموظفين|لطلبة|لشباب|لبنات|لأمهات|لطلاب|لمهتمين بالتصوير|لناس اللي بتحب القهوة)",
        raw,
    )
    if not m:
        return
    product, audience = m.groups()
    if re.search(r"،|[؟!]|(?:عايز|بشرط|خلي|بدون|من غير|يكون|اكتب|يقول|ممنوع)", product):
        return
    return dict(
        status="draft",
        answer=versions(
            product,
            audience,
            "ابعتلنا نجهّز طلبك" if "قهو" in product else "ابعتلنا للتفاصيل",
        )[0],
        copy_source="local",
    )
