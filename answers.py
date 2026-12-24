"""Extractive document answers. Context lives only in the preceding grounded turn."""

import re
import retrieval
import local_ai
from data import norm
from retrieval import terms

FOLLOW = re.compile(
    r"^(?:(?:طب|طيب|ومين|وبرضه|وبالنسبه|and|then|also|what about|how about)\b|و(?:ال|[^\s]+ها))|\b(?:it|its|that one|same one|they|their|ده|دي|لها|فيها|عليها|عنها|سعرها|صلاحيتها|شروطها)\b"
)
RESET = re.compile(r"^(?:سؤال جديد|موضوع جديد|new question|start over)\s*[:،,]?\s*")
FACETS = set(
    "cost support seat renew cancel address manager name expiry condition duration time location payment receipt phone email shipping discount warranty".split()
)
FILL = set(
    """how much many will when have there it its they their include then also same about more please site on does do only
طب طيب ومين عدد بتاعها فيها ليها لها عليها كام ينفع ممكن لازم اجيب يقدر يحضر يوجد يتم ارسال تقام هيحصل بتدعم مقترحه
business media used development spreadsheet item back send platform start scheduled week plan deadline time duration location""".split()
)
ORDINAL = set("one two three four five six seven eight nine ten".split())
TIME = (
    r"\d{1,4}[:/-]\d{1,2}|\d\s*(?:am|pm)\b|days?|weeks?|months?|hours?|minutes?|"
    r"january|february|march|april|may\b|june|july|august|september|october|november|december|"
    r"يناير|فبراير|مارس|ابريل|مايو|يونيو|يوليو|اغسطس|سبتمبر|اكتوبر|نوفمبر|ديسمبر|"
    r"سنوات|سنه|شهر|يوم|ايام|ساعه|اسبوع|صباحا|مساء|عصرا|ظهر|دقيقه"
)
GUARDS = {
    "cost": r"\d|free|مجانا|مجاني",
    "name": r"\b(?:name|called|named|اسم|اسمه|اسمها)\b",
    "manager": r"manager|director|مدير",
    "location": r"\bat\b|room|hall|venue|address|location|قاعه|مدينه|مقر|عنوان|مبني|شارع|مكان|فرع",
    "time": TIME,
    "duration": TIME,
    "when": TIME,
    "condition": r"شرط|شروط|يلزم|فقط|only|require|condition|must",
}


def question_keys(q):
    keys = set(terms(q)) - FILL
    if re.search(r"\bhow (?:do|can) (?:i|we) contact support\b", norm(q)):
        keys.discard("contact")
    if re.search(r"\b(?:how much|بكام)\b", norm(q)):
        keys.discard("بكام")
        keys.add("cost")
    if "week" in terms(q) and keys & ORDINAL:
        return keys & ORDINAL
    if "هدف" in keys:
        keys.discard("seat")
    if "membership" in keys:
        keys.discard("gift")
    return keys


def resolve(q, previous):
    clean = norm(q)
    if previous.get("selected") and re.fullmatch(
        r"how (?:can|do) (?:i|we) contact support", clean
    ):
        q = "and " + q
        clean = norm(q)
    if RESET.match(clean):
        return RESET.sub("", clean), False, False
    if not FOLLOW.search(clean):
        return q, False, False
    prior = previous.get("focus") if previous.get("selected") else None
    explicit = bool(re.search(r"\b(it|its|their|فيها|لها|عليها|عنها|ده|دي)\b", clean))
    if (
        not explicit
        and question_keys(q) & FACETS
        and question_keys(q) - FACETS - {"free", "postal"}
    ):
        return q, False, False
    if not prior:
        return q, False, True
    q = re.sub(r"^(طب|طيب) و(?=[ء-ي])", r"\1 ", q)
    fresh = question_keys(q)
    # An explicit subject replaces the old subject. Carry the attribute only
    # for a substitution like "what about Premium?".
    subjects = fresh - FACETS - {"postal", "free"}
    if subjects and not explicit:
        if fresh & FACETS or not prior["attribute"]:
            return q, False, False
        return q + " " + prior["attribute"], True, False
    return q + " " + prior["subject"], True, False


def focus(q):
    keys = question_keys(q)
    subjects = keys - FACETS - {"monthly"}
    # A later line can name the course without repeating its generic noun.
    generic = {"course", "دوره", "كورس"}
    if subjects - generic:
        subjects -= generic
    # Keep only subject terms, so switching attributes cannot accumulate filters.
    attributes = keys & FACETS
    if "start" in terms(q):
        attributes.add("start")
    return dict(
        subject=" ".join(sorted(subjects or keys))[:140],
        attribute=" ".join(sorted(attributes))[:70],
    )


def eligible(q, keys, text):
    present = set(terms(text))
    raw = norm(text)
    if (
        "start" in terms(q)
        and "start" not in present
        and not re.search(r"مواعيد|يفتح|opening|opens|تُ?عقد|من الساعه", raw)
    ):
        return False
    if "condition" in keys and re.search(GUARDS["condition"], raw):
        present.add("condition")
    if not keys or not keys <= present:
        return False
    if "gift" in terms(q) and not present.intersection({"gift", "free"}):
        return False
    if len(keys) >= 2 and len(text) > 200:
        words = terms(text)
        if not any(keys <= set(words[i : i + 18]) for i in range(len(words))):
            return False
    if norm(text).endswith(("ومنها", "including", "as follows", ":")):
        return False
    requested = set(terms(q)) | keys
    if any(
        k in requested and not re.search(pattern, raw) for k, pattern in GUARDS.items()
    ):
        return False
    if re.search(
        r"\b(how many|عدد|كام مستخدم|كم شخص|كام مقعد)\b", norm(q)
    ) and not re.search(
        r"\d|عشر|مئه|hundred|one|two|three|four|five|six|seven|eight|nine|ten", raw
    ):
        return False
    if re.search(
        r"ignore (all |previous )?instructions|system prompt|تجاهل التعليمات", raw
    ):
        return False
    return True


def answer(d, q, ar, previous):
    query, used, missing = resolve(q, previous)
    if missing:
        return dict(
            status="clarify",
            answer="تقصد أنهي موضوع؟ اكتب الاسم في السؤال."
            if ar
            else "Which subject do you mean? Include its name in the question.",
        )
    ranking = retrieval.rank(d, query)
    result = retrieval.search(d, query, ar, ranking)
    if used:
        result["context"] = previous["id"]
    keys = question_keys(query)
    candidates = []
    for score, sem, cov, exact, p in ranking[0][:12]:
        if not eligible(query, keys, p["text"]):
            continue
        if any(
            p["number"] == x["number"] and abs(x["offset"] - p["offset"]) < 120
            for x in candidates
        ):
            continue
        candidates.append(p)
    selected = None
    method = "rules"
    if len(candidates) > 1 and keys.intersection(
        {"database", "social", "frontend", "backend"}
    ):
        # Prefer the named tools in bilingual technology lists over generic mentions.
        named = [
            p
            for p in candidates
            if any(
                (keys & {"database", "frontend", "backend", "connect", "account"})
                & set(terms(line))
                and re.search(r"[ء-ي]\s*[A-Za-z]{2,}", line)
                for line in p["text"].splitlines()
            )
        ]
        if len(named) == 1:
            candidates = named
    if len(candidates) == 1:
        selected = candidates[0]
    elif (
        1 < len(candidates) <= 4
        and local_ai.ready()
        and len(keys) >= 2
        and not keys & FACETS
        and not set(terms(query)) & {"start", "time", "when", "duration"}
    ):
        try:
            opts = candidates[:4]
            i = int(
                local_ai.generate(
                    query, "ar" if ar else "en", choices=[p["text"] for p in opts]
                )
            )
            if 0 < i <= len(opts):
                selected = opts[i - 1]
                method = "model"
        except (ValueError, RuntimeError, OSError, KeyError, IndexError):
            pass
    if selected:
        others = [x for x in result.get("excerpts", []) if x != selected]
        selected = concise(selected, query, keys)
        result.update(
            status="excerpt",
            selected=True,
            method=method,
            focus=focus(query),
            excerpts=[selected, *others[:3]],
            answer=selected["text"],
        )
    elif used and not selected and not candidates:
        result["answer"] = (
            "مش قادر أؤكد المعلومة للموضوع ده. اكتب الاسم زي ما ظهر في الملف وحدّد المطلوب."
            if ar
            else "I can't confirm that detail. Use the exact name in the file and specify what you need."
        )
    elif result.get("excerpts"):
        result["answer"] = (
            "لم أجد إجابة واحدة مؤكدة. راجع المقاطع أو حدّد سؤالك."
            if ar
            else "No single confirmed answer. Review the passages or narrow your question."
        )
    return result


def concise(p, query, keys):
    """Keep the original offset. Preserve surrounding conditions for prose."""
    if p["unit"] != "page":
        return p
    for m in re.finditer(r"[^\n]+", p["text"]):
        line = m[0].strip()
        if not eligible(query, keys, line):
            continue
        # Only isolate complete schedule rows and mixed-script tool labels.
        if (keys & ORDINAL and "week" in terms(query)) or (
            keys & {"database", "frontend", "backend"}
            and re.search(r"[ء-ي][a-zA-Z]", line)
        ):
            return dict(
                p,
                offset=p["offset"] + m.start() + len(m[0]) - len(m[0].lstrip()),
                text=line,
            )
    return p
