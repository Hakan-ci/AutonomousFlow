# AutonomousFlow — Product Spec (MVP / 48h Hackathon)

> Status: **DRAFT v0.2**. Tech-agnostic on purpose. Anything marked `[OPEN → Dx]` is not decided yet; it points to a decision area in [ARCHITECTURE_OPTIONS.md](ARCHITECTURE_OPTIONS.md).
>
> **Changes since v0.1:** the three separate pillars are now one closed loop (**Order → Receive → Verify → Stock → Answer**). Added purchase-order drafting as the baseline for prices, quantities and delivery dates. Sales are now captured, so stock is no longer inbound-only, and stock carries a confidence level. Price checks now use the invoice and agreed order; the waybill is used mainly for quantities. E-documents are the main source, with paper as the fallback. "Deduction claims" are now presented as current-account reconciliation (cari hesap mutabakatı). Added a cold-start onboarding flow, a business model and ROI metric, and a risks section.

---

## 1. Vision

**AutonomousFlow is the WhatsApp agent that orders from your suppliers, checks what actually arrives, and tells your customers the truth about stock.**

It serves Turkish wholesale and retail SMEs (KOBİs). The merchant keeps working the way they already do, with WhatsApp messages, voice notes and photos of documents. AutonomousFlow turns those into orders, verified deliveries, an accurate stock picture, supplier reconciliations and customer answers, with **zero manual data entry**.

**The pitch in one line:** *"Zero data entry, and it shows exactly how much money you were losing to suppliers."*

## 2. Problem & Positioning

### 2.1 Validated pains (field interviews)

| # | Pain | Consequence today |
|---|------|-------------------|
| P1 | Business software means manual data entry. Full ERPs cost 300k–400k TL; even cheap tools need someone to type everything in | Merchants stay on paper, Excel and WhatsApp |
| P2 | Supplier orders, deliveries and price agreements happen in WhatsApp chats, voice notes and paper | Suppliers raise prices quietly, short or defective deliveries go unclaimed, and the current account (cari hesap) drifts in the supplier's favour |
| P3 | Procurement, stock and customer support are separate silos | Staff answer customers without knowing what is in stock or what is arriving |

### 2.2 Who we compete with

- **The real competitor:** low-cost Turkish pre-accounting SaaS (monthly subscriptions) plus Excel plus WhatsApp. Not 300k TL ERPs.
- **WhatsApp/Instagram auto-reply bots:** a crowded market, but they can't see the supply side.
- **Our difference:** we are the only one that knows **what was ordered, what arrived, what it really cost, and what is coming next**. Customer answers are the payoff of that knowledge, not the headline.

## 3. Personas

- **Merchant / owner ("Mehmet Bey")**: runs a small wholesale or retail shop and lives in WhatsApp. Wants alerts, decisions and a ₺ number, not screens.
- **Warehouse / counter staff**: receives goods, photographs documents, and sends voice notes like *"3 koli eksik geldi, 2 tanesi kırık"* ("3 boxes came short, 2 are broken").
- **End customer**: asks on WhatsApp, Instagram or the web whether something is in stock, what it costs, and when it arrives.
- **Supplier**: receives orders drafted by AutonomousFlow (sent in the merchant's name, after the merchant confirms) and is the subject of verification and reconciliation.

## 4. The Core Loop

```
  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐
  │ 1 ORDER  │ →  │2 RECEIVE │ →  │ 3 VERIFY │ →  │ 4 STOCK  │ →  │ 5 ANSWER │
  │ draft PO │    │ docs +   │    │ vs. PO:  │    │ in − out │    │ customer │
  │ to       │    │ voice +  │    │ price,   │    │ with     │    │ gets     │
  │ supplier │    │ e-docs   │    │ qty, dmg │    │confidence│    │ stock+ETA│
  └────┬─────┘    └──────────┘    └────┬─────┘    └──────────┘    └──────────┘
       │ agreed price / qty / ETA      │ differences
       └──────────────┬────────────────┘
                      ▼
          ┌──────────────────────────────┐
          │ SUPPLIER MEMORY              │
          │ reconciliation, scorecard,   │
          │ recommendations (secondary)  │
          └──────────────────────────────┘
```

The **purchase order is the anchor**. It provides the baseline price (detect hikes from the very first order), the expected quantity (detect short deliveries), and the ETA (answer customers about incoming stock).

### 4.1 Stage 1 — ORDER (procurement)
- **O1. Order by voice or text:** *"Ahmet Toptan'dan 20 koli deterjan iste, geçen seferki fiyattan"* ("Order 20 boxes of detergent from Ahmet Toptan at last time's price") becomes a draft purchase order.
- **O2. Merchant confirms; system sends:** the order goes to the supplier over the messaging channel as a short Turkish message, sent in the merchant's name. `[OPEN → D1]`
- **O3. Capture the agreement:** the supplier's reply ("tamam, yarın 11'de", "OK, tomorrow at 11") or the merchant's note sets the **agreed price, quantity and ETA** on the order. If the supplier doesn't confirm, the order stays "unconfirmed" and the ETA confidence is low.
- **O4. Reorder suggestions (stretch):** when stock falls below the reorder level, the system proposes an order using the supplier scorecard.

### 4.2 Stage 2 — RECEIVE (documents & notes)
Input sources, in order of preference:
1. **Structured e-documents** (e-Fatura / e-İrsaliye XML, UBL-TR), the main path as e-document adoption grows. `[OPEN → D2]`
2. **Photo of a paper invoice (fatura)**: the source for **prices**.
3. **Photo of a paper waybill (irsaliye)**: the source for **quantities**. Many waybills carry no prices, so the system must not depend on them for price checks.
4. **Voice or text notes** from staff: shortages, damage, returns, verbal price changes. `[OPEN → D3]`

- **R1.** Extract the header (supplier, document no, date) and line items (product, qty, unit, unit price and KDV/VAT if present). Every field gets a confidence score.
- **R2. Product matching:** map supplier line names to the merchant's catalog (aliases, abbreviations, supplier SKUs). Unknown items are proposed as new catalog entries, so **the catalog builds itself** from documents. `[OPEN → D15]`
- **R3.** Link the documents to their **purchase order** (by supplier, date and items). Deliveries with no order are still accepted and flagged "no PO".

### 4.3 Stage 3 — VERIFY (checking against the order)
- **V1. Price check:** invoice unit price vs. **agreed order price**, or vs. the last known price if there was no order. Above a threshold, it's flagged as a price hike.
- **V2. Quantity check:** waybill/received quantity vs. ordered quantity, adjusted by staff shortage notes.
- **V3. Damage/defect:** from voice notes or photos, logged with quantity and value.
- **V4. Reconciliation entry:** every difference becomes a ₺-valued line on the supplier's **reconciliation statement** (cari hesap mutabakatı). This is a calm summary, not a confrontation: *"Ahmet Toptan ile mutabakat hazır: lehinize ₺4.320 fark (fiyat farkı ₺2.120, eksik teslimat ₺1.400, hasarlı ürün ₺800)."* ("Reconciliation with Ahmet Toptan is ready: ₺4,320 difference in your favour (price difference ₺2,120, short delivery ₺1,400, damaged goods ₺800).")
- **V5. Merchant decision:** each difference can be accepted, disputed or ignored. Messages to the supplier are drafted only, never sent without approval. `[OPEN → D9]`

### 4.4 Stage 4 — STOCK (both directions, with confidence)
- **S1. Inflows:** verified received quantities (net of shortage and damage).
- **S2. Outflows:** sales and other stock leaving. Sources, in order of preference: `[OPEN → D14]`
  - a POS or e-Arşiv sales export (CSV/XML) imported periodically,
  - end-of-day voice/text summaries: *"bugün 12 deterjan, 5 şampuan sattık"* ("today we sold 12 detergents and 5 shampoos"),
  - sales confirmed through Stage 5 conversations (reservations that turned into sales).
- **S3. Count correction:** a photo or voice note of a physical count resets an item's stock and confidence.
- **S4. Stock confidence:** every item carries a **confidence level** based on how recently and from which source its stock was confirmed, and how many movements weren't captured. Confidence drops over time when outflows aren't recorded.

### 4.5 Stage 5 — ANSWER (stock-aware customer service)
- **C1.** Customer asks on a channel (WhatsApp / Instagram / web). `[OPEN → D1]`
- **C2. Grounded answer** from stock, stock confidence, and confirmed incoming orders (ETA):
  - High confidence, in stock: *"Evet, stokta var. Ayırayım mı?"* ("Yes, it's in stock. Should I reserve one?")
  - Low confidence: *"Büyük ihtimalle var, hemen teyit edip yazıyorum."* ("Most likely in stock, I'll confirm and write back right away.") This is also escalated to staff.
  - Out of stock, order confirmed: *"Şu an yok, yarın 11:00'de tedarikçiden geliyor — 1 tane ayırayım mı?"* ("Not in stock right now, arriving from the supplier tomorrow at 11:00. Should I reserve one?")
  - Out of stock, no order: offer to notify the customer, and alert the merchant about the demand. This feeds back into Stage 1.
- **C3. Reservations:** a soft hold against current stock or a confirmed incoming order. The customer is notified when the goods arrive.
- **C4. Escalation:** questions about negotiation, complaints, or low confidence go to the merchant with a suggested reply.
- **C5. Demand signal:** unanswered or out-of-stock questions are counted and shown to the merchant ("this week 7 customers asked for X").

### 4.6 Supplier Memory & Intelligence (secondary, built on loop data)
- **I1. Price history** per supplier and product, from orders and invoices.
- **I2. Supplier scorecard:** on-time rate (ETA vs. actual), shortage rate, damage rate, price-hike frequency, net reconciliation balance.
- **I3. Recommendations:** *"Supplier B sold this 7% cheaper last month and has fewer short deliveries."*
- **I4. B2B trust check:** a **clearly labelled simulated** external risk score in the MVP. `[OPEN → D10]`
- **I5. Future network effect (pitch only, not built):** anonymized price benchmarks across merchants ("you pay 9% above the regional median"). Needs a KVKK and competition-law review.

### 4.7 Onboarding & Cold Start
The system has to be useful on day one, before it has any history:
- **B1. Bulk import:** the merchant photographs or forwards the last 2–3 months of supplier invoices. This seeds the catalog, supplier list and price history.
- **B2. Chat import:** the merchant exports past supplier WhatsApp chats (the export is a text file). The system extracts past orders, agreed prices and delivery patterns.
- **B3. Order-first baseline:** even with no history, the first order made through AutonomousFlow sets a price and quantity baseline, so verification works from the first delivery.
- **B4. Starting count:** an optional voice or photo count of the top 20–30 products sets the initial stock and confidence.

### 4.8 Cross-cutting
- **X1. Daily digest:** orders sent, deliveries verified, ₺ in differences found, stock alerts, open reservations, customer demand.
- **X2. Merchant control surface:** WhatsApp commands and replies, and/or a lightweight dashboard. `[OPEN → D7]`
- **X3. Turkish-first:** all user-facing text, OCR and speech-to-text work in Turkish. Currency is TRY, and KDV (VAT) must be handled.
- **X4. Human control:** nothing is sent to a supplier without merchant approval, and customer auto-replies only go out above a confidence threshold.

## 5. Conceptual Domain Model (storage-agnostic)

```
Merchant ─┬─< Product (name, aliases[], unit, reorder_level)
          │      └── StockPosition (qty, confidence, last_confirmed_at, last_confirmed_source)
          ├─< Supplier (name, tax_no?, contact, scorecard)
          │      └─< SupplierProductPrice (product, unit_price, date, source: order|invoice|e-doc|chat)
          ├─< PurchaseOrder (supplier, status: draft|sent|confirmed|partially_received|received|closed,
          │      │           agreed_eta, eta_confidence)
          │      └─< POLine (product, qty_ordered, agreed_unit_price)
          ├─< InboundDocument (type: fatura|irsaliye|e-fatura|e-irsaliye, source: photo|xml,
          │      │             supplier, doc_no, date, linked_po?, status)
          │      └─< InboundLine (raw_text, matched_product, qty, unit_price?, kdv?, confidence)
          ├─< OpsNote (source: voice|text, transcript, parsed_type: shortage|damage|return|price|sale|count)
          ├─< StockMovement (product, delta, reason: receipt|sale|damage|return|count_adjust,
          │                  source_ref, confidence)
          ├─< Discrepancy (type: price_hike|short_delivery|damage|unordered_item, po_line?, doc_line?,
          │                amount_try, status: open|accepted|disputed|ignored)
          ├─< ReconciliationStatement (supplier, period, discrepancies[], net_amount_try, status)
          ├─< Customer ─< Conversation ─< Message (channel, direction, text, intent, answer_confidence)
          ├─< Reservation (customer, product, qty, against: stock|po_line, status)
          └─< DemandSignal (product?, raw_query, outcome: answered|out_of_stock|escalated, date)
```

## 6. Golden-Path Demo Script (draft; final scope `[OPEN → D8]`)

*Seed state: catalog, 3 suppliers, about 3 months of imported price history, starting stock.*

1. **Order:** the merchant sends a voice note: *"Ahmet Toptan'dan 20 koli deterjan iste."* ("Order 20 boxes of detergent from Ahmet Toptan.") The system drafts the order at the last agreed price, ₺84 per unit. The merchant replies "gönder" ("send"). The supplier (simulated) replies *"Tamam, yarın 11:00'de teslim."* ("OK, delivery tomorrow at 11:00.") The order is now confirmed with an ETA.
2. **Customer, before delivery:** a customer asks *"Deterjan var mı?"* ("Do you have detergent?"). Stock is 0, so the agent replies *"Şu an yok, yarın 11:00'de geliyor — 1 koli ayırayım mı?"* ("Not right now, it arrives tomorrow at 11:00. Should I reserve a box?") The customer says yes, and a reservation is placed against the order line.
3. **Receive:** staff photographs the **invoice** and the **waybill**. The system extracts both and links them to the order.
4. **Verify:** the invoice shows ₺94 per unit, a **12% hike** over the agreed ₺84. The waybill shows 18 boxes, **2 short**. Staff sends a voice note: *"2 koli kırık geldi."* ("2 boxes arrived broken.") Damage is logged.
5. **Stock:** 16 good boxes are added. The reservation is fulfilled and the customer gets an automatic message: *"Ürününüz geldi, ayrıldı."* ("Your item has arrived and is reserved for you.")
6. **Reconciliation:** the merchant receives *"Ahmet Toptan ile mutabakat: lehinize ₺X fark (fiyat + eksik + hasar). Tedarikçiye mutabakat mesajı taslağı hazır — göndereyim mi?"* ("Reconciliation with Ahmet Toptan: ₺X difference in your favour (price + shortage + damage). A reconciliation message for the supplier is drafted. Should I send it?")
7. **Dashboard / digest:** the supplier scorecard updates, with the recommendation *"Supplier B was 7% cheaper last month."* The headline counter shows **"₺ recovered this month."**

**Demo success criteria:** steps 1→7 run live end-to-end in under ~5 minutes, with an offline fallback (recorded video and/or seeded state).

## 7. Business Model & Success Metrics

### 7.1 Business model (hypothesis to validate)
- **Flat monthly subscription** for the merchant, priced so that **one caught overcharge or short delivery per month pays for it**.
- Future upsells: more seats and channels, e-document integrator connection, cross-merchant price benchmarks, financing/insurance partners (using supplier and stock data).

### 7.2 North-star metric
- **₺ recovered per merchant per month**: the total of discrepancies the merchant accepted (price hikes, short deliveries, damage).

### 7.3 Supporting metrics
| Metric | What it shows |
|---|---|
| Manual data entry per week (target: none) | The "zero entry" promise is real |
| % of deliveries verified against an order | The loop is being used |
| Stock confidence (share of items with high confidence) | Customer answers can be trusted |
| % of customer questions auto-answered correctly | Pillar C value |
| Average customer response time | Speed gain vs. manual |
| Reservations converted to sales | Revenue the system protected |

## 8. Non-Functional Requirements (hackathon-scaled)

| Area | Requirement |
|------|-------------|
| Demo reliability | The golden path must work with no internet hiccups. A deterministic seed state and a replayable fallback are required |
| Latency | Document → discrepancy alert in ≤ 15 s; customer reply in ≤ 5 s (target) |
| Accuracy | Line-item extraction ≥ 90% on the demo documents. Low-confidence fields are surfaced for confirmation, never applied silently |
| Honesty | Stock answers reflect confidence. Simulated data (e.g. the risk score) is labelled as such in the UI |
| Privacy | Synthetic or consented data only. Keep KVKK in mind; no real customer PII in the repo |
| Cost | Total API spend for the hackathon is ideally under ~$50 `[confirm budget]` |
| Language | Turkish UX throughout, including Turkish characters (ç, ğ, ı, İ, ö, ş, ü) in OCR, search and matching |

## 9. Explicitly Out of Scope (MVP)
- Issuing or submitting e-Fatura/e-İrsaliye to GİB. We only **read** e-documents and never issue them.
- Payments, accounting ledgers, payroll, multi-tenant auth and billing.
- Production WhatsApp Business verification and message templates.
- Real credit/risk bureau integrations (the MVP uses a labelled simulation).
- Building cross-merchant price benchmarking (pitch only).
- Live POS integrations. The MVP uses a file import or voice summaries for sales.

## 10. Risks & Assumptions

| Risk / assumption | Impact | Mitigation |
|---|---|---|
| Messaging platform rules: Meta restricts general-purpose AI assistants on the WhatsApp Business API | Channel strategy | Keep the bot business-specific (this merchant's orders, stock and customers), use a channel adapter, and check the current policy before building the pitch on it `[→ D1]` |
| Sales aren't captured reliably, so stock drifts | Wrong customer answers, loss of trust | Stock confidence (S4), softer answers at low confidence, count corrections (S3) |
| Many paper waybills have no prices | Price checks can't use them | Use the invoice and agreed order price for prices; the waybill is for quantities only |
| Merchants avoid confronting suppliers | Discrepancies get ignored | Present them as routine reconciliation (cari mutabakat); the merchant decides and nothing is sent automatically |
| Paper is giving way to e-documents | The OCR story looks dated | E-documents are the main path, paper photos the fallback |
| Product name matching is harder than expected | Wrong stock and price links | Aliases learned from the merchant's confirmations, plus a confirmation step for low-confidence matches |
| Suppliers won't confirm orders through our channel | No ETA | The merchant can enter the ETA by voice; the order stays "unconfirmed" with low ETA confidence |
| Assumption: merchants will send a voice note when goods arrive | No shortage/damage data | Validate in follow-up interviews; make it a one-tap or one-voice-note action |

## 11. Open Questions
All technical and scope decisions are tracked in **[ARCHITECTURE_OPTIONS.md](ARCHITECTURE_OPTIONS.md)**. Nothing gets implemented until the team locks them.

New product questions from v0.2:
- **Q1.** For the demo, does the supplier side of order confirmation run on a real second phone or on a simulated supplier? `[→ D1]`
- **Q2.** Which sales-data source do we show in the MVP: a sales file import, end-of-day voice summaries, or both?
- **Q3.** Do any interviewed merchants already receive e-Fatura/e-İrsaliye? Could we get sample XML (with consent)?
- **Q4.** Is the subscription-pricing hypothesis worth a quick check with 2–3 of the interviewed merchants before the pitch?
