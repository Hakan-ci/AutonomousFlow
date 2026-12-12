"""Runs the SPEC §6 golden path end-to-end against an in-memory database."""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from af.engine import Engine  # noqa: E402

NOW = dt.datetime(2026, 12, 12, 9, 0)


def last(engine, pane):
    return engine.state()["messages"][pane][-1]["text"]


class GoldenPath(unittest.TestCase):
    def test_full_loop(self):
        e = Engine(":memory:", now=lambda: NOW)
        # 1 ORDER
        e.handle_message("merchant", "Ahmet Toptan'dan 20 koli deterjan iste", voice=True)
        self.assertIn("₺840", last(e, "merchant"))
        e.handle_message("merchant", "gönder")
        self.assertIn("20 koli Matik Deterjan 4kg", last(e, "supplier"))
        e.handle_message("supplier", "Tamam, yarın 11:00'de teslim ederiz.")
        self.assertIn("yarın 11:00", last(e, "merchant"))
        # 5 ANSWER before delivery (ETA from the confirmed order)
        e.handle_message("customer", "Merhaba, deterjan var mı?")
        self.assertIn("yarın 11:00", last(e, "customer"))
        e.handle_message("customer", "Evet, 1 koli ayırın lütfen")
        # 2 RECEIVE + 3 VERIFY
        e.handle_document("invoice")
        e.handle_document("waybill")
        self.assertIn("geldi", last(e, "customer"))          # reservation fulfilled
        e.handle_message("merchant", "2 koli kırık geldi", voice=True)
        s = e.state()
        recon = s["reconciliation"][0]
        amounts = {i["type"]: i["amount"] for i in recon["items"]}
        self.assertEqual(amounts, {"price": 1800, "short": 1880, "damage": 1680})
        self.assertEqual(recon["total"], 5360)
        # 4 STOCK: 18 received − 2 damaged
        self.assertEqual(s["products"][0]["stock"], 16)
        self.assertEqual(s["products"][0]["held"], 1)
        # Send reconciliation
        e.handle_message("merchant", "gönder")
        self.assertIn("5.360", last(e, "supplier"))
        self.assertEqual(e.state()["kpis"]["claimed"], 5360)

    def test_low_confidence_stock_is_hedged(self):
        e = Engine(":memory:", now=lambda: NOW)
        e.handle_message("customer", "Şampuan var mı?")
        self.assertIn("büyük ihtimalle", last(e, "customer"))
        e.handle_message("merchant", "sayım: 9 şampuan")
        self.assertIn("Teyit ettim", last(e, "customer"))

    def test_abbreviated_invoice_line_matches_and_is_learned(self):
        e = Engine(":memory:", now=lambda: NOW)
        e.handle_document("invoice")
        self.assertIn("“DET. MATİK 4KG LMN” → Matik Deterjan 4kg", e.state()["messages"]["merchant"][-1]["text"])
        self.assertTrue(e.db.one("SELECT 1 FROM aliases WHERE learned=1"))


if __name__ == "__main__":
    unittest.main()
