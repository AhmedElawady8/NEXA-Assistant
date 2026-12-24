import json
import os
import sqlite3
import threading
import time
import uuid
from contextlib import asynccontextmanager, closing
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

import local_ai
import creative9
import retrieval
import answers
import marketing
import language
from analysis_engine import LABELS, analyze, calculate
from data import prepare, read, norm
import periods

ROOT = Path(__file__).resolve().parent
DB = ROOT / "local" / "nexa.sqlite"
if os.getenv("NEXA_TEST_DB") == "1":
    DB = ROOT / "local" / "e2e.sqlite"


def connect():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.execute("PRAGMA secure_delete=ON")
    return c


def init():
    DB.parent.mkdir(exist_ok=True)
    with closing(connect()) as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS chats(id TEXT PRIMARY KEY,title TEXT,data TEXT,changed REAL);
        CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,chat TEXT REFERENCES chats(id) ON DELETE CASCADE,q TEXT,result TEXT);
        CREATE INDEX IF NOT EXISTS messages_by_chat ON messages(chat,id);
        """)
        fields = {r[1] for r in c.execute("pragma table_info(chats)")}
        if "pinned" not in fields:
            c.execute("ALTER TABLE chats ADD COLUMN pinned INTEGER DEFAULT 0")
        if "source" not in fields:
            c.execute("ALTER TABLE chats ADD COLUMN source TEXT")


@asynccontextmanager
async def lifespan(app):
    init()
    if not os.getenv("NEXA_SKIP_MODEL"):
        threading.Thread(target=local_ai.launch, daemon=True).start()
    yield
    local_ai.close()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
)


@app.middleware("http")
async def limit(request: Request, call_next):
    h = request.headers
    if request.method != "GET" and (
        h.get("x-nexa") != "1"
        or (h.get("origin") and h["origin"] != "http://" + h["host"])
    ):
        return JSONResponse({"detail": "origin"}, 403)
    if request.method == "POST" and (
        not h.get("content-length", "").isdigit() or int(h["content-length"]) > 5500000
    ):
        return JSONResponse({"detail": "size"}, 413)
    res = await call_next(request)
    res.headers["Cache-Control"] = "no-store"
    res.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
    )
    return res


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.get("/")
def index():
    return FileResponse(ROOT / "static/index.html")


@app.get("/status")
def status():
    return {
        "model": local_ai.MODELS[local_ai.active][1]
        if local_ai.active and local_ai.ready()
        else None,
        "ready": local_ai.ready(),
        "state": local_ai.state
        if local_ai.ready() or local_ai.state == "loading"
        else "offline",
    }


def parse(f, sheet):
    buf = f.file.read(5000001)
    if len(buf) > 5000000:
        raise HTTPException(413, "size")
    try:
        return read(f.filename, buf, sheet)
    except ValueError as e:
        raise HTTPException(
            400,
            str(e)
            if str(e) in ("size", "header", "width", "empty", "pdf", "ocr", "type")
            else "invalid",
        )
    except Exception:
        raise HTTPException(400, "invalid")


@app.post("/preview")
def preview(file: UploadFile = File(...), sheet: str = Form("")):
    d = parse(file, sheet)
    if d["kind"] == "text":
        return {
            "kind": "text",
            "preview": d["parts"][0][1][:400],
            "count": len(d["parts"]),
        }
    return {**d, "rows": d["rows"][:3], "count": len(d["rows"])}


def save(title, data):
    cid = uuid.uuid4().hex
    with closing(connect()) as c, c:
        c.execute(
            "INSERT INTO chats(id,title,data,changed,source) VALUES(?,?,?,?,?)",
            (
                cid,
                title[:120],
                json.dumps(data, ensure_ascii=False),
                time.time(),
                title[:180],
            ),
        )
    return {"id": cid}


@app.post("/import")
def ingest(
    file: UploadFile = File(...), sheet: str = Form(""), mapping: str = Form("{}")
):
    d = parse(file, sheet)
    try:
        d = prepare(d, json.loads(mapping))
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception:
        raise HTTPException(400, "mapping")
    if d["kind"] == "text":
        retrieval.index(d)
    return save(file.filename, d)


@app.post("/new")
def new():
    return save("NEXA", dict(kind="chat"))


@app.get("/chats")
def chats():
    with closing(connect()) as c:
        return [
            dict(x)
            for x in c.execute(
                "SELECT id,title,pinned FROM chats ORDER BY pinned DESC,changed DESC"
            )
        ]


class Edit(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    pinned: bool


@app.post("/edit/{cid}")
def edit(cid: str, edit: Edit):
    with closing(connect()) as c, c:
        fetch(c, cid)
        c.execute(
            "UPDATE chats SET title=?,pinned=? WHERE id=?",
            (edit.title, int(edit.pinned), cid),
        )
    return {}


def fetch(c, cid):
    row = c.execute("SELECT * FROM chats WHERE id=?", (cid,)).fetchone()
    if not row:
        raise HTTPException(404, "missing")
    return row["title"], json.loads(row["data"])


@app.delete("/chats/{cid}")
def delete(cid: str):
    with closing(connect()) as c, c:
        c.execute("DELETE FROM chats WHERE id=?", (cid,))
    return {}


@app.get("/chats/{cid}")
def details(cid: str):
    with closing(connect()) as c:
        title, d = fetch(c, cid)
        source = (
            c.execute("SELECT source FROM chats WHERE id=?", (cid,)).fetchone()[0]
            or title
        )
        msgs = []
        for r in c.execute("SELECT * FROM messages WHERE chat=? ORDER BY id", (cid,)):
            result = json.loads(r["result"])
            result.pop("rows", None)
            msgs.append(dict(id=r["id"], q=r["q"], **result))
    return dict(
        id=cid,
        title=title,
        source=source,
        messages=msgs,
        count=len(d.get("rows", d.get("parts", []))),
        **{k: v for k, v in d.items() if k not in ["rows", "parts", "vectors"]},
    )


@app.get("/source/{cid}/{mid}/{position}")
def source(cid: str, mid: int, position: int):
    with closing(connect()) as c:
        _, d = fetch(c, cid)
        record = c.execute(
            "SELECT result FROM messages WHERE chat=? AND id=?", (cid, mid)
        ).fetchone()
    if not record or d["kind"] != "text":
        raise HTTPException(404, "missing")
    snippets = json.loads(record["result"]).get("excerpts", [])
    if position < 0 or position >= len(snippets):
        raise HTTPException(404, "missing")
    excerpt = snippets[position]
    text = dict(d["parts"]).get(excerpt["number"], "")
    offset = excerpt.get("offset", text.find(excerpt["text"]))
    end = offset + len(excerpt["text"])
    if offset < 0 or text[offset:end] != excerpt["text"]:
        raise HTTPException(409, "changed")
    return dict(
        before=text[max(0, offset - 1200) : offset],
        match=text[offset:end],
        after=text[end : end + 1200],
        number=excerpt["number"],
        unit=excerpt["unit"],
    )


@app.get("/evidence/{mid}")
def evidence(mid: int, page: int = 0):
    with closing(connect()) as c:
        r = c.execute("SELECT * FROM messages WHERE id=?", (mid,)).fetchone()
        if not r:
            raise HTTPException(404, "missing")
        _, d = fetch(c, r["chat"])
        ids = set(json.loads(r["result"]).get("rows", []))
        rows = [r for r in d.get("rows", []) if r["row"] in ids]
        return rows[page * 50 : page * 50 + 50]


@app.get("/options/{cid}")
def options(cid: str):
    with closing(connect()) as c:
        _, d = fetch(c, cid)
    cols = d.get("columns", {})
    return {
        key: sorted({r[key] for r in d["rows"]})
        for key in ("product", "channel", "date")
        if key in cols
    }


class Selection(BaseModel):
    metric: Literal[
        "sales", "cost", "profit", "product", "channel", "month", "summary", "compare"
    ]
    product: str = ""
    channel: str = ""
    start: str = ""
    end: str = ""


def guided(d, s, lang):
    if d["kind"] != "table":
        raise HTTPException(400, "invalid")
    filters = {}
    for key in ("channel", "product"):
        raw = getattr(s, key)
        if raw:
            values = {r.get(key) for r in d["rows"]}
            if raw not in values:
                raise HTTPException(400, "invalid")
            if len([v for v in values if norm(v) == norm(raw)]) != 1:
                raise HTTPException(400, "ambiguous")
            filters[key] = norm(raw)
    window = None
    if s.start or s.end:
        try:
            if len(s.start) != 10 or len(s.end) != 10:
                raise ValueError
            _, window = periods.parse(f"from {s.start} to {s.end}")
            if not window or window["mode"] != "range":
                raise ValueError
        except ValueError:
            raise HTTPException(400, "range")
    return calculate(d, s.metric, filters, window, lang)


class Query(BaseModel):
    allow_templates: bool = True
    text: str = Field(min_length=1, max_length=650)
    lang: Literal["ar", "en"] = "ar"
    selection: Selection | None = None
    brief: marketing.Brief | None = None
    comparison: marketing.Comparison | None = None


# Serialize turns for a conversation without holding the database during inference.
_turns = [threading.Lock() for _ in range(512)]
_message_write = threading.Lock()


@app.post("/ask/{cid}")
def ask(cid: str, q: Query):
    with _turns[hash(cid) % len(_turns)]:
        return answer_turn(cid, q)


def answer_turn(cid: str, q: Query):
    start = time.perf_counter()
    with closing(connect()) as c:
        title, d = fetch(c, cid)
        prev = c.execute(
            "SELECT * FROM messages WHERE chat=? ORDER BY id DESC LIMIT 2", (cid,)
        ).fetchall()
    ar = q.lang == "ar"
    if q.brief and (q.selection or d["kind"] != "chat"):
        raise HTTPException(400, "invalid")
    aliases = []
    if q.comparison and (q.selection or q.brief or d["kind"] != "chat"):
        raise HTTPException(400, "invalid")
    if q.selection:
        out = guided(d, q.selection, q.lang)
        q.text = LABELS[q.selection.metric][not ar]
        out["selection"] = q.selection.model_dump()
    elif d["kind"] == "text":
        if "search_mode" not in d:
            retrieval.index(d)
            with closing(connect()) as c, c:
                c.execute(
                    "UPDATE chats SET data=? WHERE id=?",
                    (json.dumps(d, ensure_ascii=False), cid),
                )
        previous = (
            dict(id=prev[0]["id"], **json.loads(prev[0]["result"])) if prev else {}
        )
        text, aliases = language.resolve(d, language.dialect(q.text, True))
        out = (
            answers.answer(d, text, ar, previous)
            if text
            else dict(
                status="clarify",
                answer=("حدد الاسم من الملف " if ar else "Specify the exact name ")
                + " / ".join(aliases),
            )
        )
    elif q.comparison:
        out = marketing.compare(q.comparison, ar)
    elif q.brief:
        out = marketing.campaign(q.brief, ar)
    elif d["kind"] == "chat" and marketing.intent(q.text) == "ads":
        out = dict(
            status="clarify",
            answer="افتح «قارن حملتين» وأدخل الإنفاق والإيراد المنسوب والطلبات. العائد وحده ما يحددش الميزانية."
            if ar
            else "Open Compare campaigns and enter spend, attributed revenue and orders. ROAS alone cannot determine a budget.",
        )
    elif d["kind"] == "chat" and norm(q.text) in (
        "اسالني عن تفاصيل حملتي",
        "ask me about my campaign",
    ):
        out = dict(
            status="clarify",
            answer="بتروّج لإيه؟ مين الجمهور وإيه احتياجه؟ عايز طلبات ولا رسائل ولا انتشار؟ اختار «جهّز خطة حملة» لتحديد القناة وتجربة نسختين."
            if ar
            else "What do you sell, who needs it, and what is your goal? Select Build campaign to choose a channel and test two variants.",
        )
    elif d["kind"] == "chat":
        history = []
        for m in reversed(prev):
            prior = json.loads(m["result"])
            context = (
                prior["answer"] + " " + " ".join(v for _, v in prior.get("cards", []))
            )
            history.extend(
                [
                    dict(role="user", content=m["q"][:180]),
                    dict(
                        role="assistant",
                        content=context[:450],
                    ),
                ]
            )
        try:
            last = (
                dict(id=prev[0]["id"], **json.loads(prev[0]["result"])) if prev else {}
            )
            out = (
                creative9.write(q.text, q.lang, last, allow_templates=q.allow_templates)
                if local_ai.ready()
                else None
            )
            if out is None:
                if creative9.RESET.match(norm(q.text)):
                    history = []
                out = marketing.draft(
                    q.text,
                    q.lang,
                    history,
                    local_ai.generate,
                    allow_templates=q.allow_templates,
                )
        except Exception:
            raise HTTPException(503, "model")
    else:
        previous = json.loads(prev[0]["result"]) if prev else {}
        mode = marketing.intent(q.text)
        text, aliases = language.resolve(d, language.dialect(q.text))
        if mode:
            out = marketing.recommend(d, mode, previous, ar)
            if previous and out.get("plan"):
                out["context"] = prev[0]["id"]
        elif text:
            out = analyze(d, text, q.lang, previous.get("plan"))
        else:
            out = dict(
                status="clarify",
                answer=("حدد الاسم من الملف " if ar else "Specify the exact name ")
                + " / ".join(aliases),
            )
        if out.get("followup") and prev:
            out["context"] = prev[0]["id"]
        if out["status"] == "unknown" and local_ai.ready():
            try:
                choice = local_ai.generate(q.text, q.lang, intent=True)
                if choice in LABELS:
                    out["suggestion"] = LABELS[choice][not ar]
                    out["answer"] = (
                        "هل تقصد المقياس التالي للملف بالكامل؟"
                        if ar
                        else "Did you mean this metric for the entire file?"
                    )
            except Exception:
                pass
    if aliases and isinstance(aliases[0], list):
        out["aliases"] = aliases
    out["elapsed"] = round(time.perf_counter() - start, 2)
    with _message_write, closing(connect()) as c, c:
        updated = c.execute(
            "UPDATE chats SET changed=?,title=CASE WHEN title='NEXA' THEN coalesce(?,title) ELSE title END WHERE id=?",
            (
                time.time(),
                q.text[:55]
                if not prev and title == "NEXA" and d["kind"] == "chat"
                else None,
                cid,
            ),
        )
        if not updated.rowcount:
            raise HTTPException(404, "missing")
        mid = c.execute(
            "INSERT INTO messages(chat,q,result) VALUES(?,?,?)",
            (cid, q.text, json.dumps(out, ensure_ascii=False)),
        ).lastrowid
    out.pop("rows", None)
    return dict(id=mid, q=q.text, **out)
