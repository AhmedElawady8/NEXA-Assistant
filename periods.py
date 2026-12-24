"""Calendar periods are inclusive. A comparison's baseline is always the earlier period."""

import re
import calendar
from datetime import date

TOKEN = r"(?<![\w-])(?:19|20)\d\d(?:-q[1-4]|-\d\d(?:-\d\d)?)?(?![\w-])"


def bounds(token):
    if not re.fullmatch(TOKEN, token):
        raise ValueError
    year = int(token[:4])
    if len(token) == 4:
        return token + "-01-01", token + "-12-31"
    if "-q" in token:
        end = int(token[-1]) * 3
        return (
            f"{year}-{end - 2:02d}-01",
            f"{year}-{end:02d}-{calendar.monthrange(year, end)[1]}",
        )
    if len(token) == 7:
        return token + "-01", token + f"-{calendar.monthrange(year, int(token[5:]))[1]}"
    date.fromisoformat(token)
    return token, token


def parse(q):
    for i, names in enumerate(
        ("الاول|اول", "الثاني|التاني", "الثالث|التالت", "الرابع"), 1
    ):
        q = re.sub(r"\b(?:ال)?ربع (?:" + names + r")\b", f"q{i}", q)
    q = re.sub(r"\bq([1-4]) (?:من )?(?:عام |سنه )?((?:19|20)\d\d)\b", r"\2-q\1", q)
    q = re.sub(r"\b((?:19|20)\d\d) q([1-4])\b", r"\1-q\2", q)
    q = re.sub(r"\bو(?=(?:19|20)\d\d\b)", "و ", q)
    matches = list(re.finditer(TOKEN, q))
    clean = re.sub(TOKEN, " ", q)
    if re.search(
        r"\d|ربع|يناير|فبراير|مارس|ابريل|مايو|يونيو|يوليو|اغسطس|سبتمبر|اكتوبر|نوفمبر|ديسمبر|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b",
        clean,
    ):
        raise ValueError
    if not matches:
        return q, None
    if len(matches) > 2:
        raise ValueError
    a = matches[0][0]
    start, end = bounds(a)
    mode = "period"
    names = [a]
    if len(matches) == 2:
        b = matches[1][0]
        if len(a) != len(b) or ("-q" in a) != ("-q" in b):
            raise ValueError
        lo, hi = bounds(b)
        join = q[matches[0].end() : matches[1].start()].strip()
        compare = re.search(
            r"\b(?:قارن|مقارنه|compare|vs|versus|مقابل|growth|نمو|تغير)\b", q
        )
        if compare and join in (
            "و",
            "مع",
            "مقابل",
            "and",
            "with",
            "vs",
            "versus",
            "to",
        ):
            if a == b:
                raise ValueError
            mode = "pair"
            names = sorted([a, b])
            start, end = min(start, lo), max(end, hi)
        elif not compare and (
            join in ("الي", "لحد", "حتي", "to", "through")
            or (join in ("and", "و") and re.search(r"\b(?:بين|between)\b", q))
        ):
            if start > lo:
                raise ValueError
            mode = "range"
            names = [a, b]
            end = hi
        else:
            raise ValueError
        clean = q[: matches[0].start()] + " " + q[matches[1].end() :]
    if re.search(r"\b(?:after|before|since|until|بعد|قبل|منذ)\b", clean):
        raise ValueError
    if len(matches) == 1 and re.search(
        r"\b(?:between|بين|من|from|to|الي|لحد|حتي)\s*$", q[: matches[0].start()]
    ):
        raise ValueError
    return " ".join(clean.split()), dict(mode=mode, names=names, start=start, end=end)


def select(rows, window):
    if not window:
        return rows
    if window["mode"] == "pair":
        return [
            r
            for r in rows
            if any(a <= r["date"] <= b for a, b in map(bounds, window["names"]))
        ]
    return [r for r in rows if window["start"] <= r["date"] <= window["end"]]
