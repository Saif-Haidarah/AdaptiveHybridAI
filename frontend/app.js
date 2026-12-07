const DB_NAME = "AdaptiveHybridAI_v3";
const STORE_NAME = "sessions";
const GEMINI_BASE = ["https:/", "https://googleapis.com", "v1beta", "models"].join("/");
const GROQ_BASE = ["https:/", "https://groq.com", "openai", "v1"].join("/");
const MERMAID_CDN = ["https:/", "cdn.jsdelivr.net", "npm", "mermaid@11.4.1", "dist", "mermaid.min.js"].join("/");
let runtimeConfig = { server_url: "", workspace_token: "" };
let liveModelsCache = { gemini: [], groq: [] };
let attachedFiles = [];
let currentMode = "adaptive";
let searchActive = false;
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
  return new Promise((res, rej) => { const tx = db.transaction(STORE_NAME, "readwrite"); tx.objectStore(STORE_NAME).put(entry); tx.oncomplete = () => res(true); tx.onerror = () => rej(tx.error); });
}
async function getEntries() {
  const db = await openDB();
  return new Promise((res, rej) => { const tx = db.transaction(STORE_NAME, "readonly"); const req = tx.objectStore(STORE_NAME).getAll(); req.onsuccess = () => res(req.result || []); req.onerror = () => rej(req.error); });
}

async function initServerFromConfig() {
  const pill = document.getElementById("server-pill");
  const dot = document.getElementById("server-dot");
  try {
    const cfgResp = await fetch("./config.json", { cache: "no-store" });
    if (cfgResp.ok) runtimeConfig = await cfgResp.json();
  } catch (_) {}
  const url = (runtimeConfig.server_url || "").trim().replace(/\/$/, "");
  if (!url) { pill.textContent = "الخادم: وضع السحابة / المحلي"; dot.className = "status-dot offline"; return; }
  try {
    const h = await fetch(`${url}/api/health`, { signal: AbortSignal.timeout(3000) });
    if (h.ok) { pill.textContent = "الخادم: متصل بـ Colab"; dot.className = "status-dot online"; }
    else { pill.textContent = "الخادم: غير متاح"; dot.className = "status-dot offline"; }
  } catch (_) { pill.textContent = "الخادم: طافي (المسار الاحتياطي نشط)"; dot.className = "status-dot offline"; }
}

const drawer = document.getElementById("side-drawer");
const backdrop = document.getElementById("drawer-backdrop");
const edgeZone = document.getElementById("edge-swipe-zone");
let startX = null, swipeDir = null;
function setDrawer(open) {
  drawer.inert = !open; drawer.style.transform = ""; drawer.classList.toggle("open", open);
  if (open) { backdrop.hidden = false; requestAnimationFrame(() => backdrop.classList.add("visible")); }
  else { backdrop.classList.remove("visible"); setTimeout(() => { if (!drawer.classList.contains("open")) backdrop.hidden = true; }, 220); }
}
edgeZone.addEventListener("pointerdown", e => { startX = e.clientX; swipeDir = "open"; drawer.style.transition = "none"; edgeZone.setPointerCapture(e.pointerId); });
edgeZone.addEventListener("pointermove", e => { if (swipeDir === "open" && startX !== null) drawer.style.transform = `translate3d(${100 - (Math.max(0, Math.min(330, startX - e.clientX)) / 330) * 100}%, 0, 0)`; });
edgeZone.addEventListener("pointerup", e => { if (swipeDir === "open") { const dx = startX - e.clientX; startX = null; swipeDir = null; drawer.style.transition = ""; setDrawer(dx > 50); } });
edgeZone.addEventListener("pointercancel", () => { startX = null; swipeDir = null; drawer.style.transition = ""; setDrawer(false); });
let startY = null;
drawer.addEventListener("pointerdown", e => { if (drawer.classList.contains("open")) { startX = e.clientX; startY = e.clientY; swipeDir = "close"; } });
drawer.addEventListener("pointermove", e => {
  if (swipeDir === "close" && startX !== null) {
    const dx = e.clientX - startX;
    const dy = Math.abs(e.clientY - startY);
    if (dx > 12 && dx > dy) { drawer.style.transition = "none"; drawer.style.transform = `translate3d(${dx}px, 0, 0)`; }
  }
});
drawer.addEventListener("pointerup", e => { if (swipeDir === "close") { const dx = e.clientX - startX; startX = null; swipeDir = null; drawer.style.transition = ""; setDrawer(dx <= 60); } });
drawer.addEventListener("pointercancel", () => { startX = null; swipeDir = null; drawer.style.transition = ""; setDrawer(true); });
document.getElementById("open-drawer-btn").addEventListener("click", () => setDrawer(true));
document.getElementById("close-drawer-btn").addEventListener("click", () => setDrawer(false));
backdrop.addEventListener("click", () => setDrawer(false));
const modeBtn = document.getElementById("mode-dropdown-btn");
const modeMenu = document.getElementById("mode-menu");
modeBtn.addEventListener("click", () => { modeMenu.hidden = !modeMenu.hidden; });
modeMenu.querySelectorAll(".menu-item").forEach(btn => {
  btn.addEventListener("click", () => {
    currentMode = btn.dataset.mode;
    document.getElementById("current-mode-label").textContent = btn.textContent.split(String.fromCharCode(40))[0].trim();
    modeMenu.querySelectorAll(".menu-item").forEach(b => b.classList.remove("active"));
    btn.classList.add("active"); modeMenu.hidden = true;
  });
});

const moreBtn = document.getElementById("more-options-btn");
const moreMenu = document.getElementById("more-menu");
moreBtn.addEventListener("click", () => { moreMenu.hidden = !moreMenu.hidden; });
document.getElementById("new-chat-btn").addEventListener("click", () => { document.getElementById("messages-feed").innerHTML = ""; attachedFiles = []; renderAttachments(); });
document.getElementById("export-pdf-btn").addEventListener("click", () => { moreMenu.hidden = true; window.print(); });
document.getElementById("copy-chat-btn").addEventListener("click", () => { moreMenu.hidden = true; navigator.clipboard?.writeText(document.getElementById("messages-feed").innerText); });

const searchToggleBtn = document.getElementById("search-toggle-btn");
searchToggleBtn.addEventListener("click", () => { searchActive = !searchActive; searchToggleBtn.setAttribute("aria-pressed", String(searchActive)); });

const attachBtn = document.getElementById("attach-plus-btn");
const attachMenu = document.getElementById("attach-menu");
const fileInput = document.getElementById("hidden-file-input");
attachBtn.addEventListener("click", () => { attachMenu.hidden = !attachMenu.hidden; });
attachMenu.querySelectorAll(".menu-item").forEach(item => {
  item.addEventListener("click", () => {
    fileInput.accept = item.dataset.accept || "*/*";
    if (item.dataset.capture) fileInput.setAttribute("capture", item.dataset.capture); else fileInput.removeAttribute("capture");
    attachMenu.hidden = true; fileInput.click();
  });
});
fileInput.addEventListener("change", async () => {
  for (const file of fileInput.files) {
    const text = file.type.startsWith("image/") ? `[Image: ${file.name}]` : await file.text().catch(() => `[File: ${file.name}]`);
    attachedFiles.push({ name: file.name, content: text.slice(0, 6000) });
  }
  fileInput.value = ""; renderAttachments();
});

function renderAttachments() {
  const tray = document.getElementById("attachments-tray");
  tray.innerHTML = ""; tray.hidden = attachedFiles.length === 0;
  attachedFiles.forEach((f, idx) => {
    const chip = document.createElement("span"); chip.className = "file-chip";
    chip.innerHTML = `<span>${f.name}</span><button type="button" aria-label="حذف">×</button>`;
    chip.querySelector("button").addEventListener("click", () => { attachedFiles.splice(idx, 1); renderAttachments(); });
    tray.appendChild(chip);
  });
}

const promptInput = document.getElementById("prompt-input");
promptInput.addEventListener("paste", e => {
  const pasted = (e.clipboardData || window.clipboardData).getData("text");
  const lineCount = pasted.split("\n").length;
  const looksLikeCode = lineCount >= 6 && /[{};=]|def |function |import |const |class /.test(pasted);
  if (looksLikeCode) {
    e.preventDefault();
    const ext = /def |import /.test(pasted) ? "py" : "js";
    attachedFiles.push({ name: `snippet_${attachedFiles.length + 1}.${ext}`, content: pasted });
    renderAttachments();
  }
});
promptInput.addEventListener("input", () => { promptInput.style.height = "auto"; promptInput.style.height = Math.min(140, promptInput.scrollHeight) + "px"; });

const micBtn = document.getElementById("mic-btn");
const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
if (SpeechRec) {
  const rec = new SpeechRec(); rec.lang = "ar-SA"; rec.interimResults = false;
  micBtn.addEventListener("click", () => { micBtn.classList.add("recording"); rec.start(); });
  rec.onresult = e => { promptInput.value = (promptInput.value + " " + e.results[0][0].transcript).trim(); promptInput.dispatchEvent(new Event("input")); };
  rec.onend = () => micBtn.classList.remove("recording");
  rec.onerror = () => micBtn.classList.remove("recording");
} else { micBtn.addEventListener("click", () => alert("المتصفح لا يدعم الإملاء الصوتي المباشر.")); }
async function discoverLiveModels() {
  const gKey = document.getElementById("gemini-key-input").value.trim();
  const qKey = document.getElementById("groq-key-input").value.trim();
  const info = document.getElementById("discovered-info");
  info.textContent = "جاري الاستعلام الحي...";
  if (gKey) {
    try {
      const r = await fetch(GEMINI_BASE, { headers: { "x-goog-api-key": gKey }, signal: AbortSignal.timeout(8000) });
      if (r.ok) { const d = await r.json(); liveModelsCache.gemini = (d.models || []).filter(m => (m.supportedGenerationMethods || []).includes("generateContent") && !m.name.includes("embedding")).map(m => m.name.replace("models/", "")).reverse(); }
    } catch (_) {}
  }
  if (qKey) {
    try {
      const r = await fetch(`${GROQ_BASE}/models`, { headers: { "Authorization": `Bearer ${qKey}` }, signal: AbortSignal.timeout(8000) });
      if (r.ok) { const d = await r.json(); liveModelsCache.groq = (d.data || []).map(m => m.id).filter(id => !id.toLowerCase().includes("whisper") && !id.toLowerCase().includes("guard")); }
    } catch (_) {}
  }
  info.textContent = `Gemini: ${liveModelsCache.gemini[0] || "—"} | Groq: ${liveModelsCache.groq[0] || "—"}`;
}

async function callGeminiWithResume(gKey, baseContents) {
  let accumulated = "";
  let workingContents = JSON.parse(JSON.stringify(baseContents));
  const resumeInstruction = "أكمل النص أو الكود السابق من آخر حرف توقفت عنده بالضبط. ممنوع تكرار أي كلمة سابقة أو بدء مقدمة جديدة.";

  for (let step = 0; step < 3; step++) {
    let stepSuccess = false;
    for (const modelName of liveModelsCache.gemini.slice(0, 3)) {
      try {
        const resp = await fetch(`${GEMINI_BASE}/${modelName}:generateContent`, {
          method: "POST",
          headers: { "Content-Type": "application/json", "x-goog-api-key": gKey },
          body: JSON.stringify({
            contents: workingContents,
            generationConfig: { maxOutputTokens: 2048, temperature: 0.2 }
          }),
          signal: AbortSignal.timeout(25000)
        });
        if (!resp.ok) continue;
        const d = await resp.json();
        const cand = d?.candidates?.[0];
        const chunk = cand?.content?.parts?.[0]?.text || "";
        const reason = cand?.finishReason || "STOP";

        if (chunk) {
          accumulated += chunk;
          stepSuccess = true;
          if (reason !== "MAX_TOKENS") {
            return { text: accumulated, source: `Gemini Live (${modelName})` };
          }
          // انقطع بسبب التوكن -> نجهز التمرير لاستكمال الجزء المتبقي بدون تكرار
          workingContents.push({ role: "model", parts: [{ text: chunk }] });
          workingContents.push({ role: "user", parts: [{ text: resumeInstruction }] });
          break;
        }
      } catch (_) {}
    }
    if (!stepSuccess) break;
  }
  return accumulated ? { text: accumulated, source: "Gemini Live (Resumed)" } : null;
}

async function callGroqWithResume(qKey, baseMessages) {
  let accumulated = "";
  let workingMsgs = JSON.parse(JSON.stringify(baseMessages));
  const resumeInstruction = "أكمل النص أو الكود السابق من آخر حرف توقفت عنده بالضبط دون تكرار أي كلمة سابقة.";

  for (let step = 0; step < 3; step++) {
    let stepSuccess = false;
    for (const modelName of liveModelsCache.groq.slice(0, 3)) {
      try {
        const resp = await fetch(`${GROQ_BASE}/chat/completions`, {
          method: "POST",
          headers: { "Content-Type": "application/json", "Authorization": `Bearer ${qKey}` },
          body: JSON.stringify({ model: modelName, messages: workingMsgs, max_tokens: 2048, temperature: 0.2 }),
          signal: AbortSignal.timeout(25000)
        });
        if (!resp.ok) continue;
        const d = await resp.json();
        const choice = d?.choices?.[0];
        const chunk = choice?.message?.content || "";
        const reason = choice?.finish_reason || "stop";

        if (chunk) {
          accumulated += chunk;
          stepSuccess = true;
          if (reason !== "length") {
            return { text: accumulated, source: `Groq Live (${modelName})` };
          }
          workingMsgs.push({ role: "assistant", content: chunk });
          workingMsgs.push({ role: "user", content: resumeInstruction });
          break;
        }
      } catch (_) {}
    }
    if (!stepSuccess) break;
  }
  return accumulated ? { text: accumulated, source: "Groq Live (Resumed)" } : null;
}

async function routeQuerySafely(fullPrompt, history) {
  const srvUrl = (runtimeConfig.server_url || "").trim().replace(/\/$/, "");
  const srvTok = (runtimeConfig.workspace_token || "").trim();
  const gKey = document.getElementById("gemini-key-input").value.trim();
  const qKey = document.getElementById("groq-key-input").value.trim();
  const allowSearch = document.getElementById("fallback-search-perm").checked && searchActive;
  const allowThink = document.getElementById("fallback-think-perm").checked && currentMode !== "adaptive";

  if (srvUrl && srvTok) {
    try {
      const resp = await fetch(`${srvUrl}/api/chat`, { method: "POST", headers: { "Content-Type": "application/json", "X-Workspace-Token": srvTok }, body: JSON.stringify({ prompt: fullPrompt, history: history.slice(-6), deep_thinking: currentMode === "deep" || currentMode === "reasoning" }), signal: AbortSignal.timeout(25000) });
      if (resp.ok) { const d = await resp.json(); return { text: d.reply || "", source: `Colab Hub [${currentMode}]` }; }
    } catch (_) {}
  }
  const sysHint = `Mode: ${currentMode}. Search: ${allowSearch}. DeepReasoning: ${allowThink}.`;
  if (gKey) {
    if (!liveModelsCache.gemini.length) await discoverLiveModels();
    const contents = history.slice(-6).map(h => ({ role: h.role === "user" ? "user" : "model", parts: [{ text: h.text }] }));
    contents.push({ role: "user", parts: [{ text: sysHint + "\n" + fullPrompt }] });
    const gRes = await callGeminiWithResume(gKey, contents);
    if (gRes) return gRes;
  }
  if (qKey) {
    if (!liveModelsCache.groq.length) await discoverLiveModels();
    const messages = history.slice(-6).map(h => ({ role: h.role === "user" ? "user" : "assistant", content: h.text }));
    messages.push({ role: "user", content: sysHint + "\n" + fullPrompt });
    const qRes = await callGroqWithResume(qKey, messages);
    if (qRes) return qRes;
  }
  return { text: "الوضع المحلي المستقل نشط (0 توكن). تم حفظ رسالتك ومرفقاتك في IndexedDB.", source: "Local Browser JS" };
}
function appendMessage(role, text, meta = "") {
  const feed = document.getElementById("messages-feed");
  const card = document.createElement("article"); card.className = `msg ${role}`;
  if (meta) { const m = document.createElement("div"); m.className = "msg-meta"; m.textContent = meta; card.appendChild(m); }
  const body = document.createElement("div"); body.textContent = text; card.appendChild(body);
  const mmdMatch = text.match(/```mermaid\s*([\s\(\S\)]*?)```/i);
  const htmlMatch = text.match(/```(?:html|svg)\s*([\s\(\S\)]*?)```/i);
  if (mmdMatch || htmlMatch) {
    const artWrap = document.createElement("div"); artWrap.className = "msg-artifact";
    const btnRow = document.createElement("div"); btnRow.className = "artifact-btns";
    if (mmdMatch) {
      const btn = document.createElement("button"); btn.className = "mini-btn"; btn.textContent = "عرض المخطط";
      const stage = document.createElement("div"); stage.className = "diagram-stage"; stage.hidden = true;
      btn.addEventListener("click", async () => {
        stage.hidden = false; stage.textContent = "جاري التصيير...";
        try {
          if (!mermaidLoaded) { await new Promise((res, rej) => { const s = document.createElement("script"); s.src = MERMAID_CDN; s.onload = () => { window.mermaid.initialize({ startOnLoad: false, theme: "dark" }); mermaidLoaded = true; res(); }; s.onerror = rej; document.head.appendChild(s); }); }
          const { svg } = await window.mermaid.render("mmd_" + Date.now(), mmdMatch[1].trim()); stage.innerHTML = svg;
        } catch (err) { stage.textContent = "خطأ صياغة: " + err.message; }
      });
      btnRow.appendChild(btn); artWrap.appendChild(btnRow); artWrap.appendChild(stage);
    }
    if (htmlMatch) {
      const btn = document.createElement("button"); btn.className = "mini-btn"; btn.textContent = "تشغيل المحاكاة";
      const frame = document.createElement("iframe"); frame.className = "sandbox-frame"; frame.setAttribute("sandbox", "allow-scripts"); frame.hidden = true;
      btn.addEventListener("click", () => { frame.hidden = false; frame.srcdoc = '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; img-src data:;">' + htmlMatch[1].trim(); });
      btnRow.appendChild(btn); if (!artWrap.contains(btnRow)) artWrap.appendChild(btnRow); artWrap.appendChild(frame);
    }
    card.appendChild(artWrap);
  }
  feed.appendChild(card); card.scrollIntoView({ behavior: "smooth", block: "end" });
}

document.getElementById("prompt-form").addEventListener("submit", async e => {
  e.preventDefault();
  const rawPrompt = promptInput.value.trim();
  if (!rawPrompt && !attachedFiles.length) return;
  const filesSummary = attachedFiles.map(f => `\n--- File: ${f.name} ---\n${f.content}`).join("\n");
  const displayPrompt = rawPrompt + (attachedFiles.length ? `\n[مرفقات: ${attachedFiles.map(f => f.name).join(", ")}]` : "");
  promptInput.value = ""; promptInput.style.height = "42px"; attachedFiles = []; renderAttachments();
  const entries = await getEntries();
  const history = entries.flatMap(it => [{ role: "user", text: it.prompt }, { role: "assistant", text: it.reply }]);
  appendMessage("user", displayPrompt);
  const res = await routeQuerySafely(rawPrompt + filesSummary, history);
  appendMessage("assistant", res.text, res.source);
  await saveEntry({ id: String(Date.now()), created_at: new Date().toISOString(), prompt: displayPrompt, reply: res.text, source: res.source });
  await refreshHistory();
});

async function refreshHistory() {
  const entries = await getEntries();
  const list = document.getElementById("history-list"); list.innerHTML = "";
  entries.slice(-15).reverse().forEach(item => {
    const li = document.createElement("li"); li.textContent = item.prompt.slice(0, 48);
    li.addEventListener("click", () => { appendMessage("user", item.prompt); appendMessage("assistant", item.reply, item.source); setDrawer(false); });
    list.appendChild(li);
  });
}

document.getElementById("discover-models-btn").addEventListener("click", discoverLiveModels);
document.getElementById("sync-drive-btn").addEventListener("click", async () => {
  const fb = document.getElementById("sync-feedback");
  const url = (runtimeConfig.server_url || "").trim().replace(/\/$/, "");
  const tok = (runtimeConfig.workspace_token || "").trim();
  const entries = await getEntries();
  if (!url || !tok || !entries.length) { fb.textContent = "الخادم غير نشط أو لا توجد بيانات."; return; }
  const raw = new TextEncoder().encode(JSON.stringify({ entries }));
  const cs = new CompressionStream("gzip"); const w = cs.writable.getWriter(); w.write(raw); w.close();
  const compressed = await new Response(cs.readable).arrayBuffer();
  const r = await fetch(`${url}/api/sync_gzip`, { method: "POST", headers: { "Content-Type": "application/json", "Content-Encoding": "gzip", "X-Workspace-Token": tok }, body: compressed });
  fb.textContent = r.ok ? "تمت المزامنة المضغوطة بنجاح." : "فشل الاتصال بالخادم.";
});
document.getElementById("export-json-btn").addEventListener("click", async () => {
  moreMenu.hidden = true; const entries = await getEntries();
  const blob = new Blob([JSON.stringify({ exported_at: new Date().toISOString(), entries }, null, 2)], { type: "application/json" });
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `hybrid_ai_${Date.now()}.json`; a.click();
});
document.getElementById("clear-cache-btn").addEventListener("click", async () => {
  const db = await openDB(); const tx = db.transaction(STORE_NAME, "readwrite"); tx.objectStore(STORE_NAME).clear(); tx.oncomplete = refreshHistory;
});

if ("serviceWorker" in navigator) window.addEventListener("load", () => navigator.serviceWorker.register("./sw.js").catch(() => {}));
window.addEventListener("DOMContentLoaded", async () => { await initServerFromConfig(); await refreshHistory(); });
/* --- إغلاق تلقائي لأي قائمة منبثقة عند لمس أي مكان خارجها --- */
document.addEventListener("pointerdown", e => {
  if (!modeMenu.hidden && !modeMenu.contains(e.target) && !modeBtn.contains(e.target)) modeMenu.hidden = true;
  if (!moreMenu.hidden && !moreMenu.contains(e.target) && !moreBtn.contains(e.target)) moreMenu.hidden = true;
  if (!attachMenu.hidden && !attachMenu.contains(e.target) && !attachBtn.contains(e.target)) attachMenu.hidden = true;
});

/* --- زر تبديل عرض سطح المكتب للجوال --- */
document.getElementById("toggle-desktop-btn").addEventListener("click", () => {
  moreMenu.hidden = true;
  document.body.classList.toggle("desktop-forced");
});

/* --- بطاقات التجربة الفورية لرؤية المخرجات التفاعلية مباشرة --- */
const DEMO_SAMPLES = {
  mermaid: {
    q: "اعرض مخطط تدفق القرار للنظام الهجين",
    a: "إليك مخطط تدفق القرار بين المسارات الأربعة:\n```mermaid\ngraph TD\n  A[طلب المستخدم] --> B{خادم Colab متصل؟}\n  B -->|نعم| C[تنفيذ SciPy + 3D]\n  B -->|لا| D[اكتشاف حي Gemini/Groq]\n  D --> E[حفظ في IndexedDB]\n```"
  },
  sim: {
    q: "شغّل محاكاة موجة تفاعلية معزولة",
    a: "تم توليد محاكاة تفاعلية معزولة داخل الصفحة:\n```html\n<div style='font-family:sans-serif;color:#f5f5f7;padding:12px;text-align:center'><h3>محاكاة تردد الموجة</h3><input id='f' type='range' min='1' max='10' value='4' style='width:80%'><canvas id='c' width='320' height='140' style='display:block;margin:10px auto;background:#161b26;border-radius:10px'></canvas><script>const c=document.getElementById('c'),x=c.getContext('2d'),f=document.getElementById('f');let t=0;function loop(){x.clearRect(0,0,320,140);x.strokeStyle='#38bdf8';x.lineWidth=2.5;x.beginPath();for(let i=0;i<320;i++){const y=70+Math.sin(i*0.03*f.value+t)*42;i?x.lineTo(i,y):x.moveTo(i,y);}x.stroke();t+=0.08;requestAnimationFrame(loop);}loop();</script></div>\n```"
  },
  code: {
    q: "اعرض مثال تحسين رياضي بايثون",
    a: "تم التحقق من نموذج البرمجة الخطية:\n```python\nfrom scipy.optimize import linprog\nres = linprog([-40, -50, -45], A_ub=[[2,1,3],[1,2,1],[3,2,1]], b_ub=[240,180,300], bounds=[(0,60),(0,50),(10,40)])\nprint('Optimal Profit:', -res.fun)\n```\nالنتيجة المحققة: الربح الأمثل = $5,880.00."
  }
};

document.querySelectorAll(".demo-trigger").forEach(btn => {
  btn.addEventListener("click", () => {
    const sample = DEMO_SAMPLES[btn.dataset.demo];
    if (!sample) return;
    appendMessage("user", sample.q);
    appendMessage("assistant", sample.a, "Local Interactive Demo (0 Tokens)");
  });
});
/* --- حفظ المفاتيح محلياً في متصفح كل جهاز لسهولة التعدد --- */
const gInput = document.getElementById("gemini-key-input");
const qInput = document.getElementById("groq-key-input");
gInput.value = localStorage.getItem("hybrid_g_key") || "";
qInput.value = localStorage.getItem("hybrid_q_key") || "";
gInput.addEventListener("change", () => localStorage.setItem("hybrid_g_key", gInput.value.trim()));
qInput.addEventListener("change", () => localStorage.setItem("hybrid_q_key", qInput.value.trim()));
