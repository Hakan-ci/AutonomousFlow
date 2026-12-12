"""Document ingestion (D2-C): extractor adapters + deterministic validators.

- `FixtureExtractor`: offline fallback, returns the ground-truth JSON for the two sample documents.
- `VisionExtractor`: real photo → JSON via an OpenAI vision model.
Both return the same shape, so the rest of the loop doesn't care which one ran.
"""
import json
import re

from .db import ROOT

DOC_DIR = ROOT / "data" / "documents"
FIXTURES = {"invoice": "fatura_AHT2026000123.json", "waybill": "irsaliye_AHT-IRS-4471.json"}


class FixtureExtractor:
    label = "Örnek belgeler: hazır çıktı (çevrimdışı yedek)"

    def extract(self, kind: str) -> dict:
        return json.loads((DOC_DIR / FIXTURES[kind]).read_text(encoding="utf-8"))


VISION_PROMPT = """Bu fotoğraf bir Türk ticari belgesi (fatura, e-Arşiv fatura veya sevk irsaliyesi).
Belgeyi oku ve SADECE şu JSON yapısını döndür:
{
  "kind": "invoice" | "waybill",          // fatura → invoice, irsaliye → waybill
  "title": string,                         // belgedeki başlık, örn. "FATURA"
  "supplier": string,                      // belgeyi DÜZENLEYEN satıcı firmanın adı
  "supplier_tax_no": string | null,
  "doc_no": string | null,
  "date": string | null,
  "lines": [ {"name": string, "qty": number, "unit": string,
              "unit_price": number | null, "line_total": number | null} ],
  "subtotal": number | null,               // KDV hariç ara toplam
  "kdv_rate": number | null,               // örn. 20
  "kdv": number | null,
  "total": number | null,
  "unreadable": [string]                   // okunamayan alanların adları
}
Kurallar:
- Ürün adını belgede yazdığı gibi aynen yaz (kısaltmaları açma).
- Türk sayı biçimini çevir: "18.800,00" → 18800.0, "940,00" → 940.0.
- Birim fiyat ve satır tutarı KDV hariç olmalı.
- İrsaliyelerde genelde fiyat yoktur: o zaman unit_price ve line_total null.
- Okuyamadığın değeri TAHMİN ETME: null yaz ve "unreadable" listesine ekle."""


def _num(v):
    if v is None or isinstance(v, (int, float)):
        return v
    s = re.sub(r"[^\d,.\-]", "", str(v))
    if "," in s:                      # Turkish format: 18.800,50
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


class VisionExtractor:
    def __init__(self, ai):
        self.ai = ai

    @property
    def label(self):
        return f"Belge okuma: OpenAI {self.ai.model} (canlı)"

    def extract_image(self, data_url: str) -> dict:
        doc = self.ai.chat_json([
            {"role": "system", "content": "You extract structured data from photos of Turkish business documents. "
                                          "Reply with JSON only."},
            {"role": "user", "content": [
                {"type": "text", "text": VISION_PROMPT},
                {"type": "image_url", "image_url": {"url": data_url, "detail": "high"}},
            ]},
        ])
        return normalize_doc(doc)


def normalize_doc(doc: dict) -> dict:
    """Coerce model output into the fixture shape; never trust types from an LLM."""
    kind = "waybill" if str(doc.get("kind", "")).lower() in ("waybill", "irsaliye") else "invoice"
    lines = []
    for ln in doc.get("lines") or []:
        qty = _num(ln.get("qty"))
        if not ln.get("name") or qty is None:
            continue
        lines.append({"name": str(ln["name"]), "qty": qty, "unit": str(ln.get("unit") or "adet"),
                      "unit_price": _num(ln.get("unit_price")), "line_total": _num(ln.get("line_total"))})
    return {
        "kind": kind,
        "title": doc.get("title") or ("SEVK İRSALİYESİ" if kind == "waybill" else "FATURA"),
        "supplier": str(doc.get("supplier") or "Bilinmeyen tedarikçi"),
        "supplier_tax_no": doc.get("supplier_tax_no"),
        "doc_no": str(doc["doc_no"]) if doc.get("doc_no") else None,
        "date": doc.get("date"),
        "lines": lines,
        "subtotal": _num(doc.get("subtotal")), "kdv_rate": _num(doc.get("kdv_rate")),
        "kdv": _num(doc.get("kdv")), "total": _num(doc.get("total")),
        "unreadable": [str(u) for u in doc.get("unreadable") or []],
        "note": "Fotoğraftan okundu (OpenAI)",
    }


def validate(doc: dict) -> list[str]:
    """Arithmetic checks that catch hallucinated or misread numbers."""
    issues = []
    subtotal, priced = 0.0, False
    for ln in doc.get("lines", []):
        price, total = ln.get("unit_price"), ln.get("line_total")
        if price is not None and total is not None:
            priced = True
            if abs(ln["qty"] * price - total) > 0.01:
                issues.append(f"{ln['name']}: {ln['qty']} × {price} ≠ {total}")
            subtotal += total
    if priced and doc.get("subtotal") is not None and abs(subtotal - doc["subtotal"]) > 0.01:
        issues.append(f"Ara toplam tutmuyor: satırlar {subtotal} ≠ {doc['subtotal']}")
    if doc.get("subtotal") is not None and doc.get("kdv_rate") is not None and doc.get("kdv") is not None:
        if abs(doc["subtotal"] * doc["kdv_rate"] / 100 - doc["kdv"]) > 0.01:
            issues.append("KDV tutarı oranla tutmuyor")
    unreadable = doc.get("unreadable") or []
    if doc.get("kind") == "waybill":   # waybills normally carry no prices: missing price fields are expected
        unreadable = [u for u in unreadable if not any(k in u for k in ("price", "total", "kdv", "fiyat", "tutar"))]
    if unreadable:
        issues.append("Okunamayan alanlar: " + ", ".join(unreadable))
    return issues
