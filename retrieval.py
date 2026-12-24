"""Offline hybrid search. Every excerpt is a slice of one original source unit."""

import base64
import logging
import math
import os
import re
import threading
from collections import Counter
from pathlib import Path

from data import norm

ROOT = Path(__file__).resolve().parent / "runtime"
VERSION = "e5-small-int8-v1"
LOCK = threading.Lock()
_session = None
_tokenizer = None
log = logging.getLogger(__name__)
STOP = set(
    norm("""a an the and or is of with who how what about does did in at are for to from that this can could you do on which i my please tell me file document
على الى لي ده دي اللي ما ايه عن او في مين من الي هو هي هل اي كم ايش ايهما هذا ام و بتاع اشرح اذكر قولي وضح الملف المستند هنا""").split()
)


def encode(strings):
    """Mean pooling over non-padding tokens, then normalize for dot product."""
    global _session, _tokenizer
    import numpy as np

    with LOCK:
        if _session is None:
            import onnxruntime as ort
            from tokenizers import Tokenizer

            tok = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
            tok.enable_truncation(max_length=256)
            tok.enable_padding(pad_id=1, pad_token="<pad>")
            os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = 3
            opts.inter_op_num_threads = 1
            opts.enable_cpu_mem_arena = False
            _session = ort.InferenceSession(
                str(ROOT / "search.onnx"), opts, providers=["CPUExecutionProvider"]
            )
            _tokenizer = tok
        result = []
        for start in range(0, len(strings), 8):
            batch = _tokenizer.encode_batch(strings[start : start + 8])
            ids = np.asarray([t.ids for t in batch], dtype=np.int64)
            masks = np.asarray([t.attention_mask for t in batch], dtype=np.int64)
            hidden = _session.run(
                None,
                dict(
                    input_ids=ids,
                    attention_mask=masks,
                    token_type_ids=np.zeros_like(ids),
                ),
            )[0]
            vec = (hidden * masks[..., None].astype("float32")).sum(axis=1) / masks.sum(
                axis=1, keepdims=True
            )
            result.append(
                vec / np.maximum(np.linalg.norm(vec, axis=1, keepdims=True), 1e-10)
            )
        return np.concatenate(result).astype("float32")


def chunks(d):
    for num, text in d["parts"]:
        start = 0
        while start < len(text):
            end = min(len(text), start + 365)
            if end < len(text):
                cuts = [text.rfind(s, start + 160, end) for s in ("\n", ". ", "؟ ")]
                if max(cuts) > start:
                    end = max(cuts) + 1
                else:
                    space = text.rfind(" ", start + 200, end)
                    if space > start:
                        end = space
            part = text[start:end]
            clean = part.strip()
            if clean:
                yield dict(
                    number=num,
                    unit=d["unit"],
                    offset=start + len(part) - len(part.lstrip()),
                    text=clean,
                )
            if end == len(text):
                break
            start = max(start + 1, end - 72)
            space = text.find(" ", start, start + 24)
            if space >= 0:
                start = space + 1


def index(d):
    d["search_mode"] = "keywords"
    if not (ROOT / "search.onnx").exists() or os.getenv("NEXA_SKIP_SEARCH"):
        return
    try:
        parts = list(chunks(d))
        if not parts or len(parts) > 384:
            return
        vectors = encode(["passage: " + p["text"] for p in parts])
        d["vectors"] = base64.b64encode(vectors.astype("<f2").tobytes()).decode()
        d["search_mode"] = VERSION
    except Exception as exc:
        log.warning("Vector indexing unavailable: %s", type(exc).__name__)


# Shared vocabulary for common business, software and calendar concepts.
LEXICON = [
    "december ديسمبر",
    "january يناير",
    "february فبراير",
    "march مارس",
    "april ابريل",
    "may مايو",
    "june يونيو",
    "july يوليو",
    "august اغسطس",
    "september سبتمبر",
    "october اكتوبر",
    "november نوفمبر",
    "certificate شهادات شهاده",
    "photography تصوير",
    "workshop session ورشه جلسه",
    "park parking انتظار مواقف",
    "class capacity attendee attendees الحاضرين حاضرين شخص اشخاص",
    "unopened غيرمفتوحه",
    "return اعاده",
    "seat seats مستخدمي مقعد مقاعد",
    "monthly شهريا شهري شهريه",
    "plan plans باقه باقات",
    "cost costs price pricing fee fees تكلفه سعر اسعار ثمن رسوم سعرها تكلفتها",
    "support دعم دعمها",
    "renew renewal تجديد تجدد تجديدها",
    "cancel cancellation الغاء",
    "registration تسجيل",
    "deadline موعد",
    "include includes included يضم تضم يشمل تشمل بتشمل وبتشمل",
    "email بريد",
    "phone telephone هاتف تليفون",
    "time متي امتي وقت ساعه",
    "duration long مده فتره",
    "name اسم اسمه اسمها",
    "address عنوان عنوانها",
    "manager مدير مديرها",
    "expiry صلاحيتها",
    "start starts تبدا بدايه",
    "end ends تنتهي نهايه",
    "location where اين فين مكان",
    "condition conditions شرط شروط شروطها",
    "required need needed requires يلزم مطلوب لازم",
    "camera كاميرا",
    "alexandria اسكندريه",
    "database databases قاعده قواعد",
    "data بيانات",
    "هدف فئات مستهدفه مستهدفين مستهدف audience target targeted",
    "frontend front-end واجهه واجهات",
    "backend خادم",
    "tools ادوات",
    "problem challenge issue مشكله مشكلات تحديات",
    "حل يعالجها تعالجها solve solves",
    "project مشروع",
    "seat user users مستخدمون مستخدمين مستخدم",
    "platform منصه",
    "social اجتماعي",
    "account حساب حسابات",
    "connect ربط يربط",
    "comment تعليقات تعليق",
    "task tasks مهمه مهام عمليات",
    "automate automated automation اتمته",
    "week اسبوع",
    "scheduled schedule timeline زمني",
    "upload import رفع استيراد",
    "file ملف ملفات",
    "marketing تسويق تسويقي",
    "competitor منافسين منافس",
    "market سوق",
    "sale مبيعات",
    "revenue ايرادات",
    "cost تكلفه",
    "customer client عميل عملاء",
    "return refund استرجاع ارجاع",
    "shipping delivery شحن توصيل",
    "payment مدفوعات سداد دفع",
    "support دعم",
    "warranty ضمان",
    "discount خصم",
    "budget ميزانيه",
    "cost سعر",
    "subscription اشتراك",
    "days day يوم ايام",
    "card بطاقه بطاقات",
    "gift هديه هدايا",
    "membership عضويه",
    "premium مميزه مميز",
    "bank بنك بنكي بنكيه",
    "transfer تحويل حواله",
    "payment pay ادفع يدفع تدفع دفع",
    "arrive وصول يصل تصل",
    "package parcel طرد شحنه طلبات",
    "replacement استبدال",
    "damaged تالف تالفه",
    "expiry expiration expire تنتهي انتهاء صلاحيه",
    "receipt فاتوره ايصال",
    "annual سنوي سنويه",
    "company شركه",
    "product منتج منتجات",
    "inventory مخزون",
    "wholesale جمله",
    "free مجاني مجانيه",
    "period مده فتره",
    "branch فرع فروع",
    "one first اول",
    "two second ثاني",
    "three third ثالث",
    "four fourth رابع",
    "five fifth خامس",
    "six sixth سادس",
    "seven seventh سابع",
    "eight eighth ثامن",
    "nine ninth تاسع",
    "ten tenth عاشر",
]
CONCEPT = {word: group.split()[0] for group in LEXICON for word in group.split()}


def terms(text):
    s = re.sub(
        r"(?<=[ء-ي])(?=[a-zA-Z0-9])|(?<=[a-zA-Z0-9])(?=[ء-ي])",
        " ",
        norm(text).replace("غير المفتوحه", "غيرمفتوحه"),
    )
    s = re.sub(r"\bper month\b", "monthly", s)
    out = []
    s = re.sub(r"\b\d+\.\d+(?=[a-z])", " ", s)
    for word in re.findall(r"\w+", s):
        if word in STOP:
            continue
        if word.startswith("وال") or word.startswith("و") and word[1:] in CONCEPT:
            word = word[1:]
        if word.startswith(("ب", "ل")) and word[1:] in CONCEPT:
            word = word[1:]
        if len(word) > 4 and word not in CONCEPT:
            word = word.removeprefix("ال")
        if word.startswith("ال") and word[2:] in CONCEPT:
            word = word[2:]
        if (
            len(word) > 4
            and word.endswith("s")
            and not word.endswith("ss")
            and word not in CONCEPT
        ):
            word = word[:-1]
        if len(word) > 1 or word.isnumeric():
            out.append(CONCEPT.get(word, word))
    return out


def rank(d, q):
    parts = list(chunks(d))
    words = set(terms(q))
    if not words or not parts:
        return [], "keywords"
    vectors = None
    if d.get("search_mode") == VERSION:
        try:
            import numpy as np

            matrix = np.frombuffer(base64.b64decode(d["vectors"]), dtype="<f2").reshape(
                len(parts), 384
            )
            vectors = matrix.astype("float32") @ encode(["query: " + q])[0]
        except Exception as exc:
            log.warning("Semantic retrieval unavailable: %s", type(exc).__name__)
    counts = [Counter(terms(p["text"])) for p in parts]
    df = Counter(k for c in counts for k in c)
    avg = sum(sum(c.values()) for c in counts) / len(parts) or 1
    ranked = []
    for i, (part, c) in enumerate(zip(parts, counts)):
        raw = norm(part["text"])
        overlap = words & c.keys()
        exact = norm(q) in raw
        hits = overlap | {w for w in words if len(w) > 2 and w in raw}
        bm = sum(
            math.log(1 + (len(parts) - df[w] + 0.5) / (df[w] + 0.5))
            * (c[w] * 2.2)
            / (c[w] + 1.2 * (0.25 + 0.75 * sum(c.values()) / avg))
            for w in overlap
        )
        sem = float(vectors[i]) if vectors is not None else 0
        coverage = len(hits) / len(words)
        score = sem + 0.023 * min(bm, 6) + 0.11 * coverage + 0.18 * exact
        if re.search(r"[A-Za-z]\w*\d|\d\w*[A-Za-z]", raw) and any(
            re.search(r"[a-z]", w) and re.search(r"\d", w) and w in raw for w in words
        ):
            score += 0.08
        ranked.append((score, sem, coverage, exact, part))
    return sorted(
        ranked, key=lambda x: -x[0]
    ), "hybrid" if vectors is not None else "keywords"


def search(d, q, ar, ranked=None):
    matches, mode = ranked if ranked is not None else rank(d, q)
    passages = []
    semantic = sorted((s for _, s, *_ in matches), reverse=True)
    for score, sem, coverage, exact, p in matches:
        # A semantic-only match must stand out from its nearest neighbour too.
        distinct = bool(
            semantic
            and sem == semantic[0]
            and sem >= 0.795
            and ((len(semantic) > 1 and sem - semantic[1] > 0.017) or sem >= 0.86)
        )
        if not (
            exact or coverage >= 0.5 or distinct or sem >= 0.745 and coverage >= 0.25
        ):
            continue
        if any(
            p["number"] == x["number"] and abs(x["offset"] - p["offset"]) < 120
            for x in passages
        ):
            continue
        passages.append(p)
        if len(passages) == 4:
            break
    if not passages:
        return dict(
            status="clarify",
            retrieval=mode,
            answer="لم أجد دليلًا كافيًا في النص المستخرج. جرّب سؤالًا أدق أو تعبيرًا من الملف."
            if ar
            else "Insufficient evidence in the extracted text. Try a more specific question or a phrase from the file.",
        )
    return dict(
        status="excerpt",
        retrieval=mode,
        answer="أقرب المقاطع للسؤال" if ar else "Closest passages to your question",
        excerpts=passages,
    )
