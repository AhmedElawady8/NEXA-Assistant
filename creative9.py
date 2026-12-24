"""Local free copy. Preserve supplied facts and separate revisions from new campaigns."""

import re
import local_ai
from data import norm

SYSTEM = """أنت كاتب إعلانات مصري. اكتب النص المطلوب فقط في سطر واحد طبيعي، 12 إلى 30 كلمة، بدون عنوان أو شرح أو تنسيق.
في العامية المصرية اكتب زي ما الناس بتتكلم في القاهرة. ابدأ بتفصيلة من يوم العميل مرتبطة بالمنتج. نوّع البداية وتجنب «محتاج» و«بتدوّر على» و«هل». اختم بفعل بسيط لو مناسب.
احتفظ باسم البراند والمنتج حرفيًا. لا تضف أي حقائق أو وعود عن الخامة أو الجودة أو الأداء أو التوصيل أو الخصومات أو المواعيد. لا تذكر أرقامًا إلا الأسعار المطلوبة بنفس الكتابة. لا تكرر التعليمات. عند تعديل النص حافظ على الحقائق واتبع آخر تعديل.
For an English request reply only in English. Keep the brand and product exactly as provided. No invented benefits, offers, prices, hashtags or claims."""


def compose(q, history=(), retry=False):
    instruction = SYSTEM
    if retry:
        instruction = (
            "اكتب إعلان بالعامية المصرية في جملة قصيرة فيها المنتج والبراند. استخدم كلمات العميل فقط. النص النهائي بس."
            if "Reply in English only." not in q
            else "Write one short ad in English. Include the name and product. Do not invent facts. Output only the final ad."
        )
    return local_ai.complete(
        dict(
            model="local",
            temperature=0.35 if not retry else 0.55,
            seed=91 if not retry else 193,
            max_tokens=144,
            chat_template_kwargs={"enable_thinking": False},
            messages=[
                dict(role="system", content=instruction),
                *history,
                dict(role="user", content=q),
            ],
        )
    )


WRITING = re.compile(
    r"(?:اعلان|كابشن|بوست|منشور|شعار|اكتب.+بالمصري|سطر بالمصري|\b(?:ad|copy|caption|headline|slogan|post)\b)"
)
EDIT = re.compile(
    r"^(?:طب |طيب |ممكن |please |now )?(?:اختصر|اقصر|خلي|غير|عدل|بدل|احذف|زود|اضف|شيل|رجع|ارجع|بلاش|بدون|نفس|بالانجليزي|بالمصري|اكتبها|اكتبه |اعملها|جرب|هات |السعر|عايزه |make |change |remove |shorten|keep |cut |switch |add |use |in english|in arabic|rewrite|translate|another |drop |without )"
)
RESET = re.compile(
    r"^(?:موضوع جديد|بدايه جديده|سؤال جديد|ابدا من جديد|new topic|new campaign|start over|reset)\b"
)
NO_PRICE = re.compile(
    r"(?:شيل|احذف|بلاش|مفيش|من غير|بدون|متكتبش|ما تذكرش|لا تذكر|ممنوع)[^،.]{0,20}(?:سعر|اسعار|تمن)|\b(?:omit|remove|drop|no|without|don't mention) (?:the )?(?:price|pricing|prices|cost)\b"
)
PRICE = re.compile(r"\d+(?:[.٫]\d+)?\s*(?:جنيه|جنية|EGP)\b", re.I)
NO_MSG = re.compile(
    r"(?:بلاش|بدون|شيل|احذف|من غير).{0,14}(?:رساله|دعوه|تواصل)|(?:no|without|remove) (?:a |the )?(?:cta|call to action|message)"
)
MESSAGE = re.compile(r"يبعت|تبعت|ابعت|رساله|يراسل|send a message|\bdm\b|message us")
DIALECT = re.compile(
    r"\b(?:محتاج|نفسك|عندك|معاك|خد|بص|مترو|تعال|جرب|خدها|خدلك|إيه|ليه|ازي|ايه|هو|منين|هت\w+|بت\w+|عايز\w*|معانا|مفيش|مات\w+|اصح\w+|لسه|شوف|خلي\w*|مش|يلا|اللي|دي|ده|ابعت\w*|اسال\w*|عليها|كده|النهارده|عشان|حاجه|فين|دلوقتي|مستني|قول\w*|كلمني|جاي|تاخد|نسيت|بكره|علشان|معندكش|جربها)\b"
)
UNSUPPORTED = re.compile(
    r"شحن مجاني|خصم|مجانا|لفتره محدوده|مضمون|توصيل|ضمان|احسن سعر|افضل سعر|جوده عاليه|عرض خاص|هديه مجانيه|طبيعي 100|مقاوم|بيحافظ علي|ببلاش|\b(?:free|premium|sustainable|eco-friendly|certified|healthy|waterproof|organic|unbreakable|perfect|guaranteed|keeps?|discount|shipping|crafted|durable|best|limited.time)\b",
    re.I,
)


def get_state(q, lang, last):
    """Store explicit user constraints. Never use assistant claims as new facts."""
    import copy_editor as editor

    z = norm(q)
    if RESET.match(z):
        last = {}
    brand = editor.brief(q) if re.search("[ء-ي]", q) else ""
    item = editor.english_item(q)
    product = editor.subject(q)
    rename = re.search(
        r'(?:الاسم الجديد|اسم البراند (?:لـ?|بقى)|الاسم (?:لـ?|بقى)|rename (?:it )?to |change (?:the )?brand to )\s*["«]?([^"»،.!\n]+)',
        q,
        re.I,
    )
    follow = bool(
        last
        and EDIT.search(z)
        and not (WRITING.search(z) and (brand and product or item))
    )
    if not follow and not WRITING.search(z):
        return None, False
    if (
        follow
        and re.search(r"منتج جديد|براند جديد|new product|different brand", z)
        and not rename
    ):
        return None, False
    state = (
        last.copy()
        if follow
        else dict(
            original=q,
            brand=brand or (item.split()[0] if item else ""),
            product=product[1] if product else "",
            item=item,
            price="",
            message=False,
            turn=0,
        )
    )
    if follow and rename:
        new = re.split(r"\s+(?:بدل|من غير|وخلي|and |instead )", rename[1].strip())[
            0
        ].strip()
        old = state["brand"]
        if new and old and len(new) <= 54:
            for field in ("original", "item"):
                state[field] = state[field].replace(old, new)
            state["brand"] = new
            state["retired"] = old
    audience = re.search(
        r"(?:خلي(?:ه|ها)? (?:موجه(?:ة)? )?|بدل الجمهور |target |make it )((?:لل|لـ|for )[^.،!\n]{3,50})",
        q,
        re.I,
    )
    if follow and audience:
        state["audience"] = audience[1]
    if NO_PRICE.search(z):
        state["price"] = ""
        state["original"] = re.sub(
            r"(?:اذكر |اكتب )?(?:السعر|سعره|سعرها)?\s*"
            + PRICE.pattern
            + r"(?: زي ما هو)?",
            "",
            state["original"],
            flags=re.I,
        )
    elif PRICE.search(q):
        state["price"] = PRICE.search(q)[0]
        state["original"] = PRICE.sub(lambda _: state["price"], state["original"])
    if NO_MSG.search(z):
        state["message"] = False
    elif MESSAGE.search(z):
        state["message"] = True
    if re.search(r"بالانجليزي|بالانجليزيه|in english|into english", z):
        lang = "en"
    elif re.search("بالمصري|للمصري|للعربي|بالعربي|in arabic|egyptian arabic", z):
        lang = "ar"
    elif follow and last.get("lang"):
        lang = last["lang"]
    elif re.search(r"[ء-ي]", q):
        lang = "ar"
    elif re.match(r"(?i)(write|draft|create|make|give)\b", q):
        lang = "en"
    alias = re.search(
        r"\buse [\"“]?([a-zA-Z][a-zA-Z -]{1,35}?)[\"”]? for the product\b", q, re.I
    )
    if follow and alias and lang == "en" and state["brand"]:
        state["item"] = state["brand"] + " " + alias[1].strip()
    state.update(lang=lang, turn=state["turn"] + 1)
    return state, follow


def constraints(state):
    brand = state["brand"]
    if state["lang"] == "ar":
        pieces = [
            "الرد بالمصري فقط.",
            "البراند بالحرف " + brand if brand else "",
            "المنتج بالنص " + state["product"] if state["product"] else "",
            "اذكر السعر " + state["price"] if state["price"] else "ممنوع ذكر السعر.",
            "اطلب إرسال رسالة." if state["message"] else "",
        ]
    else:
        pieces = [
            "Reply in English only.",
            "Keep this brand exactly: " + brand if brand else "",
            "Include " + state["item"] if state["item"] else "",
            "Price " + state["price"] if state["price"] else "Do not mention prices.",
            "Invite a message." if state["message"] else "",
        ]
    if state.get("audience"):
        pieces.append(
            ("الجمهور الجديد " if state["lang"] == "ar" else "New audience: ")
            + state["audience"]
        )
    return " ".join(x for x in pieces if x)


def valid(s, state, q):
    import copy_editor as editor

    if not s or "**" in s or "\n" in s.strip() or len(s.split()) > 38 or "#" in s:
        return False
    brand = state["brand"]
    if brand and not re.search(r"(?<!\w)" + re.escape(brand) + r"(?!\w)", s):
        return False
    if state.get("retired") and re.search(
        r"(?<!\w)" + re.escape(state["retired"]) + r"(?!\w)", s.replace(brand, "")
    ):
        return False
    clean = norm(s.replace(brand, "") if brand else s)
    if re.search(
        r"ديالك|ديما|نعطي|بدي |علاش|اللي بيعته|يا بطل|يا حبيب|فكرت جربت|عيطك|تصليح الخطا|مش بتحسش|شغل بدري|من غير مواعيد|في الدلو|خليهم|بيوصلك|بتدعم|بسلاسه|مريح|خفيف|بيحمي|يحميك|بتحافظ|طوله? النهار|طاقه فوريه|طبيعي|مضمون|مبتكر|بلا اي كلفه|متوفر|ارسلوا لي|يحتاج ل|من غير عروض|اسعار مخفضه|نقدم لك|لا حاجه|العميل|بدون مواعيد|يا راس|انا جاي|بيدك |بيعط|مكانش|بتخليك|بساوي|يا جماعه|هتقدر تحمي|(?:^| )بس بس|جايك|بيوفر|ينقذك|وصلت لي|just got|customer sent|fit perfectly|keep your|ready to go",
        clean,
    ):
        return False
    if re.search(
        r"مناسكلكم|عشان تفتح كتابك|سيبك ترتب|انت بقى|تخيل عشان|بيهديك|يمنحك|هيحمي|تحميك|كله في واحد|بتحمي|ببساطه|كويس كويس|جيني|ارسلنا|بعت لي|مبروك عليك",
        clean,
    ):
        return False
    if re.search(
        r"بسبس|بتجيبك|اخلش|بعيهم|ترابك|ازاي نزلك|مناسك|تعيط|بتتهن|مجهز|جاهز للطلب|فوق الخيال|مدهش|designed for|with ease|proven|boost your|made for|are made|built to",
        clean,
    ):
        return False
    if re.search(
        r"عيال|شوفت عايز|جرب عايز|تعال تسالني|ازاي نزلك|جواك |في متناول يدك|تساءلت|بس بس|بسبس|يقدم لك|يناسبك تماما|nutrition|insulating|designed to|designed for|leakproof|non-toxic|bpa.free|money.back|guarantee|handmade|long.lasting",
        clean,
    ):
        return False
    if len(clean.split()) > 21 or re.search(r"\b(\w+)\s+\1\b", clean):
        return False
    if re.search(
        r"\b(?:بدها|ديا|اجعل|يعايز|تبي|تانيش|يسيك|مناسبه مهمه|نزلك|سيبك ترتب|شوفت عايز|اخلشهم|مناسبك|بتهنش|ديالك|تعيطك|ترابك|بسبس|تساءلت|ايه حالك|مش عارف جيب|عندك حاجه عايزين)\b",
        clean,
    ):
        return False
    if brand and s.count(brand) > 1:
        return False
    if state["message"] and not re.search(
        r"ابعت|بعتلنا|راسلنا|رسلتلنا|\bmessage us\b|\bdm us\b|send us|send a message",
        clean,
    ):
        return False
    if state["turn"] == 1 and "عيد ميلاد" in state["original"] and "ميلاد" not in clean:
        return False
    if state["price"] and state["price"] not in s:
        return False
    if not state["price"] and re.search(
        r"\b(?:جنيه|سعر|سعره|سعرها|egp|price|costs?)\b", clean
    ):
        return False
    if re.findall(r"\d+", clean) != re.findall(r"\d+", norm(state["price"])):
        return False
    if UNSUPPORTED.search(clean) or re.search(
        r"من غير سعر|بدون سعر|بلاش|بدون خصم|مفيش سعر|ممنوع|هاشتاج|بالعاميه|بالمصري|اكتب |بدون مواعيد|اطلب ارسال|خليهم يبعت|مجهز ب|يحدث فرق|البراند بالحرف|المنتج بالنص|النص المطلوب|اذكر السعر|no price|no offer|no discount|include the exact",
        clean,
    ):
        return False
    if state["message"] and not re.search(r"رساله|بعت|راسل|\bdm\b|message", clean):
        return False
    if NO_MSG.search(norm(q)) and MESSAGE.search(clean):
        return False
    maximum = re.search(r"(\d+)\s*(?:كلمه|كلمات|words)", norm(q))
    if maximum and len(s.split()) > int(maximum[1]):
        return False
    if state["lang"] == "ar":
        if (
            not re.search("[ء-ي]", clean)
            or editor.FORMAL.search(clean)
            or not (DIALECT.search(clean) or editor.EGYPT.search(clean))
        ):
            return False
        if state["product"] and norm(state["product"]) not in norm(s):
            return False
        if re.search(
            r"^هل |نقدم لكم|تحتاج الي|يمكنك|قم |تجربه فريده|نحن|ماذا|عليك ب|جوده|الافضل|مميز جدا|لا تفوت|استمتع",
            clean,
        ):
            return False
        if state["turn"] == 1:
            for detail in editor.details(state["original"]):
                if (
                    detail.startswith(("قبل ", "بعد ", "وقت ", "في ال"))
                    and norm(detail) not in clean
                ):
                    return False
                if (
                    detail.startswith("للناس اللي")
                    and norm(detail.split()[-1]) not in clean
                ):
                    return False
        if (
            brand
            and re.search("[A-Za-z]", s.replace(brand, ""))
            and not re.search("[A-Za-z]", state["original"].replace(brand, ""))
        ):
            return False
    elif re.search("[ء-ي]", clean.replace(norm(state["price"]), "")) or not re.search(
        "[a-z]", clean
    ):
        return False
    elif state["item"] and norm(state["item"]) not in norm(s):
        return False
    return True


def scene(state):
    """Use the buyer's own phrasing for an editable, explicitly labelled fallback."""
    import copy_editor as editor

    q = state["original"]
    product, brand = state["product"], state["brand"]
    if not (brand and product) or re.search(
        "بدون دعوه|من غير دعوه|لا تذكر|متقولش|متذكرش", norm(q)
    ):
        return None
    label = product + " من " + brand
    if state["price"]:
        label += " بـ" + state["price"]
    cta = " ابعتلنا رسالة." if state["message"] else ""
    event = re.search(r"\bل(عيد [^،.؟!\n]{2,40})", q)
    if event and not re.search("بلاش|خلي|ممنوع|سعر|بدون", event[1]):
        return event[1] + " قرب؟ شوف " + label + "." + cta
    m = re.search(r"(?:للناس اللي|للي) ([^،.؟!\n]{2,58})", q)
    if m and not re.search("خلي|بلاش|سعر|مع |هاشتاج", m[1]):
        subject = m[1].strip()
        for start, end in [
            ("عندها ", "عندك "),
            ("بينام ", "بتنام "),
            ("بيبدأ ", "بتبدأ "),
            ("نسي ", "نسيت "),
            ("موبايلها ", "موبايلك "),
            ("بيركب ", "بتركب "),
            ("بيشتغل ", "بتشتغل "),
        ]:
            if subject.startswith(start):
                subject = end + subject[len(start) :]
        subject = re.sub(r"(صاحب|شغل|زميل)ه\b", r"\1ك", subject)
        if re.match(r"^(?:بت|عندك|نسيت|موبايلك)", subject):
            return subject + "؟ إيه رأيك في " + label + "؟" + cta
    if state["message"]:
        extras = " ".join(x for x in editor.details(q) if x not in label)
        return (
            "ابعتلنا رسالة واسأل عن " + label + (" " + extras if extras else "") + "."
        )
    if state["price"]:
        return label + ". إيه رأيك؟"
    return editor.grounded(q, brand)


def write(q, lang, previous, compose_fn=None, *, allow_templates=True):
    """Attempt fresh generation, then verified edits. Preserve changes across turns."""
    import marketing, copy_editor as editor

    last = previous.get("copy_memory") or {}
    state, follow = get_state(q, lang, last)
    if not state:
        return None
    if not (state["brand"] or state["product"] or follow):
        return None
    if allow_templates and not state["brand"] and not follow:
        import egyptian

        if egyptian.short_request(q):
            return None
    if re.search("فصحي|رسمي|استراتيجيه|خطه|نسختين|هاشتاجات مطلوبه|فقرات", norm(q)):
        return None
    generate = compose_fn or compose
    current = state["original"]
    request = q + "\n" + constraints(state)
    history = []
    if follow:
        prior_text = (
            previous["answer"][:340] if previous.get("status") == "draft" else ""
        )
        if last["brand"] and state["brand"] != last["brand"]:
            prior_text = prior_text.replace(last["brand"], state["brand"])
        if last["price"] and last["price"] != state["price"]:
            prior_text = prior_text.replace(last["price"], state["price"])
        if prior_text:
            history = [
                dict(role="user", content=current),
                dict(role="assistant", content=prior_text),
            ]
        else:
            request = current + "\n" + request
    attrs = dict(copy_memory=state)
    if follow and "id" in previous:
        attrs["context"] = previous["id"]

    def result(text, i, source=None):
        extra = {"copy_source": source} if source else {}
        return dict(status="draft", answer=text, attempts=i, **attrs, **extra)

    def acceptable(s):
        if (
            follow
            and previous.get("status") == "draft"
            and re.search(r"اختصر|اقصر|shorten|shorter", norm(q))
        ):
            if len(s.split()) >= len(previous["answer"].split()):
                return False
        if (
            follow
            and state.get("lang") == "en"
            and re.search(
                r"from one page|one page|sent a message|customer sent|one line", norm(s)
            )
        ):
            return False
        return (
            valid(s, state, q)
            and marketing.review(
                s, state["lang"], current + " " + q + " " + state["price"]
            )
            and not (follow and norm(s) == norm(previous["answer"]))
        )

    if (
        follow
        and state["price"]
        and last["price"]
        and state["price"] != last["price"]
        and previous.get("status") == "draft"
        and not re.search("رساله|اختصر|غير البدايه|عدل النص|rewrite|shorter", norm(q))
    ):
        corrected = previous["answer"].replace(last["price"], state["price"])
        if acceptable(corrected):
            return result(corrected, 0, "edited")
    for attempt in range(2):
        request_line = request
        if attempt and state["lang"] == "ar" and state["brand"] and state["product"]:
            request_line += (
                "\nاستخدم العبارة دي بالحرف «"
                + state["product"]
                + " من "
                + state["brand"]
                + "»."
            )
        raw = generate(request_line, history, bool(attempt))
        if acceptable(raw):
            return result(raw, attempt + 1)
        if state["lang"] == "ar" and raw:
            edited = editor.edit_line(current, raw.replace("**", ""), state["brand"])
            # Retain a complete offer when the model tacks on a redundant clause.
            if state["product"] and state["brand"]:
                label = state["product"] + " من " + state["brand"]
                intro, sep, tail = edited.partition(label)
                if (
                    sep
                    and not intro.strip()
                    and tail.lstrip().startswith(("للناس اللي", "للي "))
                ):
                    for fragment in editor.details(current):
                        if tail.strip().startswith(fragment):
                            edited = label + " " + fragment + "."
                            break
                if sep and not intro.strip() and "،" in tail and state["message"]:
                    edited = label + ". ابعتلنا رسالة."
            edited = re.sub(
                r"^(?:جرب عايزين|شوفت عايز|تعال تسألني عشان)\s+", "عايز ", edited
            )
            edited = re.sub(r"\s+في متناول يدك[.!]?$", ".", edited)
            if (
                state["message"]
                and edited.startswith("عايز ")
                and ". ابعتلنا" in edited
            ):
                edited = edited.replace(". ابعتلنا", "؟ ابعتلنا", 1)
            if (
                state["message"]
                and state["brand"]
                and state["brand"] in edited
                and not re.search("ابعت|بعتلنا|راسلنا", norm(edited))
            ):
                prefix = re.split(r"[،.؟!]\s*(?:بعت لي|إرسل|ارسل|أرسل|خليهم)", edited)[
                    0
                ]
                if not MESSAGE.search(norm(prefix)):
                    prefix = prefix.rstrip(". ")
                    edited = (
                        prefix
                        + (" " if prefix.endswith(("؟", "!")) else ". ")
                        + "ابعتلنا رسالة."
                    )
            if edited != raw and acceptable(edited):
                return result(edited, attempt + 1, "edited")
    if not allow_templates:
        return dict(
            status="clarify",
            answer="المسودتان ماعدّوش المراجعة. جرّب توضيح المنتج والموقف المطلوب، أو اسمح بالصياغة الاحتياطية."
            if state["lang"] == "ar"
            else "Neither draft passed review. Describe a specific product and situation or enable fallback copy.",
            attempts=2,
            **attrs,
        )
    if follow:
        if previous.get("status") != "draft":
            return dict(
                status="clarify",
                answer="حدّد تفاصيل الإعلان."
                if state["lang"] == "ar"
                else "Please specify the ad details.",
                attempts=2,
                **attrs,
            )
        source = previous["answer"]
        revised = (
            source.replace(last["brand"], state["brand"]) if last["brand"] else source
        )
        if last["price"] and not state["price"]:
            revised = re.sub(
                r"(?:[،,]?\s*(?:بـ?|بسعر|السعر|سعرها|سعره|for|at|price)?\s*)?"
                + re.escape(last["price"]),
                "",
                revised,
            ).strip()
        if state["price"] and last["price"]:
            revised = revised.replace(last["price"], state["price"])
        if re.search("اختصر|اقصر|shorten|shorter", norm(q)) and not state["message"]:
            chunks = re.split(r"(?<=[.!؟?])\s+", revised)
            options = [s for s in chunks if acceptable(s)]
            if options:
                revised = min(options, key=len)
        if state["message"] and not MESSAGE.search(norm(revised)):
            revised += " ابعتلنا رسالة." if state["lang"] == "ar" else " Message us."
        if acceptable(revised):
            return result(revised, 2, "edited")
        if (
            state["lang"] == "ar"
            and state["brand"]
            and state["product"]
            and re.search(r"اختصر|اقصر|shorten|shorter", norm(q))
        ):
            compact = (
                state["product"]
                + " "
                + state["brand"]
                + (" بـ" + state["price"] if state["price"] else "")
            )
            compact += "؟ ابعتلنا." if state["message"] else "، شوفه."
            if acceptable(compact):
                return result(compact, 2, "editorial")
        if state["message"] and state["lang"] == "en" and state["item"]:
            option = (
                "Message us about the "
                + state["item"]
                + (" for " + state["price"] if state["price"] else "")
                + "."
            )
            if acceptable(option):
                return result(option, 2, "editorial")
        if (
            state["message"]
            and state["lang"] == "ar"
            and state["product"]
            and state["brand"]
        ):
            label = (
                state["product"]
                + " من "
                + state["brand"]
                + (" بـ" + state["price"] if state["price"] else "")
            )
            for option in (
                "ابعتلنا رسالة واسأل عن " + label + ".",
                label + "، ابعتلنا رسالة.",
            ):
                if acceptable(option):
                    return result(option, 2, "editorial")
    elif state["lang"] == "ar":
        fallback = scene(state)
        if fallback and acceptable(fallback):
            return result(fallback, 2, "editorial")
    elif state["item"]:
        audience = re.search(
            r" for (?:a |an |the )?[^,.!?]+? for ([^,.!?]{3,50})[.!?]", current, re.I
        )
        fallback = (
            "Take a closer look at "
            + state["item"]
            + (" for " + audience[1] if audience else "")
            + "."
        )
        if acceptable(fallback):
            return result(fallback, 2, "editorial")
    return dict(
        status="clarify",
        answer="المسودة ماعدّتش المراجعة. وضّح التعديل أو اكتب المنتج والاسم المطلوبين."
        if state["lang"] == "ar"
        else "The draft failed review. Specify the change or restate the product and brand.",
        attempts=2,
        **attrs,
    )
