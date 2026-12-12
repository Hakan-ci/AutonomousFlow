"""AI paths (vision, speech-to-text, LLM fallback) tested with a fake OpenAI client: no key, no cost."""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from af.engine import Engine  # noqa: E402

NOW = dt.datetime(2026, 12, 12, 9, 0)

INVOICE = {  # what a vision model typically returns: strings, Turkish number formats
    "kind": "invoice", "title": "FATURA", "supplier": "Ahmet Toptan Gıda ve Temizlik Ltd. Şti.",
    "doc_no": "AHT2026000123", "lines": [{"name": "DET. MATİK 4KG LMN", "qty": "20", "unit": "KOLİ",
                                          "unit_price": "940,00", "line_total": "18.800,00"}],
    "subtotal": "18.800,00", "kdv_rate": 20, "kdv": "3.760,00", "total": "22.560,00", "unreadable": []}
WAYBILL = {"kind": "irsaliye", "supplier": "Ahmet Toptan Gıda ve Temizlik Ltd. Şti.", "doc_no": "AHT-IRS-4471",
           "lines": [{"name": "Matik Deterjan 4 kg Limon", "qty": 18, "unit": "koli"}]}


class FakeAI:
    live, model, stt_model = True, "fake-model", "fake-stt"

    def __init__(self):
        self.next_doc = None
        self.canonical = None
        self.transcript = ""
        self.fail = False

    def chat_json(self, messages, timeout=90):
        if self.fail:
            raise RuntimeError("network down")
        if isinstance(messages[1]["content"], list):     # vision call
            return self.next_doc
        return {"canonical": self.canonical}

    def transcribe(self, audio, mime):
        return self.transcript


def last(e, pane):
    return e.state()["messages"][pane][-1]["text"]


class AIPaths(unittest.TestCase):
    def setUp(self):
        self.ai = FakeAI()
        self.e = Engine(":memory:", now=lambda: NOW, ai=self.ai)
        e = self.e
        e.handle_message("merchant", "Ahmet Toptan'dan 20 koli deterjan iste")
        e.handle_message("merchant", "gönder")
        e.handle_message("supplier", "Tamam, yarın 11:00'de teslim ederiz.")

    def test_photos_drive_the_same_reconciliation(self):
        self.ai.next_doc = INVOICE
        self.e.handle_photo("data:image/jpeg;base64,AAAA", "data:image/jpeg;base64,BB")
        self.ai.next_doc = WAYBILL
        self.e.handle_photo("data:image/jpeg;base64,AAAA")
        self.ai.transcript = "iki koli kırık geldi"
        self.e.handle_voice("merchant", b"fake-audio", "audio/webm")
        s = self.e.state()
        self.assertEqual(s["reconciliation"][0]["total"], 5360)
        self.assertEqual(s["products"][0]["stock"], 16)
        photo_msg = [m for m in s["messages"]["merchant"] if m["attachment"] and m["attachment"].get("image")]
        self.assertTrue(photo_msg)
        self.assertTrue(s["modes"]["live"])

    def test_llm_rewrites_unusual_phrasing(self):
        self.ai.canonical = "Ahmet Toptan'dan 10 koli şampuan iste"
        self.e.handle_message("merchant", "Ahmet abiye söyle şampuandan on koli yollasın")
        self.assertIn("10 koli Şampuan 500ml", last(self.e, "merchant"))

    def test_customer_fallback_then_escalation(self):
        self.ai.canonical = None
        self.e.handle_message("customer", "Pazar günü açık mısınız?")
        self.assertIn("ekibimize iletiyorum", last(self.e, "customer"))

    def test_api_failure_degrades_gracefully(self):
        self.ai.fail = True
        self.e.handle_photo("data:image/jpeg;base64,AAAA")
        self.assertIn("Belge okunamadı", last(self.e, "merchant"))
        self.e.handle_message("merchant", "şu an ne yapsak acaba")
        self.assertIn("Anlayamadım", last(self.e, "merchant"))


if __name__ == "__main__":
    unittest.main()
