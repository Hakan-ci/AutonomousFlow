# AutonomousFlow — 1-hour MVP

WhatsApp-style autonomous commerce loop for Turkish SMEs: **Order → Receive → Verify → Stock → Answer**.
See [SPEC.md](SPEC.md) (product) and [ARCHITECTURE_OPTIONS.md](ARCHITECTURE_OPTIONS.md) (decisions).

## Run

```bash
python3 server.py          # → http://127.0.0.1:8000   (PORT=xxxx to change)
python3 -m unittest discover -s tests -v
```

No installs needed: Python 3.10+ standard library only. Every server start resets to the demo seed, and so does the **↺ Demoyu sıfırla** button.

### Live AI mode (OpenAI)
Create a `.env` file in the project root (git-ignored):
```
OPENAI_API_KEY=sk-...
# optional overrides: OPENAI_MODEL=gpt-4.1   OPENAI_STT_MODEL=whisper-1
```
At startup the server prints `OpenAI: AÇIK · sohbet/görsel=<model> · ses=<model>`. The page footer shows **● CANLI AI**.
- **📷 Fotoğraf çek / yükle**: a real photo is read by the vision model. Print [/print/fatura.html](static/print/fatura.html) and [/print/irsaliye.html](static/print/irsaliye.html), then photograph them.
- **🎤** records a real voice note (click to start, click again to stop) and transcribes it in Turkish.
- Free-form messages the rules don't understand are rewritten by the LLM into a supported command.
- If the API fails, the chat shows a warning and the **📄 Örnek fatura / irsaliye** buttons still work offline.

## Demo script (click the chips in order, ~3 minutes)

| # | Pane | Chip | What to show |
|---|------|------|--------------|
| 1 | Mehmet Bey | 🎤 *Ahmet Toptan'dan 20 koli deterjan iste* → *gönder* | Order drafted at the last agreed price (₺840) and sent to the supplier |
| 2 | Ahmet Toptan | *Tamam, yarın 11:00'de teslim ederiz.* | Order confirmed with an ETA |
| 3 | Zeynep H. | *Deterjan var mı?* → *Evet, 1 koli ayırın* | Out of stock, so the agent quotes the ETA from the order and reserves against incoming stock |
| 4 | Mehmet Bey | 📷 photo of the printed invoice (or 📄 *Örnek fatura*) | Abbreviated line “DET. MATİK 4KG LMN” matched and learned. **12% silent price hike** caught, cheaper alternative suggested |
| 5 | Mehmet Bey | 📷 photo of the printed waybill (or 📄 *Örnek irsaliye*) | 18 of 20 boxes arrived, so a shortage is added. Stock updated, customer notified automatically |
| 6 | Mehmet Bey | 🎤 *2 koli kırık geldi* → *gönder* | Damage logged. Reconciliation of **₺5.360** sent to the supplier, and the headline counter updates |
| + | Zeynep H. / Mehmet Bey | *Şampuan var mı?* → *sayım: 9 şampuan* | Low-confidence stock gives a hedged answer, then the count confirms it |

## What's real vs. simulated in this MVP

| Part | Status |
|------|--------|
| Loop logic: orders, PO linking, price/quantity/damage checks, reconciliation, stock movements, confidence, reservations, supplier recommendation | **Real** ([af/engine.py](af/engine.py)) |
| Product matching (alias → abbreviation + fuzzy, learns new aliases) | **Real** ([af/matching.py](af/matching.py)) |
| Document arithmetic validators (qty × price, subtotal, KDV) | **Real** ([af/documents.py](af/documents.py)) |
| Turkish language understanding | Rules first; **OpenAI fallback** for unrecognised phrasing (live mode) |
| Reading the invoice/waybill photos | **OpenAI vision** in live mode ([af/documents.py](af/documents.py)); sample fixtures offline |
| Voice notes → text | **OpenAI speech-to-text** in live mode; offline, the 🎤 toggle marks typed text as voice |
| WhatsApp | **Simulated**: three-pane chat (D1-C) |

## Next steps after the hackathon
1. Move from "rules + LLM rewrite" to full LLM tool-calling. The stage methods in `Engine` are already the tools.
2. Add a channel adapter (Twilio/Meta) that calls `handle_message` / `handle_voice` / `handle_photo` from a webhook.
3. Parse e-Fatura / e-İrsaliye UBL-TR XML as a third extractor with the same output shape.

## Layout
```
server.py            HTTP server + JSON API (/api/state, /api/message, /api/document, /api/reset)
af/engine.py         the loop (one method group per stage)
af/matching.py       tiered product matching
af/documents.py      extractor adapter + validators
af/db.py             SQLite schema + demo seed (3 months of price history)
af/textutil.py       Turkish text, numbers, ETA, ₺ formatting
static/              three chat panes + live dashboard
data/documents/      synthetic invoice + waybill fixtures
tests/               golden-path tests
```
