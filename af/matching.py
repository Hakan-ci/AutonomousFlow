"""Tiered product matching (D15-C): alias -> abbreviation+fuzzy -> (LLM fallback slot)."""
from difflib import SequenceMatcher

from .textutil import normalize, tokens

FUZZY_ACCEPT = 0.72   # below this a line is "unmatched" and goes to the merchant
LEARN_AT = 0.85       # confident fuzzy matches are saved as new aliases


def match_in_text(db, text):
    """Find the product mentioned in free text: the longest alias contained in it wins."""
    t = f" {normalize(text)} "
    best = None
    for a in db.q("SELECT product_id, alias FROM aliases"):
        al = normalize(a["alias"])
        if al and f" {al}" in t and (best is None or len(al) > len(best[1])):
            best = (a["product_id"], al)
    return best[0] if best else None


def match_line(db, raw_name):
    """Match a document line name. Returns (product_id | None, score, method)."""
    norm = normalize(raw_name)
    for a in db.q("SELECT product_id, alias FROM aliases"):
        if normalize(a["alias"]) == norm:
            return a["product_id"], 1.0, "alias"
    key = " ".join(sorted(tokens(raw_name)))
    best = (None, 0.0)
    for a in db.q("SELECT product_id, alias FROM aliases"):
        cand = " ".join(sorted(tokens(a["alias"])))
        score = SequenceMatcher(None, key, cand).ratio()
        if score > best[1]:
            best = (a["product_id"], score)
    if best[1] >= FUZZY_ACCEPT:
        if best[1] >= LEARN_AT:
            db.x("INSERT INTO aliases(product_id, alias, learned) VALUES (?,?,1)", (best[0], norm))
        return best[0], round(best[1], 2), "kısaltma+bulanık"
    # LLM fallback slot (D4a/D15): not configured in the 1-hour MVP.
    return None, round(best[1], 2), "eşleşmedi"
