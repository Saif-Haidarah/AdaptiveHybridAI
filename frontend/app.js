const DB_NAME = "AdaptiveHybridAI_QuietLuxury";
const STORE_NAME = "sessions";
const GEMINI_BASE = ["https:/", "https://googleapis.com", "v1beta", "models"].join("/");
const GROQ_BASE = ["https:/", "https://groq.com", "openai", "v1"].join("/");
const MERMAID_CDN = ["https:/", "cdn.jsdelivr.net", "npm", "mermaid@11.4.1", "dist", "mermaid.min.js"].join("/");
let liveModelsCache = { gemini: [], groq: [] };
let mermaidLoaded = false;

function openDB() {
  return new Promise((res, rej) => {
    const req = indexedDB.open(DB_NAME, 1);
    req.onupgradeneeded = () => { if (!req.result.objectStoreNames.contains(STORE_NAME)) req.result.createObjectStore(STORE_NAME, { keyPath: "id" }); };
    req.onsuccess = () => res(req.result);
    req.onerror = () => rej(req.error);
  });
}

async function saveEntry(entry) {
  const db = await openDB();
  return new Promise((res, rej) => {
    const tx = db.transaction(STORE_NAME, "readwrite");
    tx.objectStore(STORE_NAME).put(entry);
    tx.oncomplete = () => res(true);
    tx.onerror = () => rej(tx.error);
  });
}

async function getEntries() {
  const db = await openDB();
  return new Promise((res, rej) => {
    const tx = db.transaction(STORE_NAME, "readonly");
    const req = tx.objectStore(STORE_NAME).getAll();
    req.onsuccess = () => res(req.result || []);
    req.onerror = () => rej(req.error);
  });
}

const drawer = document.getElementById("side-drawer");
const backdrop = document.getElementById("drawer-backdrop");
const edgeZone = document.getElementById("edge-swipe-zone");
let startX = null, mode = null;

function setDrawer(open) {
  drawer.inert = !open;
  drawer.style.transform = "";
  drawer.classList.toggle("open", open);
  if (open) { backdrop.hidden = false; requestAnimationFrame(() => backdrop.classList.add("visible")); }
  else { backdrop.classList.remove("visible"); setTimeout(() => { if (!drawer.classList.contains("open")) backdrop.hidden = true; }, 220); }
}

edgeZone.addEventListener("pointerdown", e => { startX = e.clientX; mode = "open"; drawer.style.transition = "none"; edgeZone.setPointerCapture(e.pointerId); });
edgeZone.addEventListener("pointermove", e => { if (mode === "open" && startX !== null) drawer.style.transform = `translate3d(${100 - (Math.max(0, Math.min(340, startX - e.clientX)) / 340) * 100}%, 0, 0)`; });
edgeZone.addEventListener("pointerup", e => { if (mode === "open") { const dx = startX - e.clientX; startX = null; mode = null; drawer.style.transition = ""; setDrawer(dx > 55); } });
edgeZone.addEventListener("pointercancel", () => { startX = null; mode = null; drawer.style.transition = ""; setDrawer(false); });

drawer.addEventListener("pointerdown", e => { if (drawer.classList.contains("open")) { startX = e.clientX; mode = "close"; } });
drawer.addEventListener("pointermove", e => { if (mode === "close" && startX !== null) { const dx = Math.max(0, e.clientX - startX); if (dx > 10) { drawer.style.transition = "none"; drawer.style.transform = `translate3d(${dx}px, 0, 0)`; } } });
drawer.addEventListener("pointerup", e => { if (mode === "close") { const dx = e.clientX - startX; startX = null; mode = null; drawer.style.transition = ""; setDrawer(dx <= 65); } });
drawer.addEventListener("pointercancel", () => { startX = null; mode = null; drawer.style.transition = ""; setDrawer(true); });

document.getElementById("open-drawer-btn").addEventListener("click", () => setDrawer(true));
document.getElementById("close-drawer-btn").addEventListener("click", () => setDrawer(false));
backdrop.addEventListener("click", () => setDrawer(false));

async function discoverLiveModels() {
  const gKey = document.getElementById("gemini-key-input").value.trim();
  const qKey = document.getElementById("groq-key-input").value.trim();
  const info = document.getElementById("discovered-info");
  info.textContent = "جاري الاستعلام الحي عن الموديلات...";
  if (gKey) {
    try {
      const r = await fetch(GEMINI_BASE, { headers: { "x-goog-api-key": gKey }, signal: AbortSignal.timeout(8000) });
      if (r.ok) {
        const d = await r.json();
        liveModelsCache.gemini = (d.models || []).filter(m => (m.supportedGenerationMethods || []).includes("generateContent") && !m.name.includes("embedding")).map(m => m.name.replace("models/", "")).reverse();
      }
    } catch (_) {}
  }
  if (qKey) {
    try {
      const r = await fetch(`${GROQ_BASE}/models`, { headers: { "Authorization": `Bearer ${qKey}` }, signal: AbortSignal.timeout(8000) });
      if (r.ok) {
        const d = await r.json();
        liveModelsCache.groq = (d.data || []).map(m => m.id).filter(id => !id.toLowerCase().includes("whisper") && !id.toLowerCase().includes("guard"));
      }
    } catch (_) {}
  }
  info.textContent = `Gemini: ${liveModelsCache.gemini[0] || "—"} | Groq: ${liveModelsCache.groq[0] || "—"}`;
}

async function routeQuerySafely(prompt, history) {
  const srvUrl = document.getElementById("server-url-input").value.trim().replace(/\/$/, "");
  const srvTok = document.getElementById("workspace-token-input").value.trim();
  const gKey = document.getElementById("gemini-key-input").value.trim();
  const qKey = document.getElementById("groq-key-input").value.trim();

  if (srvUrl && srvTok) {
    try {
      const resp = await fetch(`${srvUrl}/api/chat`, { method: "POST", headers: { "Content-Type": "application/json", "X-Workspace-Token": srvTok }, body: JSON.stringify({ prompt, history: history.slice(-6), deep_thinking: true }), signal: AbortSignal.timeout(25000) });
      if (resp.ok) { const d = await resp.json(); return { text: d.reply || "", source: `Colab Hub (${(d.skills || []).join(", ")})` }; }
    } catch (_) {}
  }
  if (gKey) {
    if (!liveModelsCache.gemini.length) await discoverLiveModels();
    const contents = history.slice(-6).map(h => ({ role: h.role === "user" ? "user" : "model", parts: [{ text: h.text }] }));
    contents.push({ role: "user", parts: [{ text: prompt }] });
    for (const modelName of liveModelsCache.gemini.slice(0, 3)) {
      try {
        const resp = await fetch(`${GEMINI_BASE}/${modelName}:generateContent`, { method: "POST", headers: { "Content-Type": "application/json", "x-goog-api-key": gKey }, body: JSON.stringify({ contents, generationConfig: { maxOutputTokens: 2048, temperature: 0.25 } }), signal: AbortSignal.timeout(20000) });
        if (resp.ok) { const d = await resp.json(); const txt = d?.candidates?.[0]?.content?.parts?.[0]?.text || ""; if (txt) return { text: txt, source: `Gemini Live (${modelName})` }; }
      } catch (_) {}
    }
  }
  if (qKey) {
    if (!liveModelsCache.groq.length) await discoverLiveModels();
    const messages = history.slice(-6).map(h => ({ role: h.role === "user" ? "user" : "assistant", content: h.text }));
    messages.push({ role: "user", content: prompt });
    for (const modelName of liveModelsCache.groq.slice(0, 3)) {
      try {
        const resp = await fetch(`${GROQ_BASE}/chat/completions`, { method: "POST", headers: { "Content-Type": "application/json", "Authorization": `Bearer ${qKey}` }, body: JSON.stringify({ model: modelName, messages, max_tokens: 2048, temperature: 0.25 }), signal: AbortSignal.timeout(20000) });
        if (resp.ok) { const d = await resp.json(); const txt = d?.choices?.[0]?.message?.content || ""; if (txt) return { text: txt, source: `Groq Live (${modelName})` }; }
      } catch (_) {}
    }
  }
  return { text: "الوضع المحلي المستقل نشط. تم حفظ رسالتك في IndexedDB.", source: "Local Offline" };
}

function appendMessage(role, text, meta = "") {
  const feed = document.getElementById("messages-feed");
  const card = document.createElement("article");
  card.className = `msg ${role}`;
  if (meta) { const m = document.createElement("div"); m.className = "msg-meta"; m.textContent = meta; card.appendChild(m); }
  const body = document.createElement("div"); body.textContent = text; card.appendChild(body);
  const mmdMatch = text.match(/```mermaid\s*([\s\S]*?)```/i);
  const htmlMatch = text.match(/```(?:html|svg)\s*([\s\S]*?)```/i);
  if (mmdMatch || htmlMatch) {
    const artWrap = document.createElement("div"); artWrap.className = "msg-artifact";
    const btnRow = document.createElement("div"); btnRow.className = "artifact-btns";
    if (mmdMatch) {
      const btn = document.createElement("button"); btn.className = "mini-btn"; btn.textContent = "عرض المخطط";
      const stage = document.createElement("div"); stage.className = "diagram-stage"; stage.hidden = true;
      btn.addEventListener("click", async () => {
        stage.hidden = false; stage.textContent = "جاري التصيير...";
        try {
          if (!mermaidLoaded) {
            await new Promise((res, rej) => { const s = document.createElement("script"); s.src = MERMAID_CDN; s.onload = () => { window.mermaid.initialize({ startOnLoad: false, theme: "dark" }); mermaidLoaded = true; res(); }; s.onerror = rej; document.head.appendChild(s); });
          }
          const { svg } = await window.mermaid.render("mmd_" + Date.now(), mmdMatch[1].trim());
          stage.innerHTML = svg;
        } catch (err) { stage.textContent = "خطأ صياغة: " + err.message; }
      });
      btnRow.appendChild(btn); artWrap.appendChild(btnRow); artWrap.appendChild(stage);
    }
    if (htmlMatch) {
      const btn = document.createElement("button"); btn.className = "mini-btn"; btn.textContent = "تشغيل المحاكاة";
      const frame = document.createElement("iframe"); frame.className = "sandbox-frame"; frame.setAttribute("sandbox", "allow-scripts"); frame.hidden = true;
      btn.addEventListener("click", () => {
        frame.hidden = false;
        const csp = '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; img-src data:;">';
        frame.srcdoc = csp + htmlMatch[1].trim();
      });
      btnRow.appendChild(btn); if (!artWrap.contains(btnRow)) artWrap.appendChild(btnRow); artWrap.appendChild(frame);
    }
    card.appendChild(artWrap);
  }
  feed.appendChild(card);
  card.scrollIntoView({ behavior: "smooth", block: "end" });
}

const promptInput = document.getElementById("prompt-input");
promptInput.addEventListener("input", () => { promptInput.style.height = "auto"; promptInput.style.height = Math.min(150, promptInput.scrollHeight) + "px"; });

document.getElementById("prompt-form").addEventListener("submit", async e => {
  e.preventDefault();
  const prompt = promptInput.value.trim();
  if (!prompt) return;
  promptInput.value = ""; promptInput.style.height = "44px";
  const entries = await getEntries();
  const history = entries.flatMap(it => [{ role: "user", text: it.prompt }, { role: "assistant", text: it.reply }]);
  appendMessage("user", prompt);
  const res = await routeQuerySafely(prompt, history);
  document.getElementById("active-provider-badge").textContent = res.source.split(String.fromCharCode(40))[0].trim();
  appendMessage("assistant", res.text, res.source);
  await saveEntry({ id: String(Date.now()), created_at: new Date().toISOString(), prompt, reply: res.text, source: res.source });
  await refreshHistory();
});

async function refreshHistory() {
  const entries = await getEntries();
  document.getElementById("cache-count-pill").textContent = `المحفوظ: ${entries.length}`;
  const list = document.getElementById("history-list"); list.innerHTML = "";
  entries.slice(-10).reverse().forEach(item => {
    const li = document.createElement("li"); li.textContent = item.prompt.slice(0, 48);
    li.addEventListener("click", () => { appendMessage("user", item.prompt); appendMessage("assistant", item.reply, item.source); setDrawer(false); });
    list.appendChild(li);
  });
}

document.getElementById("save-server-btn").addEventListener("click", async () => {
  const url = document.getElementById("server-url-input").value.trim().replace(/\/$/, "");
  const pill = document.getElementById("server-pill");
  const modeTxt = document.getElementById("mode-status");
  if (!url) { pill.textContent = "الخادم: غير متصل"; return; }
  try { const r = await fetch(`${url}/api/health`, { signal: AbortSignal.timeout(3000) }); pill.textContent = r.ok ? "الخادم: متصل" : "الخادم: خطأ"; modeTxt.textContent = r.ok ? "متصل بالخادم الكامل" : "تعذر الاتصال"; }
  catch (_) { pill.textContent = "الخادم: غير متاح"; modeTxt.textContent = "يعمل بالمسارات الاحتياطية"; }
});

document.getElementById("discover-models-btn").addEventListener("click", discoverLiveModels);
document.getElementById("sync-drive-btn").addEventListener("click", async () => {
  const fb = document.getElementById("sync-feedback");
  const url = document.getElementById("server-url-input").value.trim().replace(/\/$/, "");
  const tok = document.getElementById("workspace-token-input").value.trim();
  const entries = await getEntries();
  if (!url || !tok || !entries.length) { fb.textContent = "تحقق من الخادم والبيانات."; return; }
  const raw = new TextEncoder().encode(JSON.stringify({ entries }));
  const cs = new CompressionStream("gzip"); const w = cs.writable.getWriter(); w.write(raw); w.close();
  const compressed = await new Response(cs.readable).arrayBuffer();
  const r = await fetch(`${url}/api/sync_gzip`, { method: "POST", headers: { "Content-Type": "application/json", "Content-Encoding": "gzip", "X-Workspace-Token": tok }, body: compressed });
  fb.textContent = r.ok ? "تمت المزامنة المضغوطة بنجاح." : "فشل الاتصال بالخادم.";
});

document.getElementById("export-json-btn").addEventListener("click", async () => {
  const entries = await getEntries();
  const blob = new Blob([JSON.stringify({ exported_at: new Date().toISOString(), entries }, null, 2)], { type: "application/json" });
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `hybrid_ai_${Date.now()}.json`; a.click();
});

document.getElementById("clear-cache-btn").addEventListener("click", async () => {
  const db = await openDB(); const tx = db.transaction(STORE_NAME, "readwrite"); tx.objectStore(STORE_NAME).clear(); tx.oncomplete = refreshHistory;
});

if ("serviceWorker" in navigator) window.addEventListener("load", () => navigator.serviceWorker.register("./sw.js").catch(() => {}));
window.addEventListener("DOMContentLoaded", refreshHistory);
