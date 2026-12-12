// Golden-path shortcuts (SPEC §6), in demo order.
const CHIPS = {
  merchant: [
    { text: "Ahmet Toptan'dan 20 koli deterjan iste", voice: true },
    { text: "gönder" },
    { photo: true, label: "📷 Fotoğraf çek / yükle" },
    { doc: "invoice", label: "📄 Örnek fatura" },
    { doc: "waybill", label: "📄 Örnek irsaliye" },
    { text: "2 koli kırık geldi", voice: true },
    { text: "bugün 3 şampuan sattık", voice: true },
    { text: "sayım: 9 şampuan" },
  ],
  supplier: [{ text: "Tamam, yarın 11:00'de teslim ederiz." }],
  customer: [
    { text: "Merhaba, deterjan var mı?" },
    { text: "Evet, 1 koli ayırın lütfen" },
    { text: "Şampuan var mı?" },
  ],
};

const tl = (n) => "₺" + Number(n).toLocaleString("tr-TR", { maximumFractionDigits: 2 });
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const counts = {};
let voiceMode = false;
let live = false;
let recorder = null;

function busy(pane, text) {
  const box = document.querySelector(`.pane[data-pane=${pane}] .msgs`);
  box.querySelector(".busy")?.remove();
  if (text) { box.insertAdjacentHTML("beforeend", `<div class="msg busy">${esc(text)}</div>`); box.scrollTop = box.scrollHeight; }
}

async function shrink(file, max, quality) {
  const img = await createImageBitmap(file);
  const s = Math.min(1, max / Math.max(img.width, img.height));
  const c = document.createElement("canvas");
  c.width = Math.round(img.width * s); c.height = Math.round(img.height * s);
  c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
  return c.toDataURL("image/jpeg", quality);
}

async function sendPhoto(file) {
  busy("merchant", "⏳ Belge okunuyor…");
  try {
    const [image, thumb] = await Promise.all([shrink(file, 1800, 0.85), shrink(file, 420, 0.7)]);
    await post("/api/photo", { image, thumb });
  } finally { busy("merchant", null); }
}

const toDataURL = (blob) => new Promise((ok) => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(blob); });

async function toggleRecording(mic) {
  if (recorder) { recorder.stop(); return; }
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const chunks = [];
  recorder = new MediaRecorder(stream);
  recorder.ondataavailable = (e) => chunks.push(e.data);
  recorder.onstop = async () => {
    stream.getTracks().forEach((t) => t.stop());
    mic.classList.remove("on"); mic.textContent = "🎤"; recorder = null;
    busy("merchant", "⏳ Sesli not çözümleniyor…");
    try { await post("/api/voice", { pane: "merchant", audio: await toDataURL(new Blob(chunks, { type: chunks[0]?.type || "audio/webm" })) }); }
    finally { busy("merchant", null); }
  };
  recorder.start();
  mic.classList.add("on"); mic.textContent = "⏹";
}

async function post(url, body) {
  await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  refresh();
}

function docCard(d) {
  const img = d.image ? `<img class="photo" src="${d.image}" alt="belge fotoğrafı">` : "";
  if (!d.lines) return img;
  const rows = d.lines.map((l) => `<tr><td>${esc(l.name)}</td><td>${l.qty} ${esc(l.unit)}</td>` +
    (l.unit_price != null ? `<td>${tl(l.unit_price)}</td><td>${l.line_total != null ? tl(l.line_total) : "?"}</td>` : `<td colspan="2">—</td>`) + `</tr>`).join("");
  const totals = d.total != null ? `<div class="doc-tot">Ara toplam ${tl(d.subtotal)} · KDV %${d.kdv_rate} ${tl(d.kdv)} · <b>Toplam ${tl(d.total)}</b></div>` : "";
  return img + `<div class="doc"><div class="doc-h"><b>${esc(d.title)}</b><span>No: ${esc(d.doc_no)}</span></div>
    <div class="doc-s">${esc(d.supplier)}</div><table>${rows}</table>${totals}<div class="doc-n">${esc(d.note || "")}</div></div>`;
}

function renderMsgs(pane, msgs) {
  const box = document.querySelector(`.pane[data-pane=${pane}] .msgs`);
  if (counts[pane] === msgs.length) return;
  counts[pane] = msgs.length;
  box.innerHTML = msgs.map((m) => {
    const voice = m.voice ? `<div class="voice">🎤 Sesli not <span class="wave">▂▅▃▆▂▄▅▂</span></div><i>transkript:</i> ` : "";
    const att = m.attachment ? docCard(m.attachment) : "";
    const who = m.direction === "in" ? "" : `<div class="who">${pane === "supplier" ? "Mehmet Bey (AutonomousFlow)" : "AutonomousFlow"}</div>`;
    return `<div class="msg ${m.direction}">${who}${voice}${esc(m.text).replace(/\n/g, "<br>")}${att}</div>`;
  }).join("");
  box.scrollTop = box.scrollHeight;
}

function render(s) {
  for (const p of ["merchant", "supplier", "customer"]) renderMsgs(p, s.messages[p]);
  const k = s.kpis;
  document.getElementById("kpis").innerHTML = `
    <div class="kpi hero"><span>Geri istenen (bu ay)</span><b>${tl(k.claimed)}</b></div>
    <div class="kpi"><span>Tespit edilen fark</span><b>${tl(k.detected)}</b></div>
    <div class="kpi"><span>Açık sipariş</span><b>${k.open_orders}</b></div>
    <div class="kpi"><span>Rezervasyon</span><b>${k.reservations}</b></div>
    <div class="kpi"><span>Elle veri girişi</span><b>${k.manual_entries}</b></div>`;

  document.getElementById("events").innerHTML = s.events.length
    ? s.events.map((e) => `<li><span class="tag t-${e.stage}">${esc(e.label)}</span>${esc(e.text)}<time>${e.created_at.slice(11, 16)}</time></li>`).join("")
    : `<li class="empty">Henüz hareket yok — soldaki kısayollarla başlayın.</li>`;

  document.getElementById("recon").innerHTML = s.reconciliation.length
    ? s.reconciliation.map((r) => `<div class="recon"><div class="recon-h">${esc(r.supplier)} · sipariş #${r.po_id}<b>${tl(r.total)}</b></div>
        ${r.items.map((i) => `<div class="ri"><span>${esc(i.detail)}</span><b>${tl(i.amount)}</b><em class="st-${i.status}">${i.status === "claimed" ? "gönderildi" : "açık"}</em></div>`).join("")}</div>`).join("")
    : `<p class="empty">Fark yok. Belgeler siparişle karşılaştırılınca burada görünür.</p>`;

  const confTxt = { high: "yüksek", medium: "orta", low: "düşük" };
  document.getElementById("stock").innerHTML = `<tr><th>Ürün</th><th>Stok</th><th>Ayrılan</th><th>Güven</th></tr>` +
    s.products.map((p) => `<tr class="${p.stock <= p.reorder_level ? "lowstock" : ""}"><td>${esc(p.name)}</td><td>${p.stock} ${esc(p.unit)}</td>
      <td>${p.held || "—"}</td><td><span class="conf c-${p.confidence}" title="${p.days} gün önce teyit (${esc(p.last_confirmed_source)})">${confTxt[p.confidence]}</span></td></tr>`).join("");

  const stTxt = { draft: "taslak", sent: "gönderildi", confirmed: "onaylandı", received: "teslim alındı", cancelled: "iptal" };
  const resTxt = { waiting: "gelen siparişe", held: "ayrıldı" };
  document.getElementById("orders").innerHTML =
    (s.orders.map((o) => `<div class="row"><b>#${o.id}</b> ${esc(o.supplier)} · ${o.lines.map((l) => `${l.qty} ${esc(l.unit)} ${esc(l.product)}${l.agreed_price ? " @ " + tl(l.agreed_price) : ""}`).join(", ")}
        <span class="pill s-${o.status}">${stTxt[o.status] || o.status}</span>${o.eta_text ? `<small> ETA ${esc(o.eta_text)}</small>` : ""}</div>`).join("") ||
      `<p class="empty">Sipariş yok.</p>`) +
    s.reservations.map((r) => `<div class="row">🔖 ${esc(r.customer)} · ${r.qty} ${esc(r.product)} <span class="pill r-${r.status}">${resTxt[r.status] || r.status}</span></div>`).join("");

  document.getElementById("suppliers").innerHTML = `<tr><th>Tedarikçi</th><th>Deterjan fiyat trendi</th><th>Zam</th><th>Eksik</th><th>Hasar</th></tr>` +
    s.suppliers.map((x) => `<tr><td>${esc(x.name)}</td><td>${x.trend.length ? x.trend.map((v, i) => i && v > x.trend[i - 1] * 1.05 ? `<b class="up">${v}</b>` : v).join(" → ") : "—"}</td>
      <td>${x.price ? tl(x.price) : "—"}</td><td>${x.short ? tl(x.short) : "—"}</td><td>${x.damage ? tl(x.damage) : "—"}</td></tr>`).join("");

  live = !!s.modes.live;
  document.getElementById("modes").innerHTML = `<span class="${live ? "live" : ""}">${live ? "● CANLI AI" : "○ Çevrimdışı mod"}</span> · ${esc(s.modes.extractor)} · ${esc(s.modes.stt)} · ${esc(s.modes.nlu)}
    · <a href="/print/fatura.html" target="_blank">yazdırılabilir fatura</a> · <a href="/print/irsaliye.html" target="_blank">irsaliye</a>`;
}

async function refresh() {
  try { render(await (await fetch("/api/state")).json()); } catch (e) { /* server restarting */ }
}

for (const pane of document.querySelectorAll(".pane")) {
  const name = pane.dataset.pane;
  const input = pane.querySelector("input");
  const mic = pane.querySelector(".mic");
  pane.querySelector(".chips").innerHTML = CHIPS[name].map((c, i) =>
    `<button data-i="${i}" class="${c.doc ? "doc-chip" : ""}">${c.label || (c.voice ? "🎤 " : "") + esc(c.text)}</button>`).join("");
  pane.querySelector(".chips").addEventListener("click", (ev) => {
    const b = ev.target.closest("button"); if (!b) return;
    const c = CHIPS[name][b.dataset.i];
    if (c.photo) photoInput.click();
    else if (c.doc) post("/api/document", { kind: c.doc });
    else post("/api/message", { pane: name, text: c.text, voice: !!c.voice });
  });
  if (mic) mic.addEventListener("click", () => {
    if (live && navigator.mediaDevices && window.MediaRecorder) {
      toggleRecording(mic).catch((e) => alert("Mikrofon açılamadı: " + e.message));
    } else { voiceMode = !voiceMode; mic.classList.toggle("on", voiceMode); }   // offline: mark typed text as a voice note
  });
  pane.querySelector("form").addEventListener("submit", (ev) => {
    ev.preventDefault();
    if (!input.value.trim()) return;
    post("/api/message", { pane: name, text: input.value, voice: name === "merchant" && voiceMode });
    input.value = "";
  });
}
const photoInput = Object.assign(document.createElement("input"), { type: "file", accept: "image/*", capture: "environment" });
photoInput.addEventListener("change", () => { if (photoInput.files[0]) sendPhoto(photoInput.files[0]); photoInput.value = ""; });
document.getElementById("reset").addEventListener("click", () => {
  for (const k in counts) delete counts[k];
  post("/api/reset");
});
refresh();
setInterval(refresh, 1000);
