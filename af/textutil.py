"""Turkish-aware text helpers: normalisation, numbers, times, money formatting."""
import datetime as dt
import re

# Common abbreviations on Turkish supplier documents.
ABBREV = {
    "det": "deterjan", "dtr": "deterjan", "lmn": "limon", "bul": "bulaşık",
    "bulş": "bulaşık", "şmp": "şampuan", "smp": "şampuan", "çam": "çamaşır",
    "pçt": "peçete", "pct": "peçete",
}

NUM_WORDS = {
    "bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7,
    "sekiz": 8, "dokuz": 9, "yirmi": 20, "otuz": 30, "elli": 50, "yüz": 100,
}


def tr_lower(s: str) -> str:
    """Lowercase with Turkish dotted/dotless I rules."""
    return s.replace("I", "ı").replace("İ", "i").lower()


def normalize(s: str) -> str:
    s = tr_lower(s)
    s = re.sub(r"(\d+)\s*(kg|gr|g|ml|lt|l)\b", r"\1\2", s)   # "4 kg" -> "4kg"
    s = re.sub(r"[^\w\s]", " ", s)
    return " ".join(s.split())


def tokens(s: str) -> list[str]:
    return [ABBREV.get(t, t) for t in normalize(s).split()]


_TIME_RE = re.compile(r"\b(\d{1,2})[:.](\d{2})\b")


def numbers(text: str) -> list[float]:
    """All quantities in text (digits or Turkish number words), ignoring clock times."""
    t = _TIME_RE.sub(" ", tr_lower(text))
    out = []
    for tok in re.findall(r"\d+(?:[.,]\d+)?|[^\W\d_]+", t):
        if tok[0].isdigit():
            out.append(float(tok.replace(",", ".")))
        elif tok in NUM_WORDS:
            out.append(float(NUM_WORDS[tok]))
    return out


def parse_eta(text: str, now: dt.datetime):
    """Return (eta datetime or None, confident: bool)."""
    t = tr_lower(text)
    offset = None
    if "öbür gün" in t or "ertesi gün" in t:
        offset = 2
    elif "yarın" in t:
        offset = 1
    elif "bugün" in t:
        offset = 0
    m = _TIME_RE.search(t)
    if m:
        h, mi = int(m.group(1)), int(m.group(2))
        day = now.date() + dt.timedelta(days=1 if offset is None else offset)
        return dt.datetime.combine(day, dt.time(h, mi)), True
    if offset is not None:
        return dt.datetime.combine(now.date() + dt.timedelta(days=offset), dt.time(12, 0)), False
    return None, False


def fmt_eta(iso: str | None, now: dt.datetime) -> str:
    if not iso:
        return "teslim tarihi belirsiz"
    eta = dt.datetime.fromisoformat(iso)
    days = (eta.date() - now.date()).days
    hm = eta.strftime("%H:%M")
    if days == 0:
        return f"bugün {hm}'de"
    if days == 1:
        return f"yarın {hm}'de"
    return f"{eta.strftime('%d.%m')} {hm}'de"


def fmt_try(x: float) -> str:
    s = f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return s[:-3] if s.endswith(",00") else s


def fmt_qty(x: float) -> str:
    return f"{x:g}"
