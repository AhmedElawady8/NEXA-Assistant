"""Small explicit bilingual dictionary. Never merge distinct source labels."""

import re
from data import norm

NAMES = [
    ("نور", "noor", "nour"),
    ("سما", "sama"),
    ("اطلس", "atlas"),
    ("بيكسل", "pixel"),
    ("احمد", "ahmed", "ahmad"),
    ("محمد", "mohamed", "mohammed", "muhammad"),
    ("ساره", "سارا", "sara", "sarah"),
    ("عمر", "omar"),
    ("علياء", "alia", "aliaa"),
    ("يوسف", "youssef", "yusuf"),
    ("ياسمين", "yasmin", "yasmine"),
    ("مريم", "mariam", "maryam"),
    ("القاهره", "cairo"),
    ("دهب", "dahab"),
    ("الاقصر", "luxor"),
    ("الاسكندريه", "alexandria"),
    ("قهوه", "coffee"),
    ("شاي", "tea"),
    ("كاكاو", "cocoa"),
    ("تيك توك", "tiktok"),
    ("فيس بوك", "facebook", "فيسبوك"),
    ("انستا", "انستغرام", "انستجرام", "instagram"),
    ("واتساب", "واتس اب", "whatsapp", "whats app"),
]


def resolve(d, q):
    """Translate only when the document actually contains one unambiguous spelling."""
    s = norm(q)
    active = [
        g
        for g in NAMES
        if any(re.search(r"(?<!\w)" + re.escape(a) + r"(?!\w)", s) for a in g)
    ]
    if not active:
        return q, []
    if d["kind"] == "table":
        labels = {r[k] for r in d["rows"] for k in ("product", "channel") if k in r}
        source = "\n".join(norm(x) for x in labels)
    else:
        source = "\n".join(norm(x) for _, x in d["parts"])
    changes = []
    for group in active:
        hits = [
            name
            for name in group
            if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", source)
        ]
        for name in group:
            pattern = r"(?<!\w)" + re.escape(name) + r"(?!\w)"
            if not re.search(pattern, s) or not hits or name in hits:
                continue
            if len(hits) > 1:
                return None, hits
            s = re.sub(pattern, hits[0], s)
            changes.append([name, hits[0]])
    return (s if changes else q), changes


def dialect(q, doc=False):
    s = norm(q)
    if doc:
        s = re.sub(r"^و(?=امتي\b|متي\b|فين\b|كام\b|عدد\b|هتبدا\b|بتبدا\b)", "طب ", s)
        s = re.sub(r"\b(?:بكام|سعره كام|سعرها كام)\b", "سعر", s)
        s = re.sub(r"\b(?:هتبتدي|بتبتدي|هتبدا|بتبدا)\b", "تبدا", s)
        s = re.sub(r"\b(?:بتخلص|هتخلص)\b", "تنتهي", s)
        s = re.sub(r"\b(?:بتتكلف|هتكلفني|بتكلف)\b", "تكلفه", s)
        s = re.sub(r"^(?:قولي|قوللي|معلش|عايز اعرف|عاوزه اعرف|ممكن اعرف) ", "", s)
    else:
        s = re.sub(r"\bhow much (?:did we|did i|have we) (?:sell|sold)\b", "sales", s)
        s = re.sub(
            r"\b(?:بعنا بكام|بعت بكام|دخلنا كام|عملنا مبيعات بكام|جاب مبيعات كام|المبيعات كانت كام|مبيعاتنا)\b",
            "مبيعات",
            s,
        )
        s = re.sub(r"\b(?:كلفنا كام|كلفتنا كام|التكلفه كانت كام)\b", "التكلفه", s)
        s = re.sub(r"\b(?:مجمل الربح طلع كام|مجمل ربحنا كام)\b", "مجمل الربح", s)
        s = re.sub(r"^(?:طب و|طيب و)(?=انستا|واتس|التكلفه|المبيعات|مجمل)", "طب ", s)
        s = re.sub(r"^(?:قولي|قوللي|وريني|عاوز اعرف|ممكن اعرف) ", "", s)
    return s
