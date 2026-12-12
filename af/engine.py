"""The AutonomousFlow loop: Order -> Receive -> Verify -> Stock -> Answer.

Language understanding: fast rule-based Turkish first; when the rules don't understand a message
and an OpenAI key is configured, an LLM rewrites it into a supported command and it is retried.
Documents: real photos via an OpenAI vision model; sample fixtures remain as offline fallback.
"""
import datetime as dt
import json
import re
import threading

from .db import DB, DB_PATH
from .documents import FixtureExtractor, VisionExtractor, validate
from .matching import match_in_text, match_line
from .textutil import fmt_eta, fmt_qty, fmt_try, numbers, parse_eta, tr_lower

YES = re.compile(r"\b(gönder|onayla|evet|tamam|olur|ayır)")
NO = re.compile(r"\b(iptal|hayır|vazgeç|gerek yok)")
CUSTOMER = "Zeynep H."
STAGE_LABEL = {"ORDER": "Sipariş", "RECEIVE": "Teslim alma", "VERIFY": "Kontrol",
               "STOCK": "Stok", "ANSWER": "Müşteri", "INTEL": "Tedarikçi zekâsı"}


class Engine:
    def __init__(self, db_path=DB_PATH, now=None, ai=None):
        self.db = DB(db_path)
        self.lock = threading.RLock()
        self.extractor = FixtureExtractor()
        self.ai = ai if ai is not None and ai.live else None
        self.vision = VisionExtractor(self.ai) if self.ai else None
        self._retrying = False
        self._now = now or dt.datetime.now
        self.reset()

    # ------------------------------------------------------------------ infra
    def now(self):
        return self._now()

    def ts(self):
        return self.now().isoformat(timespec="seconds")

    def reset(self):
        with self.lock:
            self.db.reset(self.now())
            self.say("merchant", "Merhaba Mehmet Bey 👋 Sipariş verebilir, belge fotoğrafı ya da sesli not "
                                 "gönderebilirsiniz. Örnek: “Ahmet Toptan'dan 20 koli deterjan iste”")

    def say(self, pane, text, direction="out", voice=False, attachment=None):
        self.db.x("INSERT INTO messages(pane, direction, text, voice, attachment, created_at) VALUES (?,?,?,?,?,?)",
                  (pane, direction, text, int(voice), json.dumps(attachment) if attachment else None, self.ts()))

    def event(self, stage, text):
        self.db.x("INSERT INTO events(stage, text, created_at) VALUES (?,?,?)", (stage, text, self.ts()))

    def get_pending(self, pane):
        r = self.db.one("SELECT data FROM pending WHERE pane=?", (pane,))
        return json.loads(r["data"]) if r else None

    def set_pending(self, pane, data):
        self.db.x("INSERT OR REPLACE INTO pending VALUES (?,?)", (pane, json.dumps(data)))

    def clear_pending(self, pane):
        self.db.x("DELETE FROM pending WHERE pane=?", (pane,))

    def product(self, pid):
        return self.db.one("SELECT * FROM products WHERE id=?", (pid,))

    def supplier(self, sid):
        return self.db.one("SELECT * FROM suppliers WHERE id=?", (sid,))

    def match_supplier(self, text):
        t = tr_lower(text)
        for s in self.db.q("SELECT * FROM suppliers"):
            if any(k and k in t for k in s["match_keys"].split(",")):
                return s
        return None

    def confidence(self, p):
        days = (self.now() - dt.datetime.fromisoformat(p["last_confirmed_at"])).total_seconds() / 86400
        return ("high" if days < 2 else "medium" if days < 7 else "low"), days

    def held(self, pid):
        r = self.db.one("SELECT COALESCE(SUM(qty),0) q FROM reservations WHERE product_id=? AND status='held'", (pid,))
        return r["q"]

    def move(self, pid, delta, reason, po_id=None, source="", confirm=False):
        self.db.x("INSERT INTO stock_movements(product_id, delta, reason, po_id, source, created_at) "
                  "VALUES (?,?,?,?,?,?)", (pid, delta, reason, po_id, source, self.ts()))
        self.db.x("UPDATE products SET stock = stock + ? WHERE id=?", (delta, pid))
        if confirm:
            self.db.x("UPDATE products SET last_confirmed_at=?, last_confirmed_source=? WHERE id=?",
                      (self.ts(), source, pid))

    # ---------------------------------------------------------------- inbound
    def handle_message(self, pane, text, voice=False):
        text = (text or "").strip()
        if not text or pane not in ("merchant", "supplier", "customer"):
            return
        with self.lock:
            self.say(pane, text, "in", voice)
            {"merchant": self._merchant, "supplier": self._supplier, "customer": self._customer}[pane](text, voice)

    def _merchant(self, text, voice):
        t = tr_lower(text)
        p = self.get_pending("merchant")
        if p and YES.search(t):
            return self._confirm_pending(p)
        if p and NO.search(t):
            self.clear_pending("merchant")
            if p["kind"] == "send_po":
                self.db.x("UPDATE purchase_orders SET status='cancelled' WHERE id=?", (p["po_id"],))
            return self.say("merchant", "Tamam, iptal edildi.")
        if re.search(r"sat(tık|tim|tım|ıldı|ış)", t):
            return self._sales(text, voice)
        if "sayım" in t or "saydık" in t:
            return self._count(text)
        if re.search(r"kırık|hasarl|bozuk|patla|ezik", t):
            return self._damage(text, voice)
        if re.search(r"\biste|sipariş|söyle", t):
            return self._order(text)
        self._fallback("merchant", text, voice, "Anlayamadım 🤔 Şunları yapabilirim: sipariş (“Ahmet Toptan'dan 20 koli deterjan iste”), "
                             "fatura/irsaliye fotoğrafı, hasar notu (“2 koli kırık geldi”), satış (“bugün 3 şampuan sattık”), "
                             "sayım (“sayım: 9 şampuan”).")

    # ------------------------------------------------------------ 1 · ORDER
    def _order(self, text):
        sup, pid, nums = self.match_supplier(text), match_in_text(self.db, text), numbers(text)
        if not (sup and pid and nums):
            return self._fallback("merchant", text, False, "Siparişi tam anlayamadım. Tedarikçi, miktar ve ürün "
                                                           "lazım — örn. “Ahmet Toptan'dan 20 koli deterjan iste”.")
        p, qty = self.product(pid), nums[0]
        last = self.db.one("SELECT unit_price FROM prices WHERE supplier_id=? AND product_id=? "
                           "ORDER BY date DESC LIMIT 1", (sup["id"], pid))
        price = last["unit_price"] if last else None
        po = self.db.x("INSERT INTO purchase_orders(supplier_id, status, created_at) VALUES (?,?,?)",
                       (sup["id"], "draft", self.ts()))
        self.db.x("INSERT INTO po_lines(po_id, product_id, qty, agreed_price) VALUES (?,?,?,?)", (po, pid, qty, price))
        self.set_pending("merchant", {"kind": "send_po", "po_id": po})
        price_txt = f"₺{fmt_try(price)} (son anlaşılan fiyat)" if price else "tedarikçiden teyit edilecek"
        total_txt = f"\nToplam: ₺{fmt_try(price * qty)} + KDV" if price else ""
        self.say("merchant", f"📝 Sipariş taslağı #{po}\n{sup['name']} → {fmt_qty(qty)} {p['unit']} {p['name']}\n"
                             f"Birim fiyat: {price_txt}{total_txt}\n\nTedarikçiye göndereyim mi? (gönder / iptal)")
        self.event("ORDER", f"Taslak #{po}: {sup['name']} · {fmt_qty(qty)} {p['unit']} {p['name']}")

    def _confirm_pending(self, p):
        self.clear_pending("merchant")
        if p["kind"] == "send_po":
            po = self.db.one("SELECT * FROM purchase_orders WHERE id=?", (p["po_id"],))
            sup = self.supplier(po["supplier_id"])
            ln = self.db.one("SELECT * FROM po_lines WHERE po_id=?", (po["id"],))
            prod = self.product(ln["product_id"])
            self.db.x("UPDATE purchase_orders SET status='sent' WHERE id=?", (po["id"],))
            price = f" Birim fiyat son anlaştığımız gibi ₺{fmt_try(ln['agreed_price'])} + KDV." if ln["agreed_price"] else ""
            self.say("supplier", f"Merhaba, {fmt_qty(ln['qty'])} {prod['unit']} {prod['name']} sipariş etmek istiyoruz.{price} "
                                 f"Teslim zamanını bildirir misiniz?\n— Mehmet Bey (AutonomousFlow ile gönderildi)")
            self.say("merchant", f"✅ Sipariş #{po['id']} {sup['name']}'a gönderildi. Teslim tarihini bekliyorum.")
            self.event("ORDER", f"Sipariş #{po['id']} tedarikçiye gönderildi (onaylı fiyat ₺{fmt_try(ln['agreed_price'] or 0)})")
        elif p["kind"] == "send_recon":
            po = self.db.one("SELECT * FROM purchase_orders WHERE id=?", (p["po_id"],))
            sup = self.supplier(po["supplier_id"])
            items = self.db.q("SELECT * FROM discrepancies WHERE po_id=? AND status='open' ORDER BY id", (po["id"],))
            if not items:
                return self.say("merchant", "Gönderilecek açık fark kalmadı.")
            total = sum(i["amount"] for i in items)
            docs = ", ".join(d["doc_no"] for d in self.db.q("SELECT doc_no FROM documents WHERE po_id=?", (po["id"],)))
            lines = "\n".join(f"• {i['detail']} = ₺{fmt_try(i['amount'])}" for i in items)
            self.say("supplier", f"Merhaba, {docs} no'lu belgeleriniz siparişimiz (#{po['id']}) ile karşılaştırıldı:\n"
                                 f"{lines}\nToplam ₺{fmt_try(total)} farkın cari hesabımıza mahsup edilmesini rica ederiz. "
                                 f"Teşekkürler.\n— Mehmet Bey")
            self.db.x("UPDATE discrepancies SET status='claimed' WHERE po_id=? AND status='open'", (po["id"],))
            claimed = self.db.one("SELECT COALESCE(SUM(amount),0) a FROM discrepancies WHERE status='claimed'")["a"]
            self.say("merchant", f"📤 Mutabakat {sup['name']}'a gönderildi. Bu ay geri istenen toplam: ₺{fmt_try(claimed)}")
            self.event("VERIFY", f"Mutabakat gönderildi: ₺{fmt_try(total)} ({sup['name']})")

    # ------------------------------------------------------ supplier replies
    def _supplier(self, text, voice):
        t = tr_lower(text)
        po = self.db.one("SELECT * FROM purchase_orders WHERE status='sent' ORDER BY id DESC LIMIT 1")
        if po and re.search(r"tamam|olur|onay|hazırl|teslim|gönderiyoruz", t):
            eta, sure = parse_eta(text, self.now())
            self.db.x("UPDATE purchase_orders SET status='confirmed', eta=?, eta_confident=? WHERE id=?",
                      (eta.isoformat(timespec="minutes") if eta else None, int(sure), po["id"]))
            sup = self.supplier(po["supplier_id"])
            when = fmt_eta(eta.isoformat() if eta else None, self.now())
            self.say("merchant", f"🤝 {sup['name']} sipariş #{po['id']}'i onayladı. Teslim: {when}."
                                 + ("" if sure else " (saat net değil)"))
            self.event("ORDER", f"Sipariş #{po['id']} onaylandı · ETA {when}")
        else:
            self.say("merchant", f"💬 Tedarikçi yazdı: “{text}”")

    # ---------------------------------------------------------- 5 · ANSWER
    def _customer(self, text, voice):
        t = tr_lower(text)
        p = self.get_pending("customer")
        if p and YES.search(t):
            return self._reserve(p)
        if p and NO.search(t):
            self.clear_pending("customer")
            return self.say("customer", "Tamamdır, başka bir şey olursa buradayım 🙂")
        pid = match_in_text(self.db, text)
        if not pid and self._ai_retry("customer", text, voice):
            return
        if not pid:
            self.say("customer", "Sorunuzu ekibimize iletiyorum, kısa süre içinde dönüş yapacağız 🙏")
            self.say("merchant", f"❓ Müşteri sorusu otomatik yanıtlanamadı: “{text}” — yanıtınız gerekiyor.")
            self.db.x("INSERT INTO demand(product_id, query, outcome, created_at) VALUES (?,?,?,?)",
                      (None, text, "escalated", self.ts()))
            return self.event("ANSWER", "Müşteri sorusu işletmeye aktarıldı")
        prod = self.product(pid)
        avail = prod["stock"] - self.held(pid)
        conf, days = self.confidence(prod)
        if avail > 0 and conf == "low":
            self.say("customer", f"{prod['name']} büyük ihtimalle stokta var, hemen teyit edip yazıyorum 🙏")
            self.say("merchant", f"⚠️ Müşteri {prod['name']} soruyor. Kayıtta {fmt_qty(prod['stock'])} {prod['unit']} var ama "
                                 f"{int(days)} gündür sayılmadı. Kontrol edip yazar mısınız? (örn. “sayım: 9 şampuan”)")
            self.db.x("INSERT INTO demand(product_id, query, outcome, created_at) VALUES (?,?,?,?)",
                      (pid, text, "escalated", self.ts()))
            return self.event("ANSWER", f"Düşük güvenli stok → teyit istendi ({prod['name']})")
        if avail > 0:
            self.set_pending("customer", {"product_id": pid, "po_line_id": None})
            self.say("customer", f"Evet, {prod['name']} stokta var ✅ 1 {prod['unit']} sizin için ayırayım mı?")
            return self.event("ANSWER", f"Stoktan yanıt: {prod['name']} ({fmt_qty(avail)} {prod['unit']})")
        incoming = self.db.one(
            "SELECT l.id line_id, o.eta, o.status FROM po_lines l JOIN purchase_orders o ON o.id=l.po_id "
            "WHERE l.product_id=? AND o.status IN ('confirmed','sent') ORDER BY o.id DESC LIMIT 1", (pid,))
        if incoming and incoming["status"] == "confirmed" and incoming["eta"]:
            self.set_pending("customer", {"product_id": pid, "po_line_id": incoming["line_id"]})
            self.say("customer", f"Şu an stokta yok, ama {fmt_eta(incoming['eta'], self.now())} tedarikçiden geliyor 🚚 "
                                 f"1 {prod['unit']} sizin için ayırayım mı?")
            return self.event("ANSWER", f"Gelen siparişten ETA ile yanıt: {prod['name']}")
        if incoming:
            self.set_pending("customer", {"product_id": pid, "po_line_id": incoming["line_id"]})
            self.say("customer", f"Şu an stokta yok; siparişini verdik, teslim tarihi netleşmedi. "
                                 f"Gelince sizin için 1 {prod['unit']} ayırayım mı?")
            return self.event("ANSWER", f"Onaysız siparişe göre yanıt: {prod['name']}")
        self.set_pending("customer", {"product_id": pid, "po_line_id": None})
        self.say("customer", f"{prod['name']} şu an stokta yok. Gelince size haber vereyim mi?")
        self.say("merchant", f"📈 Müşteri {prod['name']} istedi; stok 0 ve açık sipariş yok. "
                             f"Sipariş vermek için örn. “Ahmet Toptan'dan 20 koli {prod['name'].split()[0].lower()} iste”.")
        self.db.x("INSERT INTO demand(product_id, query, outcome, created_at) VALUES (?,?,?,?)",
                  (pid, text, "out_of_stock", self.ts()))
        self.event("ANSWER", f"Stok yok, talep işletmeye bildirildi: {prod['name']}")

    def _reserve(self, p):
        self.clear_pending("customer")
        prod = self.product(p["product_id"])
        avail = prod["stock"] - self.held(prod["id"])
        status = "held" if avail >= 1 else "waiting"
        self.db.x("INSERT INTO reservations(customer, product_id, qty, po_line_id, status, created_at) VALUES (?,?,?,?,?,?)",
                  (CUSTOMER, prod["id"], 1, p["po_line_id"], status, self.ts()))
        if status == "held":
            self.say("customer", f"✅ 1 {prod['unit']} {prod['name']} sizin için ayrıldı. Mağazadan alabilirsiniz.")
        else:
            self.say("customer", f"✅ Not ettim! Ürün gelir gelmez 1 {prod['unit']} sizin için ayrılacak ve size yazacağım.")
        self.event("ANSWER", f"Rezervasyon ({'stoktan' if status == 'held' else 'gelen siparişe'}): {CUSTOMER} · {prod['name']}")

    # --------------------------------------------------- 2 · RECEIVE (docs)
    def handle_document(self, kind):
        """Offline fallback: one of the two sample documents."""
        if kind not in ("invoice", "waybill"):
            return
        self.ingest(self.extractor.extract(kind))

    def handle_photo(self, data_url, thumb=None):
        """Real photo -> vision model -> the same pipeline. Runs the slow API call outside the lock."""
        if not self.vision:
            with self.lock:
                self.say("merchant", "📷 Fotoğraf", "in", attachment={"image": thumb or data_url})
                return self.say("merchant", "⚠️ Canlı belge okuma kapalı (OPENAI_API_KEY yok). "
                                            "Örnek belge butonlarını kullanabilirsiniz.")
        try:
            doc = self.vision.extract_image(data_url)
        except Exception as e:  # noqa: BLE001 - show the failure in the chat instead of crashing the demo
            with self.lock:
                self.say("merchant", "📷 Fotoğraf", "in", attachment={"image": thumb or data_url})
                return self.say("merchant", f"⚠️ Belge okunamadı ({str(e)[:120]}). Daha net bir fotoğraf deneyin.")
        if not doc["lines"]:
            with self.lock:
                self.say("merchant", "📷 Fotoğraf", "in", attachment={**doc, "image": thumb})
                return self.say("merchant", "⚠️ Belgede ürün satırı bulamadım. Fotoğrafı yakından ve düz çekebilir misiniz?")
        self.ingest(doc, image=thumb)

    def handle_voice(self, pane, audio: bytes, mime: str):
        if not self.ai:
            return self.handle_message(pane, "(sesli not çözümlenemedi: canlı ses kapalı)", voice=True)
        try:
            text = self.ai.transcribe(audio, mime)
        except Exception as e:  # noqa: BLE001
            with self.lock:
                return self.say(pane, f"⚠️ Sesli not çözümlenemedi ({str(e)[:120]}).")
        self.handle_message(pane, text or "(boş ses kaydı)", voice=True)

    def ingest(self, doc, image=None):
        kind = doc["kind"]
        with self.lock:
            label = "Fatura" if kind == "invoice" else "İrsaliye"
            if not doc.get("doc_no"):
                doc["doc_no"] = f"FOTO-{self.db.one('SELECT COUNT(*) c FROM documents')['c'] + 1}"
            self.say("merchant", f"📷 {label} fotoğrafı", "in", attachment={**doc, "image": image} if image else doc)
            if self.db.one("SELECT id FROM documents WHERE doc_no=?", (doc["doc_no"],)):
                return self.say("merchant", f"Bu belge ({doc['doc_no']}) zaten işlendi 👍")
            sup = self.match_supplier(doc["supplier"])
            po = None
            if sup:
                po = self.db.one("SELECT * FROM purchase_orders WHERE supplier_id=? AND status IN "
                                 "('confirmed','sent','received') ORDER BY id DESC LIMIT 1", (sup["id"],))
            po_id = po["id"] if po else None
            doc_id = self.db.x("INSERT INTO documents(kind, doc_no, supplier_id, po_id, data, created_at) VALUES (?,?,?,?,?,?)",
                               (kind, doc["doc_no"], sup["id"] if sup else None, po_id, json.dumps(doc), self.ts()))
            issues = validate(doc)
            out = [f"📄 {label} okundu: {doc['doc_no']} · {sup['name'] if sup else doc['supplier']}"]
            out.append(f"🔗 Sipariş #{po_id} ile eşleştirildi" if po_id else "⚠️ Bu teslimata ait sipariş bulunamadı (siparişsiz teslimat)")
            for ln in doc["lines"]:
                pid, score, method = match_line(self.db, ln["name"])
                self.db.x("INSERT INTO doc_lines(document_id, raw_name, product_id, qty, unit_price, match_score, match_method) "
                          "VALUES (?,?,?,?,?,?,?)", (doc_id, ln["name"], pid, ln["qty"], ln.get("unit_price"), score, method))
                if not pid:
                    out.append(f"❓ “{ln['name']}” kataloğa eşleşmedi — yeni ürün mü? (onayınız gerekli)")
                    continue
                prod = self.product(pid)
                price_txt = f" × ₺{fmt_try(ln['unit_price'])}" if ln.get("unit_price") is not None else ""
                out.append(f"• “{ln['name']}” → {prod['name']} (%{int(score * 100)} {method}) · {fmt_qty(ln['qty'])} {prod['unit']}{price_txt}")
                if kind == "invoice" and sup and ln.get("unit_price") is not None:
                    self.db.x("INSERT INTO prices(supplier_id, product_id, unit_price, date, source) VALUES (?,?,?,?,?)",
                              (sup["id"], pid, ln["unit_price"], self.ts(), "fatura"))
                if kind == "waybill":
                    self.move(pid, ln["qty"], "receipt", po_id, "irsaliye", confirm=True)
            out.append("✔️ Tutarlar doğrulandı (satır × fiyat, ara toplam, KDV)" if kind == "invoice" and not issues
                       else "" if not issues else "⚠️ Kontrol: " + "; ".join(issues))
            self.say("merchant", "\n".join(x for x in out if x))
            self.event("RECEIVE", f"{label} {doc['doc_no']} okundu → sipariş #{po_id or '—'}")
            if kind == "waybill":
                if po_id:
                    self.db.x("UPDATE purchase_orders SET status='received' WHERE id=?", (po_id,))
                self.event("STOCK", "İrsaliyedeki miktarlar stoğa eklendi")
                self._fulfil_reservations()
            if po_id:
                self._verify(po_id)

    def _fulfil_reservations(self):
        for r in self.db.q("SELECT * FROM reservations WHERE status='waiting' ORDER BY id"):
            prod = self.product(r["product_id"])
            if prod["stock"] - self.held(prod["id"]) >= r["qty"]:
                self.db.x("UPDATE reservations SET status='held' WHERE id=?", (r["id"],))
                self.say("customer", f"📦 Müjde! {prod['name']} geldi ve {fmt_qty(r['qty'])} {prod['unit']} sizin için ayrıldı. "
                                     f"Bugün mağazadan alabilirsiniz.")
                self.event("ANSWER", f"Rezervasyon karşılandı, müşteriye haber verildi: {r['customer']}")

    # ------------------------------------------------------------ 3 · VERIFY
    def _verify(self, po_id):
        po = self.db.one("SELECT * FROM purchase_orders WHERE id=?", (po_id,))
        sup = self.supplier(po["supplier_id"])
        inv, wb = {}, {}
        for r in self.db.q("SELECT l.*, d.kind FROM doc_lines l JOIN documents d ON d.id=l.document_id "
                           "WHERE d.po_id=? AND l.product_id IS NOT NULL", (po_id,)):
            if r["kind"] == "invoice":
                q, _ = inv.get(r["product_id"], (0, 0))
                inv[r["product_id"]] = (q + r["qty"], r["unit_price"])
            else:
                wb[r["product_id"]] = wb.get(r["product_id"], 0) + r["qty"]
        dmg = {r["product_id"]: -r["d"] for r in self.db.q(
            "SELECT product_id, SUM(delta) d FROM stock_movements WHERE po_id=? AND reason='damage' GROUP BY product_id", (po_id,))}
        changed, new_hike, first_hike = False, None, None
        for ln in self.db.q("SELECT * FROM po_lines WHERE po_id=?", (po_id,)):
            pid, agreed = ln["product_id"], ln["agreed_price"]
            unit = self.product(pid)["unit"]
            items = []
            delivered = wb.get(pid)
            if pid in inv:
                iq, ip = inv[pid]
                if agreed and ip > agreed + 0.005:
                    basis = delivered if delivered is not None else iq
                    pct = round((ip - agreed) / agreed * 100)
                    items.append(("price", f"Fiyat farkı: anlaşılan ₺{fmt_try(agreed)} → faturada ₺{fmt_try(ip)} "
                                           f"(+%{pct}) × {fmt_qty(basis)} {unit}", basis * (ip - agreed)))
                    new_hike = (pid, agreed, ip, pct)
                if delivered is not None and iq > delivered:
                    items.append(("short", f"Eksik teslimat: faturada {fmt_qty(iq)}, irsaliyede {fmt_qty(delivered)} → "
                                           f"{fmt_qty(iq - delivered)} {unit} × ₺{fmt_try(ip)}", (iq - delivered) * ip))
            if dmg.get(pid, 0) > 0 and agreed:
                items.append(("damage", f"Hasarlı ürün: {fmt_qty(dmg[pid])} {unit} × ₺{fmt_try(agreed)}", dmg[pid] * agreed))
            for typ, detail, amount in items:
                ex = self.db.one("SELECT * FROM discrepancies WHERE po_id=? AND product_id=? AND type=?", (po_id, pid, typ))
                if ex is None:
                    self.db.x("INSERT INTO discrepancies(po_id, supplier_id, product_id, type, detail, amount, status) "
                              "VALUES (?,?,?,?,?,?, 'open')", (po_id, sup["id"], pid, typ, detail, amount))
                    changed = True
                    if typ == "price":
                        first_hike = new_hike
                        self.event("VERIFY", f"Sessiz zam tespit edildi: +%{new_hike[3]} ({sup['name']})")
                elif abs(ex["amount"] - amount) > 0.005:
                    self.db.x("UPDATE discrepancies SET detail=?, amount=?, status='open' WHERE id=?", (detail, amount, ex["id"]))
                    changed = True
        if not changed:
            return
        rows = self.db.q("SELECT * FROM discrepancies WHERE po_id=? ORDER BY id", (po_id,))
        open_total = sum(r["amount"] for r in rows if r["status"] == "open")
        lines = "\n".join(f"• {r['detail']} = ₺{fmt_try(r['amount'])}" + (" (gönderildi)" if r["status"] == "claimed" else "")
                          for r in rows)
        waiting = "" if wb else "\n(İrsaliye gelince miktar kontrolü de yapılacak.)"
        self.say("merchant", f"🧾 {sup['name']} ile mutabakat (sipariş #{po_id}): lehinize ₺{fmt_try(open_total)} fark\n"
                             f"{lines}{waiting}\n\nTedarikçiye mutabakat mesajı taslağı hazır — göndereyim mi? (gönder)")
        self.set_pending("merchant", {"kind": "send_recon", "po_id": po_id})
        self.event("VERIFY", f"Mutabakat güncellendi: lehinize ₺{fmt_try(open_total)}")
        if first_hike:
            self._recommend(first_hike[0], sup["id"], first_hike[1])

    # ------------------------------------------------------- supplier intel
    def _recommend(self, pid, current_sid, agreed):
        since = (self.now() - dt.timedelta(days=60)).isoformat()
        alt = self.db.one("SELECT p.*, s.name FROM prices p JOIN suppliers s ON s.id=p.supplier_id WHERE p.product_id=? "
                          "AND p.supplier_id<>? AND p.date>=? ORDER BY p.unit_price LIMIT 1", (pid, current_sid, since))
        if alt and alt["unit_price"] < agreed:
            pct = round((agreed - alt["unit_price"]) / agreed * 100)
            days = (self.now() - dt.datetime.fromisoformat(alt["date"])).days
            self.say("merchant", f"💡 Alternatif: {alt['name']} aynı ürünü {days} gün önce ₺{fmt_try(alt['unit_price'])}'e verdi "
                                 f"(anlaşılan fiyattan %{pct} ucuz). Bir sonraki siparişte teklif isteyeyim mi?")
            self.event("INTEL", f"Daha ucuz tedarikçi önerildi: {alt['name']} (−%{pct})")

    # ------------------------------------------------------------- 4 · STOCK
    def _pairs(self, text):
        """'12 deterjan, 5 şampuan' -> [(pid, 12), (pid, 5)]"""
        out = []
        for chunk in re.split(r",|\bve\b|;|\n", text):
            pid, nums = match_in_text(self.db, chunk), numbers(chunk)
            if pid and nums:
                out.append((pid, nums[0]))
        return out

    def _sales(self, text, voice):
        pairs = self._pairs(text)
        if not pairs:
            return self._fallback("merchant", text, voice, "Satışları anlayamadım. Örn. “bugün 12 deterjan, 5 şampuan sattık”.")
        out = []
        for pid, n in pairs:
            self.move(pid, -n, "sale", source="sesli not" if voice else "mesaj")
            p = self.product(pid)
            warn = " ⚠️ kayıt eksiye düştü, sayım önerilir" if p["stock"] < 0 else ""
            low = " 🔻 kritik seviyenin altında" if 0 <= p["stock"] <= p["reorder_level"] else ""
            out.append(f"• {p['name']}: −{fmt_qty(n)} → kalan {fmt_qty(p['stock'])} {p['unit']}{warn}{low}")
        self.say("merchant", "📉 Satışlar stoktan düşüldü:\n" + "\n".join(out))
        self.event("STOCK", f"Satış işlendi ({len(pairs)} kalem)")

    def _count(self, text):
        pairs = self._pairs(text)
        if not pairs:
            return self._fallback("merchant", text, False, "Sayımı anlayamadım. Örn. “sayım: 9 şampuan”.")
        out = []
        for pid, n in pairs:
            p = self.product(pid)
            self.move(pid, n - p["stock"], "count", source="sayım", confirm=True)
            out.append(f"• {p['name']}: {fmt_qty(p['stock'])} → {fmt_qty(n)} {p['unit']} (güven: yüksek)")
        self.say("merchant", "🔢 Sayım kaydedildi:\n" + "\n".join(out))
        self.event("STOCK", f"Sayım düzeltmesi ({len(pairs)} kalem)")
        # A pending low-confidence customer question can now be answered.
        for pid, _ in pairs:
            q = self.db.one("SELECT * FROM demand WHERE product_id=? AND outcome='escalated' ORDER BY id DESC LIMIT 1", (pid,))
            if q:
                self.db.x("UPDATE demand SET outcome='answered' WHERE id=?", (q["id"],))
                p = self.product(pid)
                if p["stock"] - self.held(pid) > 0:
                    self.set_pending("customer", {"product_id": pid, "po_line_id": None})
                    self.say("customer", f"Teyit ettim: {p['name']} stokta var ✅ 1 {p['unit']} ayırayım mı?")
                else:
                    self.say("customer", f"Kontrol ettim, maalesef {p['name']} şu an stokta yok. Gelince haber vereyim mi?")
                    self.set_pending("customer", {"product_id": pid, "po_line_id": None})
                self.event("ANSWER", f"Teyit sonrası müşteriye dönüldü: {p['name']}")

    def _damage(self, text, voice):
        nums = numbers(text)
        qty = nums[0] if nums else 1
        pid = match_in_text(self.db, text)
        po = self.db.one("SELECT * FROM purchase_orders WHERE status IN ('received','confirmed') ORDER BY id DESC LIMIT 1")
        if not pid and po:
            pid = self.db.one("SELECT product_id FROM po_lines WHERE po_id=? LIMIT 1", (po["id"],))["product_id"]
        if not pid:
            return self.say("merchant", "Hangi ürün hasarlı? Örn. “2 koli deterjan kırık geldi”.")
        po_id = po["id"] if po and self.db.one("SELECT 1 FROM po_lines WHERE po_id=? AND product_id=?", (po["id"], pid)) else None
        self.move(pid, -qty, "damage", po_id, "sesli not" if voice else "mesaj")
        p = self.product(pid)
        self.say("merchant", f"🎙️ Not alındı: {fmt_qty(qty)} {p['unit']} {p['name']} hasarlı → stoktan düşüldü "
                             f"(sağlam stok: {fmt_qty(p['stock'])} {p['unit']}).")
        self.event("VERIFY", f"Hasar kaydı: {fmt_qty(qty)} {p['unit']} {p['name']}")
        if po_id:
            self._verify(po_id)

    # ------------------------------------------------------------- read model
    def state(self):
        with self.lock:
            now = self.now()
            msgs = {"merchant": [], "supplier": [], "customer": []}
            for m in self.db.q("SELECT * FROM messages ORDER BY id"):
                m["attachment"] = json.loads(m["attachment"]) if m["attachment"] else None
                msgs[m["pane"]].append(m)
            products = []
            for p in self.db.q("SELECT * FROM products ORDER BY id"):
                conf, days = self.confidence(p)
                products.append({**p, "held": self.held(p["id"]), "confidence": conf, "days": round(days, 1)})
            orders = []
            for o in self.db.q("SELECT o.*, s.name supplier FROM purchase_orders o JOIN suppliers s ON s.id=o.supplier_id "
                               "ORDER BY o.id DESC"):
                o["eta_text"] = fmt_eta(o["eta"], now) if o["eta"] else None
                o["lines"] = self.db.q("SELECT l.*, p.name product, p.unit FROM po_lines l JOIN products p ON p.id=l.product_id "
                                       "WHERE po_id=?", (o["id"],))
                orders.append(o)
            recon = []
            for po in self.db.q("SELECT DISTINCT d.po_id, s.name supplier FROM discrepancies d "
                                "JOIN suppliers s ON s.id=d.supplier_id ORDER BY d.po_id DESC"):
                items = self.db.q("SELECT * FROM discrepancies WHERE po_id=? ORDER BY id", (po["po_id"],))
                recon.append({**po, "items": items, "total": sum(i["amount"] for i in items)})
            suppliers = []
            for s in self.db.q("SELECT * FROM suppliers ORDER BY id"):
                d = {t: self.db.one("SELECT COALESCE(SUM(amount),0) a FROM discrepancies WHERE supplier_id=? AND type=?",
                                    (s["id"], t))["a"] for t in ("price", "short", "damage")}
                trend = [r["unit_price"] for r in self.db.q(
                    "SELECT unit_price FROM prices WHERE supplier_id=? AND product_id=1 ORDER BY date", (s["id"],))]
                suppliers.append({"name": s["name"], "orders": self.db.one(
                    "SELECT COUNT(*) c FROM purchase_orders WHERE supplier_id=? AND status<>'draft' AND status<>'cancelled'",
                    (s["id"],))["c"], **d, "net": sum(d.values()), "trend": trend})
            res = self.db.q("SELECT r.*, p.name product FROM reservations r JOIN products p ON p.id=r.product_id ORDER BY r.id DESC")
            kpis = {
                "detected": self.db.one("SELECT COALESCE(SUM(amount),0) a FROM discrepancies")["a"],
                "claimed": self.db.one("SELECT COALESCE(SUM(amount),0) a FROM discrepancies WHERE status='claimed'")["a"],
                "open_orders": self.db.one("SELECT COUNT(*) c FROM purchase_orders WHERE status IN ('sent','confirmed')")["c"],
                "reservations": self.db.one("SELECT COUNT(*) c FROM reservations WHERE status IN ('held','waiting')")["c"],
                "manual_entries": 0,
            }
            events = [{**e, "label": STAGE_LABEL.get(e["stage"], e["stage"])}
                      for e in self.db.q("SELECT * FROM events ORDER BY id DESC LIMIT 40")]
            return {"messages": msgs, "products": products, "orders": orders, "reconciliation": recon,
                    "suppliers": suppliers, "reservations": res, "events": events, "kpis": kpis,
                    "modes": self.modes()}

    def modes(self):
        if self.ai:
            return {"live": True, "extractor": self.vision.label,
                    "stt": f"Ses: OpenAI {self.ai.stt_model or '— (model yok)'}",
                    "nlu": f"Dil anlama: kurallar + OpenAI {self.ai.model} yedeği"}
        return {"live": False, "extractor": "Belge okuma: yalnızca örnek belgeler (OpenAI anahtarı yok)",
                "stt": "Ses: simülasyon (transkript elle girilir)", "nlu": "Dil anlama: yalnızca kurallar"}

    # ------------------------------------------------------- LLM fallback
    def _fallback(self, pane, text, voice, msg):
        if not self._ai_retry(pane, text, voice):
            self.say(pane, msg)

    def _ai_retry(self, pane, text, voice):
        """Ask the LLM to rewrite an unrecognised message into a supported command, then retry once."""
        if not self.ai or self._retrying:
            return False
        try:
            canonical = self._canonicalize(pane, text)
        except Exception:  # noqa: BLE001 - offline or API error: fall back to the rule-based reply
            return False
        if not canonical or tr_lower(canonical.strip()) == tr_lower(text.strip()):
            return False
        self._retrying = True
        try:
            self.event("ANSWER" if pane == "customer" else "STOCK" if "sat" in tr_lower(canonical) else "ORDER",
                       f"LLM yorumladı: “{text[:50]}” → “{canonical}”")
            {"merchant": self._merchant, "customer": self._customer, "supplier": self._supplier}[pane](canonical, voice)
        finally:
            self._retrying = False
        return True

    def _canonicalize(self, pane, text):
        products = ", ".join(p["name"] for p in self.db.q("SELECT name FROM products"))
        suppliers = ", ".join(s["name"] for s in self.db.q("SELECT name FROM suppliers"))
        forms = {
            "merchant": ["<Tedarikçi>'dan <miktar> koli <ürün> iste   (sipariş)", "gönder   (bekleyen taslağı onayla)",
                         "iptal", "<miktar> koli <ürün> kırık geldi   (hasar)",
                         "bugün <miktar> <ürün>, <miktar> <ürün> sattık   (satış)", "sayım: <miktar> <ürün>   (sayım)"],
            "customer": ["<ürün> var mı?", "evet", "hayır"],
            "supplier": ["tamam, <yarın|bugün> <SS:DD>'de teslim   (sipariş onayı)"],
        }[pane]
        r = self.ai.chat_json([
            {"role": "system", "content":
                "Bir Türk KOBİ'sinin mesaj asistanısın. Gelen serbest mesajı, aşağıdaki desteklenen komut "
                "kalıplarından birine çevir. Ürün ve tedarikçi adlarını verilen listelerden seç. "
                "Mesaj hiçbir kalıba uymuyorsa null döndür. Yalnızca JSON: {\"canonical\": string|null}\n"
                f"Kalıplar:\n- " + "\n- ".join(forms) + f"\nÜrünler: {products}\nTedarikçiler: {suppliers}"},
            {"role": "user", "content": text},
        ], timeout=30)
        return r.get("canonical")
