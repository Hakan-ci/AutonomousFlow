# AutonomousFlow — Architectural Decision Matrix

> Status: **ALL DECISIONS OPEN.** Aligned with [SPEC.md](SPEC.md) **v0.2** (the Order → Receive → Verify → Stock → Answer loop).
> Options are scored for a **48-hour hackathon** on four axes:
> **Build speed** · **Demo reliability** · **Cost** · **Wow-factor** (★ = poor … ★★★ = strong).
> "💡 Suggested default" is a *suggestion only* and is not decided. The team confirms or overrides each one.
>
> **Changes since v0.1:** D1 now covers the supplier side (order send and confirmation). D2 now covers invoices, waybills and e-documents. D7 lists the new dashboard content. D8 uses the new loop stage IDs. D9 states the rule that nothing is sent to a supplier without approval. D11 adds orders, invoices, sales data and chat exports. New **D14** (sales data source and stock confidence) and **D15** (product matching).

**SPEC stage IDs used below:** O = Order · R = Receive · V = Verify · S = Stock · C = Customer answers · I = Supplier intelligence · B = Onboarding

---

## D1. Messaging Channel Strategy (customer, merchant **and supplier** sides)

v0.2 adds a third party to the conversation: the **supplier** receives orders (O2) and confirms the ETA (O3).

| Option | Build | Reliability | Cost | Wow | Notes |
|---|---|---|---|---|---|
| **A. Meta WhatsApp Cloud API (test number)** | ★★ | ★★ | ★★★ (free tier) | ★★★ | Real phones on stage. Needs a Meta Business app, a public HTTPS webhook, a 24h session window, and templates for business-initiated messages (a supplier order starts a new conversation, so it needs a template). Meta restricts general-purpose AI assistants on this API; our bot is business-specific, but check the current policy |
| **B. Twilio WhatsApp Sandbox** | ★★★ | ★★ | ★★ (pay-per-msg, small) | ★★★ | Fastest path to real WhatsApp. Every demo phone (merchant, supplier, customer) must send "join <code>" first. Sandbox branding is visible |
| **C. Built-in chat simulator (own web UI + mock webhook)** | ★★★ | ★★★ | ★★★ | ★★ | Fully offline and deterministic. It can show **three panes side by side: merchant, supplier and customer**, which makes the loop very easy for judges to follow |

**Supplier-side sub-decision (SPEC Q1):**
- **C-sim:** the supplier is a simulated persona with scripted or one-click replies. Most reliable.
- **Real phone:** a teammate plays the supplier on a real phone. More "live", but adds a failure point.

**Key trade-off:** real-phone wow vs. stage reliability.
💡 *Suggested default:* **C with a simulated supplier** for the main demo, behind a channel-adapter interface, so A or B can be plugged in as a stretch goal (merchant or customer on a real phone).

---

## D2. Document Ingestion Pipeline (invoice, waybill, e-documents)

v0.2 uses the **invoice (fatura)** for prices, the **waybill (irsaliye)** for quantities, and treats **e-Fatura/e-İrsaliye XML** as the main source when available.

| Option | Build | Reliability | Cost | Wow | Notes |
|---|---|---|---|---|---|
| **A. Multimodal LLM direct → structured JSON** (photos only) | ★★★ | ★★ | ★★ | ★★★ | One call: image + schema gives line items. Handles messy layouts and Turkish well. Numbers can be hallucinated |
| **B. Classic OCR/document AI → LLM structuring** (e.g. a cloud document-AI service or Tesseract-tur) | ★★ | ★★ | ★★ | ★★ | Better character-level fidelity, and bounding boxes allow a "highlight the difference on the photo" UI. More glue code. Tesseract struggles with photos and handwriting |
| **C. Hybrid: XML parser + VLM for photos + deterministic validators + confidence flags** | ★★ | ★★★ | ★★ | ★★★ | Parses UBL-TR XML with no AI at all (fully reliable); photos go through option A. Validators check arithmetic (qty × price = line total, totals, KDV) and give each field a confidence score. Low-confidence fields go to the merchant to confirm |

**Sub-questions:**
- Which provider/model? (see D4a)
- Is the e-document XML path in the MVP or only in the pitch? It needs sample UBL-TR XML (SPEC Q3); a synthetic sample built from the public UBL-TR schema is fine.

💡 *Suggested default:* **C**. Use XML if one sample is available, and photo invoice + photo waybill for the demo.

---

## D3. Voice Note → Text (Turkish speech-to-text)

Voice now has more jobs in v0.2: ordering (O1), shortage and damage notes (V2, V3), end-of-day sales summaries (S2) and stock counts (S3).

| Option | Build | Reliability | Cost | Wow | Notes |
|---|---|---|---|---|---|
| **A. Hosted STT API** (Whisper-class or cloud speech service) | ★★★ | ★★ | ★★ | ★★★ | Good Turkish accuracy. WhatsApp voice notes are OGG/Opus and may need conversion |
| **B. Local open-source STT model** (e.g. faster-whisper) | ★★ | ★★★ (offline) | ★★★ | ★★★ | No network dependency on stage. Needs a decent laptop/GPU, and model download plus setup takes time |
| **C. Skip voice: text notes only (voice as stretch)** | ★★★ | ★★★ | ★★★ | ★ | Saves time, but weakens the "zero entry" promise. Ordering by voice (demo step 1) is a strong opening |

💡 *Suggested default:* **A**, with pre-recorded demo clips and cached transcripts as a fallback.

---

## D4. LLM Provider & Agent Orchestration

### D4a. LLM provider
| Option | Notes |
|---|---|
| **A. A single frontier provider for everything** (vision + reasoning + chat) | Simplest: one SDK, one key, one bill. Vision and Turkish quality vary by vendor, so benchmark first |
| **B. Mixed: best-of-breed per task** (vision model X, chat model Y) | Best quality per task, but more keys, SDKs, and failure points |
| **C. Local/open-weight models** | Offline and free per call. Weaker Turkish vision extraction today, and heavy setup |

**Action before deciding:** a 1-hour bake-off on the same test set: 3 invoice photos, 2 waybill photos, 3 voice-note transcripts (an order, a damage note, a sales summary) and 5 customer questions. Pick the winner on accuracy and latency. Budget and available hackathon credits/sponsors may decide this.

### D4b. Orchestration pattern
| Option | Build | Reliability | Wow | Notes |
|---|---|---|---|---|
| **A. Plain code: event router + LLM tool-calling** (no framework) | ★★★ | ★★★ | ★★ | Deterministic code for Receive → Verify → Stock (parsing, matching, comparison math, stock movements). LLM tool-calling only where language is involved: understanding orders and notes, and customer chat. Easiest to debug at 3 AM |
| **B. Agent framework with explicit graph/multi-agent** (e.g. graph-based or "crew" frameworks, vendor agent SDKs) | ★★ | ★★ | ★★★ | Maps naturally to the loop (Procurement / Receiving / Verification / Stock / Customer agents) and gives a nice diagram for judges. Has a learning curve and more ways to break |
| **C. Workflow/low-code automation tool** (n8n-style) | ★★★ | ★★ | ★★ | Very fast wiring and visual flows for the pitch. Custom logic (matching, the comparison against orders, stock confidence) gets awkward |

💡 *Suggested default:* **A**, with code organized into **one module per loop stage**, so the pitch diagram still shows the five-agent loop.

---

## D5. Backend Language & Framework

| Option | Build | Notes |
|---|---|---|
| **A. Python (lightweight async web framework)** | ★★★ | Best AI/OCR/data ecosystem (XML parsing, STT libraries, pandas for sales imports). Fits a team that is strong in Python |
| **B. TypeScript / Node (full-stack framework with API routes, or a minimal server)** | ★★★ | One language for frontend and backend, and great for a real-time dashboard and a three-pane simulator. AI SDKs are first-class too |
| **C. Backend-as-a-Service (hosted Postgres + edge functions + auth)** | ★★ | Little server code, with realtime and storage built in. Vendor lock-in, and serverless timeouts can hit long document or voice processing |

**Decided by:** the team's strongest language. *Who is building what?*

---

## D6. Database & State Management

The v0.2 data model is clearly **relational** (orders → order lines → document lines → discrepancies → reconciliation statements; stock as a sum of movements).

| Option | Build | Reliability | Notes |
|---|---|---|---|
| **A. SQLite (file) + seed script** | ★★★ | ★★★ | Zero ops, works offline, snapshot/restore makes demo resets trivial. No built-in realtime push (use SSE/websocket from the backend) |
| **B. Managed Postgres (with realtime subscriptions)** | ★★ | ★★ | Live dashboard updates for free, and team members share one DB. Network dependency on stage |
| **C. Document DB / Firebase-style** | ★ | ★★ | Realtime and quick to start, but a poor fit for this model's joins and stock-movement sums |

Vector store: **not needed** for the MVP (see D15 for product matching).
💡 *Suggested default:* **A** for demo determinism, or **B** if the team splits frontend and backend across machines and wants shared live state.

---

## D7. Frontend / Dashboard Scope vs. Pure WhatsApp-First

v0.2 has more to show: the order timeline, the differences against each order, reconciliation statements, stock with confidence, and the **"₺ recovered this month"** counter.

| Option | Build | Wow | Notes |
|---|---|---|---|
| **A. Pure WhatsApp-first (no dashboard)** | ★★★ | ★★ | True to "Zero-UI", but reconciliation, price charts and the ₺ counter are hard to show on a phone |
| **B. Chat-first + one "Command Center" dashboard** | ★★ | ★★★ | Suggested panels: ① live loop timeline (order → delivery → check → stock → reservation), ② **₺ recovered counter**, ③ reconciliation statement per supplier, ④ stock with confidence badges, ⑤ supplier scorecard and price chart. 1–2 people for about 20h |
| **C. Python data-app / low-code dashboard** | ★★★ | ★★ | Very fast charts, but looks generic and has limited real-time interactivity |

💡 *Suggested default:* **B**, but keep it to panels ①–④ and treat ⑤ as a stretch. On stage: simulator panes on one side, dashboard updating live on the other.

---

## D8. Hackathon Demo Scope (which loop stages, how deep)

| Option | Scope (SPEC IDs) | Risk | Story strength |
|---|---|---|---|
| **A. Full loop, thin** (SPEC §6 golden path) | O1–O3 · R1–R3 · V1–V5 · S1, S2 (one source), S4 · C1–C3 · I1–I3 · B1 (seeded) | Medium–High | ★★★ the whole connected loop, which is the core insight |
| **B. Order → Receive → Verify only, deep** | O1–O3 · R1–R3 · V1–V5 polished, with reconciliation | Low | ★★ strong ₺ story, but no customer payoff |
| **C. Full loop with supplier intelligence and onboarding seeded** | O, R, V, S (S1, S4 + one sales source), C real · I1–I3 and B1 shown from seed data · I4 mock | Medium | ★★★ keeps the loop and saves the analytics and import build |

**Always cut first if behind schedule:** O4 (reorder suggestions), I4 (risk score), B2 (chat import), S3 (count correction), C5 (demand signal).
💡 *Suggested default:* **C**. The moment where the confirmed order lets the agent quote an ETA to the customer is the wow moment, and it needs O and C to be real.

---

## D9. Autonomy Level (human-in-the-loop)

Fixed rule from SPEC X4 (not optional): **nothing is sent to a supplier without the merchant's approval.**

| Option | Notes |
|---|---|
| **A. Fully autonomous** (auto-apply stock, auto-reply customers, auto-accept differences) | Most impressive, but risky if extraction is wrong, and it conflicts with the supplier rule above |
| **B. Confirm-by-reply** ("gönder" / send, "onayla" / approve, "düzelt" / correct for orders, differences and low-confidence fields; customer auto-replies only above a confidence threshold; high-confidence stock movements applied automatically) | Balances trust and autonomy, matches merchant behaviour from the interviews, and is cheap to build |
| **C. Everything drafted, merchant approves all** | Safest, but undermines the "Autonomous" in the name |

**Sub-decision:** the confidence thresholds. Suggest starting with fixed values (e.g. extraction ≥ 0.85 and stock confidence "high") and tuning on the test set.
💡 *Suggested default:* **B**.

---

## D10. Supplier Intelligence & B2B Risk Data

| Option | Notes |
|---|---|
| **A. Internal loop data only** (prices from orders and invoices, scorecard from ETA vs. actual, shortages and damage) | Honest and fully buildable. Needs about 3 months of seeded synthetic history to look meaningful |
| **B. Internal + mocked external risk score** (I4, a clearly labelled "simulated" trust API) | Shows the vision without legal or data-access hurdles |
| **C. Real public/commercial sources** (trade registry gazette lookups, credit bureau products) | Real data, but access, consent (KVKK), paid APIs, and integration time make it unrealistic in 48h |

Cross-merchant benchmarking (I5) is **pitch only** in every option.
💡 *Suggested default:* **A + B**, with the mock labelled clearly in the UI and the pitch.

---

## D11. Synthetic Turkish Data Strategy

| Data | Option A | Option B | Option C |
|---|---|---|---|
| **Invoices + waybills** | HTML/PDF templates filled programmatically, **printed and photographed** (realistic noise). Matching invoice/waybill pairs with planted differences (price hike, short delivery) | LLM-generated content rendered into images (fast, variety; may look "too clean") | Real merchant documents from the interviews, anonymized and with consent (most authentic; KVKK and time cost) |
| **e-Fatura / e-İrsaliye XML** | 1–2 hand-built UBL-TR samples matching the demo order | Generated from the same seed as the photos | Real samples from interviewed merchants (SPEC Q3) |
| **Catalog, suppliers, price history, past orders** | Handwritten seed JSON/CSV (~50 products, 3–5 suppliers, ~3 months of orders and invoices with planted anomalies) | Script-generated with controlled randomness | Adapted from a public retail dataset and translated |
| **Sales data (S2)** | A small CSV in a POS/e-Arşiv export style | Scripted end-of-day voice summaries | Both (matches D14 option C) |
| **Chats & voice notes** | Team writes scripted Turkish dialogues (merchant, supplier, customer) and records real voice notes | TTS-generated voice notes | Mix: scripted golden path + LLM-generated variety for testing |
| **WhatsApp chat export (B2)** | One synthetic exported chat file (only if B2 is in scope) | — | — |

💡 *Suggested default:* documents **A** (+ 1 handwritten waybill for wow), XML **A**, catalog **A/B**, sales **A**, chats **C** with **real recorded** voice for the demo.

---

## D12. Hosting / Deployment & Demo Resilience

| Option | Reliability | Notes |
|---|---|---|
| **A. Run everything on the presenter's laptop** (+ tunnel only if a real WhatsApp webhook is needed) | ★★★ if offline-capable | No deploy work; depends on D1, D2, D3 being offline-tolerant |
| **B. Cloud PaaS deploy** (container/app host + hosted frontend) | ★★ | Judges can try a URL. Cold starts, env config, and venue network are the risks |
| **C. Hybrid: cloud deploy + local fallback + pre-recorded backup video** | ★★★ | Safest, at a small extra effort |

Whichever option you choose, add a **one-command demo reset** that restores the seed state, so the 7-step golden path can be rerun.
💡 *Suggested default:* **C**, with the backup video recorded by hour ~40.

---

## D13. Repo & Team Workflow (minor)

- Monorepo (`/backend`, `/frontend`, `/data`, `/docs`) vs. separate repos → *suggest monorepo*.
- Team size & roles? (e.g. 1× AI and documents, 1× loop logic and data, 1× frontend and simulator, 1× seed data and pitch)
- Git hosting and branch strategy (trunk + short-lived branches recommended for 48h).

---

## D14. Sales Data Source & Stock Confidence *(new in v0.2)*

Without sales data, stock drifts upward and customer answers become wrong (SPEC S2, S4, Q2).

| Option | Build | Reliability | Wow | Notes |
|---|---|---|---|---|
| **A. File import** (CSV/XML in a POS or e-Arşiv export style) | ★★★ | ★★★ | ★ | Deterministic and realistic for merchants who already have a POS. Not very exciting to watch |
| **B. End-of-day voice/text summary** (*"bugün 12 deterjan sattık"*, "today we sold 12 detergents") | ★★ | ★★ | ★★★ | Fits the zero-entry promise and reuses D3. Less precise |
| **C. Both, plus sales from completed reservations** | ★★ | ★★★ | ★★★ | The most complete story, at a modest extra cost once A or B exists |

**Stock confidence model, sub-decision:**
- **Simple:** a rule-based level (high / medium / low) based on time since the last confirmation and the source type. Explainable on stage.
- **Advanced:** a numeric score that decays over time and is weighted by sales rate. Fancier, harder to explain, and adds little for a demo.

💡 *Suggested default:* **C** if time allows, otherwise **A**, with the **simple** confidence model.

---

## D15. Product Matching Strategy *(new in v0.2)*

Mapping supplier line names (e.g. *"DET. MATİK 4KG LMN"*) to the merchant's catalog is the hidden hard problem (SPEC R2, §10).

| Option | Build | Reliability | Notes |
|---|---|---|---|
| **A. Exact match on aliases + fuzzy string matching** | ★★★ | ★★ | Fast and deterministic. Weak on abbreviations and reordered words; Turkish characters need care (İ/ı, case folding) |
| **B. LLM matching** (send the line + a list of candidate catalog items, get back a match + confidence) | ★★★ | ★★ | Handles abbreviations well. Costs one call per line, and can be confidently wrong |
| **C. Tiered: alias → fuzzy → LLM fallback, with learning from confirmations** | ★★ | ★★★ | Each confirmed match becomes a new alias, so the system improves over time, which is also a nice pitch point. Low-confidence matches ask the merchant |

💡 *Suggested default:* **C**. Embeddings or a vector store are only needed if the catalog grows beyond a few thousand items.

---

## Decision Lock-in Questionnaire

Reply with one line per decision (e.g. `D1: C + simulated supplier`). Add a note if you are overriding a suggestion. "Accept suggestions" is fine for any line.

| # | Question | Options |
|---|---|---|
| D1 | Demo channel? Supplier side real or simulated? | A Meta Cloud API · B Twilio Sandbox · C Simulator (± stretch) · supplier: simulated / real phone |
| D2 | Document ingestion? XML path in the MVP? | A VLM direct · B OCR→LLM · C Hybrid with XML + validators |
| D3 | Voice notes? | A Hosted STT · B Local STT · C Skip for MVP |
| D4a | LLM provider(s)? | Name them, or approve a 1-hour bake-off. Any credits/sponsor constraints? |
| D4b | Orchestration? | A Plain code + tool calling · B Agent framework (which?) · C Workflow tool |
| D5 | Backend language? | A Python · B TypeScript · C BaaS |
| D6 | Database? | A SQLite · B Managed Postgres · C Document DB |
| D7 | UI scope? | A WhatsApp-only · B Chat + Command Center (which panels?) · C Low-code dashboard |
| D8 | Demo scope? | A Full loop thin · B O→R→V deep · C Full loop, supplier intel and onboarding seeded |
| D9 | Autonomy? Thresholds? | A Full · B Confirm-by-reply · C Approve-all |
| D10 | Supplier risk data? | A Internal · B + Mocked external · C Real sources |
| D11 | Synthetic data? | Pick per row, or "accept suggestions" |
| D12 | Hosting? | A Laptop · B Cloud · C Hybrid + backup video |
| D13 | Team size, roles, strongest languages, and API budget? | free text |
| D14 | Sales data source? Confidence model? | A File import · B Voice summary · C Both + reservations · simple / advanced |
| D15 | Product matching? | A Alias + fuzzy · B LLM · C Tiered with learning |
