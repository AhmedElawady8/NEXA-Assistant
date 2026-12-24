"""Conservative checks and Egyptian copy editing for free-form local generation."""

import re
from data import norm

AD = re.compile(r"اعلان|كابشن|بوست|منشور|شعار|جمله|سطر|صياغه|براند|بالعاميه|بالمصري")
OFFERS = re.compile(
    r"خصم|مجانا|ببلاش|هديه مجانيه|عرض خاص|شحن مجاني|لفتره محدوده|free shipping|discount|limited time|مجاني\b"
)
BAN = re.compile(
    r"(?:من غير|بلاش|مفيش|ممنوع|بدون|لا تذكر|ما تذكرش|no |without )[^،.؟\n]{0,42}(?:خصم|عروض|سعر|اسعار|مجاني|discount|offer|price|free shipping|limited time)"
)
FORMAL = re.compile(
    r"\b(?:استمتع|اكتشف|تواصل معنا|الان|تذوق|اختر|اليك|لدينا|انطلق|فقط|معنا|تجربه فريده|قم ب|تواصلوا|احصل علي|تعلم|هل تبحث|لا تفوت)\b"
)
EGYPT = re.compile(
    r"\b(?:مش|بص|استني|خللي|خليك|معاك|ليه|ايه|ازاي|فين|امتي|عايز|بتحب|بتدور|بتفكر|محتار|بتروح|بتبدا|هتلاقي|بتنسي|بتلف|بتشرب|عشان|ابعتلنا|اسالنا|جرب|اختار|شوف|دلوقتي|خدلك|لسه|بكره|النهارده|بتاعك|مستني|ناقصك|تعالي|قولنا|قوللنا|ماتشيلش|مكانك|جربها|عاوزه|يلا|تفتكر|ابعت|بتصحى|اللي|ازاي)\b"
)


def brief(q):
    # Retain spelling from input. Quoted names can contain spaces.
    brand = re.search(
        r'(?:اسمه(?:ا)?|اسم البراند|براند|من)\s+["«]([^"»\n]{1,50})["»]', q
    )
    if not brand:
        brand = re.search(
            r"(?:اسمه(?:ا)?|اسم البراند|براند|من)\s+([A-Za-z][\w&.-]*(?: +[A-Z][\w&.-]*){0,3})",
            q,
        )
    if not brand:
        brand = re.search(
            r"(?:اسمه(?:ا)?|اسم البراند|براند|من)\s+([A-Za-z][\w&.-]*|[ء-يً-ْ]+(?:\s+ستوب)?)",
            q,
        )
    name = (
        brand[1].strip(".،")
        if brand
        and brand[1]
        not in {"غير", "فضلك", "دون", "عند", "اسمه", "اسمها", "البيت", "أجل"}
        else ""
    )
    if not name or name == "براند":
        explicit = re.search(r"اسمه(?:ا)?\s+([\w&-]+)", q)
        if explicit:
            name = explicit[1]
        elif name == "براند":
            name = ""
    return name


def validate(q, s, brand):
    z = norm(s)
    terms = norm(q)
    if re.search(
        r"\*\*|بيعا\b|أهلا بك|تجربة فريدة|تحتاج إلى|الإرهاق|^كابشن|^إعلان[:：]|مخفضة|بلاش عروض|بدون خصم|نقدم|ماذا تري|هل تحتاج|استخدم عبارة",
        s,
    ):
        return False
    if any(
        flag in z and flag not in terms
        for flag in (
            "مجاني",
            "ضمان",
            "مقاوم",
            "توصيل",
            "خصم",
            "عرض خاص",
            "مضمون",
            "حمايه كامله",
            "طبيعي 100",
        )
    ):
        return False
    unrelated = (
        "بوكيه",
        "ورد",
        "شاي",
        "قهوه",
        "عصير",
        "شمع",
        "لابتوب",
        "شنط",
        "محفظه",
        "تصليح",
        "مطعم",
        "فخار",
        "مجات",
        "عطور",
        "مكياج",
        "بيتزا",
        "ورشه",
        "ساعه يد",
        "اجنده",
        "rima",
    )
    if any(term in z and term not in terms for term in unrelated):
        return False
    if re.search(
        r"دلوقتي[؟?]$|بسعر خاص|بدون عروض|افضل|اكتب|بالعاميه|جمله واحده|سطر واحد", s
    ):
        return False
    facts = subject(q)
    if facts and "ابعتلنا " + norm(facts[0]) in z:
        return False
    if facts and norm(facts[1]) not in z:
        return False
    if facts and brand and not re.search(r"نسختين|طويل|فقرات|تفصيل", q):
        if len(s.split()) > 38 or s.count(brand) > 1:
            return False
    occasion = re.search(r"\b(?:قبل|بعد|وقت) (ال[ء-ي]+)", q)
    if occasion and norm(occasion[0]) not in z:
        return False
    if re.search(
        r"\bرشه |ترتدي محفظه|شمعا |تتناسب مع|مقربه|في انتظارك|افضل سعر|تغير حياتك|ناضج ورائع",
        z,
    ):
        return False
    if brand and not re.search(r"(?<!\w)" + re.escape(brand) + r"(?!\w)", s):
        return False
    if re.search("سطر واحد|جمله واحده", norm(q)) and "\n" in s.strip():
        return False
    if (
        re.search("هاشتاج", norm(q))
        and re.search("بدون|بلاش|من غير", norm(q))
        and "#" in s
    ):
        return False
    if re.search("ابعت|يبعت|رساله|تبعت", norm(q)) and not re.search(
        "رساله|ابعت|بعتلنا|راسلنا|كلمنا", z
    ):
        return False
    if re.search("اذكر السعر|اكتب السعر", norm(q)) and not set(
        re.findall(r"\d+", norm(q))
    ) <= set(re.findall(r"\d+", z)):
        return False
    if re.search(
        r"اهلا بكم|ايه تري|ماذا تري|تاني تاني|باسعار|مخفض|بدون التوتر|نقدم|اليوم المميز",
        z,
    ):
        return False
    if FORMAL.search(z) or not (
        EGYPT.search(z) or re.search(r"\b(?:محتاج|نفسك|بتشتغل|بتسافر|عندك)\b", z)
    ):
        return False
    if re.search(
        r"لا توجد|السعر غير|مفيش سعر|بسعر مناسب|بسرعه|بجوده|مضمون|رقم واحد|افضل|اجود|ارخص|مواعيد مؤكده|تواصل معانا الان|كموديل",
        z,
    ):
        return False
    return True


def polish(s):
    for pattern, value in [
        (r"ماذا تري|ماذا ترى", "إيه رأيك"),
        (r"هل تحتاج إلى|هل تحتاج", "محتاج"),
        (r"هل تحب", "بتحب"),
        (r"هل تفكر", "بتفكر"),
        (r"هل ترغب في", "نفسك في"),
        (r"نقدمها بسعر", "سعرها"),
        (r"تواصل معنا", "ابعتلنا"),
        (r"اكتشف", "شوف"),
        (r"اختر", "اختار"),
        (r"الآن", "دلوقتي"),
        (r"هل تبحث عن", "بتدوّر على"),
        (r"هل تريد", "عايز"),
        (r"أرسل لنا", "ابعتلنا"),
        (r"لا تفوّت", "ما تفوّتش"),
        (r"تذوّق", "جرّب"),
        (r"معنا", "معانا"),
        (r"قم بتجربة", "جرّب"),
        (r"ماذا", "إيه"),
    ]:
        s = re.sub(r"(?<!\w)" + pattern + r"(?!\w)", value, s)
    return s.strip(' \n"«»')


def prompt(q, brand, retry):
    facts = subject(q)
    if brand and facts and grounded(q, brand):
        if retry:
            return "سؤال للزبون\n" + facts[1] + " من " + brand
        return q + "\nاستخدم عبارة «" + facts[1] + " من " + brand + "» بالحرف."
    if retry:
        seed = grounded(q, brand)
        if seed:
            return (
                q
                + "\nاكتب الإعلان بس بالمصري. غيّر بداية المسودة دي بس وخلي باقي الكلام زي ما هو من غير أي شرح أو إضافات.\n"
                + seed
            )
    return (
        q
        + ("\nاسم البراند بحروفه بالضبط " + brand if brand else "")
        + (
            "\nغيّر الفكرة. اكتب كأنك بتكلم صاحبك بالمصري. اذكر المنتج والبراند بالنص. استخدم كلمات بسيطة زي «بتدور» و«ابعتلنا». ابعد عن الفصحى."
            if retry
            else "\nاكتب الإعلان بس بالمصري. لازم تذكر المنتج والاسم المكتوب. استخدم سؤال بسيط من حياة الزبون وكلمة مصرية زي «ابعتلنا» أو «دلوقتي»."
        )
    )


def edit_line(q, text, brand):
    """Keep useful generated copy and discard boilerplate after a complete question."""
    s = polish(re.sub(r"^هل تحتاج ل(?=[ء-ي])", "محتاج ", text))
    facts = subject(q)
    if not (facts and brand and s):
        return s
    if "؟" in s:
        first, rest = s.split("؟", 1)
        if (
            brand in first
            and norm(facts[1]) in norm(first)
            and (brand in rest or rest.strip().startswith(("نقدم", "تقدم", "خصم")))
        ):
            s = first + "؟"
    if (
        not validate(q, s, brand)
        and re.search("رسالة|يبعت|تبعت", q)
        and not re.search("رسالة|ابعت|بعتلنا", s)
        and brand in s
    ):
        s += " ابعتلنا رسالة."
    if brand in s and norm(facts[1]) in norm(s):
        # Move an explicit customer situation into the opening instead of
        # repeating it after the brand. Only use words from the brief.
        audience = re.search(r"للناس اللي ([^،.؟!\n]{2,52})", q)
        moved = False
        if (
            audience
            and audience[0] in details(q)
            and s.startswith(("محتاج ", "بتدوّر على "))
        ):
            situation = audience[1]
            if situation.startswith(("بت", "عندها ")) and "؟" in s:
                situation = re.sub(r"^عندها ", "عندك ", situation)
                s = s.replace(" " + audience[0], "")
                s = re.sub(r"\s+للاستخدام في [^؟]+", "", s)
                s = (
                    situation
                    + "؟ شوف "
                    + re.sub(r"^(محتاج |بتدوّر على )", "", s).replace("؟", ".", 1)
                )
                moved = True
        for detail in details(q):
            if moved and detail == audience[0]:
                continue
            if norm(detail) not in norm(s):
                s = s.replace(brand, brand + " " + detail, 1)
        if s.endswith("؟") and not re.search(
            r"جملة واحدة|سطر واحد|بلاش دعوة|من غير دعوة|بدون دعوة|ابعت|رسالة|إيه رأيك",
            s + " " + q,
        ):
            s += " اسألنا عن التفاصيل."
    return s


def details(q):
    """Only carry verbatim short audience, occasion and venue phrases."""
    spans = re.findall(
        r"(?:\bللناس اللي [^،.؟!\n]{2,52}|\b(?:قبل|بعد|وقت) ال[ء-ي]+|\bفي ال[ء-ي]+|\bلل[ء-ي]+(?=[.،!؟]|$))",
        q,
    )
    return [
        p.strip()
        for p in spans
        if not re.search(r"بلاش|بدون|من غير|خلي|سعر|اسم|خصم|ابعت|هاشتاج|\d", p)
    ]


def english_item(q):
    if re.search(r"\b(caption|headline|ad|slogan|post)\b", q, re.I):
        item = re.search(
            r"\bfor (?:the )?([A-Z][\w&-]*(?: [\w&-]+){1,4}?)(?= (?:for|to|with|without|on|in|at) |[.,!?]|$)", q
        )
        if item:
            return item[1]
    return ""


def subject(q):
    """Extract literal product words only, never guesses from past campaigns."""
    match = re.search(
        r"(?:\bعن |\bبيبيع |\bبتبيع |\bبيعمل |\bبتعمل |\b(?:ل|ب)?ورشة )([^،.؟!\n]+)", q
    )
    if not match:
        return None
    phrase = re.split(
        r" (?:من |للناس|اسمه|اسمها|للبيت|علشان|خلي|بلاش|بالمصري|لتنظيم|بدون|على |عشان |في |مع |موجه|بسعر|قبل |بعد |وقت |وخلي|من غير)",
        match[1],
    )[0].strip()
    if (
        not phrase
        or len(phrase.split()) > 5
        or re.search(r"[#\d%]|بدون|نسختين|ممنوع|وعد|خلي|براند|اسمه|خصم", phrase)
    ):
        return None
    if "ورشة " in match[0] and not phrase.startswith("ورشة"):
        phrase = "ورشة " + phrase
    return phrase.split()[0], phrase


def grounded(q, brand):
    """Explicitly labelled editorial fallback for an identifiable offer."""
    facts = subject(q)
    if (
        not brand
        or not facts
        or re.search(
            r"نسختين|هاشتاجات مطلوبه|لا تذكر|متقولش|بدون دعوه|من غير دعوه|متذكرش|فقط عنوان|بالانجليزي|بالانجليزيه",
            norm(q),
        )
    ):
        return
    product = facts[1]
    if brand in product or len(product) < 3:
        return
    price = re.search(r"(\d+(?:[.٫]\d+)?\s*جنيه)", q)
    if re.search(r"\d", q) and not price:
        return
    location = re.search(r"\bفي (ال[ء-ي]+)(?:[.،\s]|$)", q)
    place = (
        " في " + location[1]
        if location and location[1] not in ("الشغل", "البيت", "الجامعة")
        else ""
    )
    label = product + " من " + brand
    for detail in details(q):
        if detail not in label:
            label += " " + detail
    if price and not re.search(
        r"(بلاش|بدون|من غير|لا تذكر) (?:ال)?(?:سعر|اسعار)", norm(q)
    ):
        label += " بـ" + price[1]
    if re.search("رسالة|يبعت|تبعت", q):
        text = f"ابعتلنا رسالة واسأل عن {label}."
    elif "خدمة" in product:
        text = f"محتاج {product}؟ ابعتلنا في {brand} وقولنا إيه المشكلة."
    elif "تبادل" in product:
        text = f"خلّصت كتاب وبتدوّر على غيره؟ اسألنا عن {product} في {brand}."
    elif "ورشة" in product:
        text = f"نفسك تبدأ ومش عارف منين؟ ابعتلنا واسأل عن {product} مع {brand}{place}."
    elif "شغل" in q:
        text = f"يوم الشغل زحمة؟ جرّب {label}."
    elif "للبيت" in q:
        text = f"لو بتحب تغيّر جو البيت، جرّب {label}."
    elif "عصير" in product:
        text = f"نفسك في حاجة ساقعة؟ جرّب {label}."
    elif price:
        text = f"{label}. إيه رأيك؟"
    elif "قبل " in label:
        text = f"لسه بتجهّز؟ اسألنا عن {label}."
    else:
        text = f"شوف {label} واسألنا عن التفاصيل."
    return text if validate(q, text, brand) else None
