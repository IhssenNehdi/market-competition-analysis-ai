pdfjsLib.GlobalWorkerOptions.workerSrc =
  "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js";


const pageTabs = document.getElementById("pageTabs");


// PDF Preview DOM
const pdfCanvas = document.getElementById("pdfCanvas");
const pdfPageWrap = document.getElementById("pdfPageWrap");
const textLayerDiv = document.getElementById("textLayer");
const pdfViewport = document.getElementById("pdfViewport");

const prevPageBtn = document.getElementById("prevPageBtn");
const nextPageBtn = document.getElementById("nextPageBtn");
const pageNowEl = document.getElementById("pageNow"); 
const pageTotalEl = document.getElementById("pageTotal");
const pageInput = document.getElementById("pageInput");
const goPageBtn = document.getElementById("goPageBtn");
const pdfPickerWrap = document.getElementById("pdfPickerWrap");
const pdfPickerSelect = document.getElementById("pdfPickerSelect");

const plausiBtn = document.getElementById("plausiBtn");
const ciBtn = document.getElementById("ciBtn");
const legalBtn = document.getElementById("legalBtn");
const competitionBtn = document.getElementById("competitionBtn");






const dropzonePdf = document.getElementById("dropzonePdf");
const fileInputPdf = document.getElementById("fileInputPdf");
const removeBtnPdf = document.getElementById("removeBtnPdf");
const fileMetaPdf = document.getElementById("fileMetaPdf");

const dropzoneXls = document.getElementById("dropzoneXls");
const fileInputXls = document.getElementById("fileInputXls");
const removeBtnXls = document.getElementById("removeBtnXls");
const fileMetaXls = document.getElementById("fileMetaXls");

const dropzoneIndd = document.getElementById("dropzoneIndd");
const fileInputIndd = document.getElementById("fileInputIndd");
const removeBtnIndd = document.getElementById("removeBtnIndd");
const fileMetaIndd = document.getElementById("fileMetaIndd");


const analyzeBtn = document.getElementById("analyzeBtn");
const clearBtn = document.getElementById("clearBtn");
const pdfEndpoint = document.getElementById("pdfEndpoint");

const errorBox = document.getElementById("errorBox");
const errorText = document.getElementById("errorText");
const emptyBox = document.getElementById("emptyBox");
const resultBox = document.getElementById("resultBox");

const exportBtn = document.getElementById("exportBtn");



const ticketsWrap = document.getElementById("ticketsWrap");

const drawer = document.getElementById("drawer");
const drawerBody = document.getElementById("drawerBody");
const drawerTitle = document.getElementById("drawerTitle");
const drawerCloseBtn = document.getElementById("drawerCloseBtn");
const drawerBackdrop = document.getElementById("drawerBackdrop");


const hlLayer = document.getElementById("hlLayer");

const pageIndex = new Map();
const pageTextDivs = new Map();

const pageItems = new Map();

let pinnedTicket = null;


const pageBlocks = new Map();


let lastRunId = null;

let currentPdf = null;
let currentPdfs = [];
let currentExcel = null;
let currentIndd = null;

let currentMode = null;         // "pdfcheck" | "plausi" | "infocheck"
const pageInfo = new Map();     // pageNumber -> infocheck payload (object)
let selectedCompareProductIdx = 0; // index into payload.per_product


const infoPageResults = new Map(); 
let infoPagesTotal = 0;
let infoMetaText = "";
let infoCurrentPage = 0;           
let lastInfoRunId = null;          

const infoPageProductSlots = new Map(); 


let currentUploadId = null;





let currentExportMode = "pdfcheck";
const exportSplitWrap = document.getElementById("exportSplitWrap");
const exportDropdown = document.getElementById("exportDropdown");
const exportBtnLabel = document.getElementById("exportBtnLabel");

const exportModeLabels = {
  pdfcheck: "Rechtschreibprüfung exportieren",
  plausicheck: "Plausibilitätschecks exportieren",
  infocheck: "Abgleich Werbeliste exportieren",
  cicheck: "CI Konformität exportieren",
  rechtskonformitaet: "Rechtskonformität exportieren",
  merged_pdf_plausi: "PDFCheck + Plausi exportieren",
  wettbewerbsanalyse_bericht: "Wettbewerbsanalyse Bericht exportieren",
};

document.addEventListener("click", () => exportSplitWrap.classList.remove("open"));

exportBtn.addEventListener("click", (e) => {
  if (!exportBtn.disabled) {
    exportSplitWrap.classList.toggle("open");
    e.stopPropagation();
  }
});

exportDropdown.querySelectorAll(".export-option").forEach(opt => {
  opt.addEventListener("click", async (e) => {
    e.stopPropagation();
    currentExportMode = opt.dataset.value;
    exportBtnLabel.textContent = exportModeLabels[currentExportMode];
    exportDropdown.querySelectorAll(".export-option").forEach(o => o.classList.remove("selected"));
    opt.classList.add("selected");
    exportSplitWrap.classList.remove("open");
    await doExport();
  });
});






const devModeToggle = document.getElementById("devModeToggle");
let DEV_MODE = false;
if (devModeToggle) {
  devModeToggle.addEventListener("change", () => {
    DEV_MODE = !!devModeToggle.checked;
    // re-render current view
    if (currentMode === "infocheck") renderTabsAndContent();
  });
}



async function ensureUploadIdForCurrentPdf() {
  if (!currentPdf || currentPdfs.length !== 1) return null;
  if (currentUploadId) return currentUploadId;

  const fd = new FormData();
  fd.append("pdf", currentPdf);

  const res = await fetch("http://localhost:8001/api/uploads/start", {
    method: "POST",
    body: fd
  });
  if (!res.ok) throw new Error(await res.text());

  const data = await res.json();
  currentUploadId = data.upload_id;
  updateActionButtons();
  return currentUploadId;
}



async function ensureUploadIdForMultiplePdfs() {
  if (!currentPdfs || currentPdfs.length < 2) return null;
  if (currentUploadId) return currentUploadId;

  const fd = new FormData();

  for (const f of currentPdfs) fd.append("pdfs", f);

  const res = await fetch("http://localhost:8001/api/uploads/start_multi", {
    method: "POST",
    body: fd
  });
  if (!res.ok) throw new Error(await res.text());

  const data = await res.json();
  currentUploadId = data.upload_id;

  updateActionButtons();
  return currentUploadId;
}







function showError(msg) {
  errorText.textContent = msg || "Unbekannter Fehler";
  errorBox.style.display = "block";
}
function clearError() {
  errorBox.style.display = "none";
  errorText.textContent = "";
}

function syncOutputToPreviewPage() {
  if (!pdfDoc) return;
  currentPageIndex = pdfPageNum;
  renderTabsAndContent();
}


const excelBtn = document.getElementById("excelBtn");

function resetInfoPaging() {
  infoPageResults.clear();
  infoPageProductSlots.clear();
  infoPagesTotal = 0;
  infoMetaText = "";
  infoCurrentPage = 0;
  lastInfoRunId = null;
  currentMode = null;
  pageInfo.clear();
  pageTabs.style.display = "none";
  pageTabs.innerHTML = "";
}

function renderInfoTabsAndContent() {
  if (!infoPagesTotal && infoPageResults.size === 0) {
    pageTabs.style.display = "none";
    return;
  }

  // Tabs
  pageTabs.style.display = "block";
  pageTabs.className = "tabs";
  pageTabs.innerHTML = "";

  const mkTab = (label, idx) => {
    const el = document.createElement("div");
    el.className = "tab" + (idx === infoCurrentPage ? " active" : "");
    el.textContent = label;
    el.addEventListener("click", () => {
      infoCurrentPage = idx;
      renderInfoTabsAndContent();
    });
    pageTabs.appendChild(el);
  };

  mkTab("Überblick", 0);

  const maxPage = infoPagesTotal || Math.max(0, ...Array.from(infoPageResults.keys()));
  for (let p = 1; p <= maxPage; p++) mkTab(`Page ${p}`, p);

  if (infoCurrentPage === 0) {
    showInfoDetail("Infocheck – Überblick");
    infocheckDetailBody.innerHTML = `
      <div class="alert">
        <div class="alertTitle">Progress</div>
        <div class="muted" style="white-space:pre-wrap">${escapeHtml(infoMetaText || "")}</div>
      </div>
    `;
    return;
  }

  const payload = infoPageResults.get(infoCurrentPage);
  if (!payload) {
    showInfoDetail(`Abgleich Werbeliste – Seite ${infoCurrentPage}`);
    infocheckDetailBody.innerHTML = `
      <div class="alert">
        <div class="alertTitle">Warte auf Ergebnis…</div>
        <div class="muted">(Für diese Seite liegt noch kein Ergebnis vor.)</div>
      </div>
    `;
    return;
  }

  renderInfoCheck(payload);
}






function canvasToPngFile(canvas, filename = "page.png") {
  return new Promise((resolve, reject) => {
    canvas.toBlob((blob) => {
      if (!blob) return reject(new Error("Canvas-Export fehlgeschlagen (toBlob hat null zurückgegeben)."));
      resolve(new File([blob], filename, { type: "image/png" }));
    }, "image/png");
  });
}

excelBtn.addEventListener("click", async () => {
  if (!currentPdf || !currentExcel || currentPdfs.length !== 1) return;

  clearError();
  resetPaging();      
  resetInfoPaging();   
  setResult("");

  try {
    const endpoint = "http://localhost:8001/api/infocheck_pdf?dpi=300";
    const uid = await ensureUploadIdForCurrentPdf();
    const fd = new FormData();
    fd.append("pdf", currentPdf);
    fd.append("excel", currentExcel);
    fd.append("upload_id", uid);

    const res = await fetch(endpoint, { method: "POST", body: fd });
    if (!res.ok) throw new Error(await res.text());

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop();

      for (const line of lines) {
        if (!line.trim()) continue;

        let msg;
        try { msg = JSON.parse(line); }
        catch { continue; }

        // ---- START ----
        if (msg.type === "start") {
          currentMode = "infocheck";

          infoPagesTotal = Number(msg.pages) || 0;
          infoMetaText = `Starte Abgleich Werbeliste (parallel pro Produkt). Seiten: ${infoPagesTotal}\n`;
          infoCurrentPage = 0;

          if (msg.run_id) {
            lastInfoRunId = msg.run_id;
            lastRunId = msg.run_id; 
            if (msg.upload_id) currentUploadId = msg.upload_id;
          }

          updateActionButtons();
          renderTabsAndContent();
          continue;
        }

        // ---- PRODUCT RESULT (streamed as each finishes) ----
        if (msg.type === "product_result") {
          const pageNum = Number(msg.page);
          const item = msg.result;

          if (!infoPageProductSlots.has(pageNum)) infoPageProductSlots.set(pageNum, new Map());
          const slots = infoPageProductSlots.get(pageNum);

          const pi = Number(item?.product_index || 0) || (slots.size + 1);
          slots.set(pi, item);

          const perProduct = Array.from(slots.entries())
            .sort((a, b) => a[0] - b[0])
            .map(([_, v]) => v);

          const products = perProduct
            .map(x => x?.product)
            .filter(Boolean);

          const payload = {
            flyer_extractions: { products }, 
            per_product: perProduct
          };

          infoPageResults.set(pageNum, payload);
          pageInfo.set(pageNum, payload); 

          infoMetaText += `✅ Seite ${pageNum}: Produkt #${pi} fertig\n`;

          if (infoCurrentPage === 0) infoCurrentPage = pageNum;
          if (currentPageIndex === 0) currentPageIndex = pageNum; 

          renderTabsAndContent();
          continue;
        }

        // ---- PAGE DONE ----
        if (msg.type === "page_done") {
          const pageNum = Number(msg.page);
          const count = Number(msg.products || 0);
          infoMetaText += `✅ Seite ${pageNum} abgeschlossen (${count} Produkte)\n`;
          renderTabsAndContent();
          continue;
        }

        // ---- PAGE ERROR ----
        if (msg.type === "page_error") {
          const pageNum = Number(msg.page);
          infoMetaText += `❌ Seite ${pageNum} Fehler: ${msg?.error?.error || "unknown"}\n`;
          renderTabsAndContent();
          continue;
        }

        // ---- DONE ----
        if (msg.type === "done") {
          infoMetaText += `\n✅ DONE\n`;
          updateActionButtons();
          renderTabsAndContent();
          continue;
        }
      }
    }
  } catch (err) {
    showError(err?.message || String(err));
  }
});


function computeBlocksFromTextDivs(textDivs) {
  const nodes = textDivs
    .map((d, idx) => ({ d, idx, r: d.getBoundingClientRect() }))
    .filter(x => x.d && x.r && x.r.width > 0 && x.r.height > 0);

  if (nodes.length === 0) return [];

  const wrap = pdfPageWrap.getBoundingClientRect();
  for (const n of nodes) {
    n.x1 = n.r.left - wrap.left;
    n.y1 = n.r.top - wrap.top;
    n.x2 = n.r.right - wrap.left;
    n.y2 = n.r.bottom - wrap.top;
  }

  nodes.sort((a, b) => (a.y1 - b.y1) || (a.x1 - b.x1));

  const lineTol = 4;
  const lines = [];
  for (const n of nodes) {
    let line = lines[lines.length - 1];
    if (!line || Math.abs(n.y1 - line.y) > lineTol) {
      lines.push({ y: n.y1, items: [n] });
    } else {
      line.items.push(n);
      line.y = (line.y + n.y1) / 2;
    }
  }

  const gapTol = 14; 
  const blocks = [];
  let cur = null;

  function lineRect(line) {
    let x1 = Infinity, y1 = Infinity, x2 = -Infinity, y2 = -Infinity;
    for (const it of line.items) {
      x1 = Math.min(x1, it.x1);
      y1 = Math.min(y1, it.y1);
      x2 = Math.max(x2, it.x2);
      y2 = Math.max(y2, it.y2);
    }
    return { x1, y1, x2, y2 };
  }

  for (let i = 0; i < lines.length; i++) {
    const ln = lines[i];
    const rect = lineRect(ln);

    if (!cur) {
      cur = {
        startIdx: Math.min(...ln.items.map(x => x.idx)),
        endIdx: Math.max(...ln.items.map(x => x.idx)),
        rect
      };
      continue;
    }

    const prevLine = lines[i - 1];
    const prevRect = lineRect(prevLine);
    const gap = rect.y1 - prevRect.y2;

    if (gap > gapTol) {
      blocks.push(cur);
      cur = {
        startIdx: Math.min(...ln.items.map(x => x.idx)),
        endIdx: Math.max(...ln.items.map(x => x.idx)),
        rect
      };
    } else {
      cur.startIdx = Math.min(cur.startIdx, ...ln.items.map(x => x.idx));
      cur.endIdx = Math.max(cur.endIdx, ...ln.items.map(x => x.idx));
      cur.rect = {
        x1: Math.min(cur.rect.x1, rect.x1),
        y1: Math.min(cur.rect.y1, rect.y1),
        x2: Math.max(cur.rect.x2, rect.x2),
        y2: Math.max(cur.rect.y2, rect.y2),
      };
    }
  }
  if (cur) blocks.push(cur);

  const pad = 6;
  for (const b of blocks) {
    b.rect.x1 = Math.max(0, b.rect.x1 - pad);
    b.rect.y1 = Math.max(0, b.rect.y1 - pad);
    b.rect.x2 = b.rect.x2 + pad;
    b.rect.y2 = b.rect.y2 + pad;
  }

  return blocks;
}


function norm(s) {
  return String(s || "")
    .replace(/\s+/g, " ")
    .replace(/[’‘]/g, "'")
    .replace(/[“”]/g, '"')
    .trim()
    .toLowerCase();
}

function buildIndex(textContent) {
  let full = "";
  const charMap = [];
  for (let i = 0; i < textContent.items.length; i++) {
    const s = textContent.items[i].str || "";
    const start = full.length;
    full += s;
    const end = full.length;
    charMap.push({ start, end });
    full += " "; 
  }
  return { fullText: norm(full), charMap };
}

function findBestMatch(fullTextNorm, query) {
  const q = norm(query);
  if (!q) return null;

  const at = fullTextNorm.indexOf(q);
  if (at !== -1) return { start: at, end: at + q.length, score: 1 };

  const qShort = q.slice(0, 180);
  const at2 = fullTextNorm.indexOf(qShort);
  if (at2 !== -1) return { start: at2, end: at2 + qShort.length, score: 0.8 };

  return null; 
}

function matchToItemIndices(charMap, match) {
  const hit = [];
  for (let i = 0; i < charMap.length; i++) {
    const r = charMap[i];
    if (r.end < match.start) continue;
    if (r.start > match.end) break;
    if (r.end >= match.start && r.start <= match.end) hit.push(i);
  }
  return hit;
}

function clearHighlight() {
  hlLayer.innerHTML = "";
}


function setResult(text) {
  clearError();
  if (text && text.length) {
    resultBox.textContent = text;
    resultBox.style.display = "block";
    emptyBox.style.display = "none";
    clearBtn.disabled = false;
  } else {
    resultBox.textContent = "";
    resultBox.style.display = "none";
    emptyBox.style.display = "block";
    clearBtn.disabled = true;
  }
}

function setButtonsEnabled(enabled) {
  analyzeBtn.disabled = !enabled;
  plausiBtn.disabled = !enabled;
  clearBtn.disabled = !enabled && !(resultBox.textContent || "").length;
  ciBtn.disabled = !enabled;
}

function renderPdfPicker() {
  if (!pdfPickerWrap || !pdfPickerSelect) return;
  if (currentPdfs.length <= 1) {
    pdfPickerWrap.style.display = "none";
    pdfPickerSelect.innerHTML = "";
    return;
  }

  pdfPickerWrap.style.display = "inline-flex";
  const currentIdx = Math.max(0, currentPdfs.findIndex((f) => f === currentPdf));
  pdfPickerSelect.innerHTML = currentPdfs.map((f, idx) => {
    const safeName = String(f.name || `PDF ${idx + 1}`)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
    const selected = idx === currentIdx ? " selected" : "";
    return `<option value="${idx}"${selected}>${idx + 1}. ${safeName}</option>`;
  }).join("");
  pdfPickerSelect.value = String(currentIdx);
}

function setPdf(fileOrFiles) {
  setResult("");
  lastRunId = null;
  currentUploadId = null;

  const incoming = Array.isArray(fileOrFiles)
    ? fileOrFiles
    : (fileOrFiles ? [fileOrFiles] : []);

  if (!incoming.length) {
    currentPdfs = [];
    currentPdf = null;
    removeBtnPdf.style.display = "none";
    fileMetaPdf.style.display = "none";
    resetPreview();
    renderPdfPicker();
    updateActionButtons();
    return;
  }

  const validPdfs = incoming.filter((f) =>
    (f?.type === "application/pdf") || (f?.name || "").toLowerCase().endsWith(".pdf")
  );

  if (validPdfs.length !== incoming.length) {
    showError("Bitte nur PDF-Dateien hochladen.");
  }

  if (!validPdfs.length) {
    currentPdfs = [];
    currentPdf = null;
    removeBtnPdf.style.display = "none";
    fileMetaPdf.style.display = "none";
    resetPreview();
    renderPdfPicker();
    updateActionButtons();
    return;
  }

  currentPdfs = validPdfs;
  currentPdf = validPdfs[0];

  removeBtnPdf.style.display = "inline-block";
  fileMetaPdf.style.display = "block";

  if (currentPdfs.length === 1) {
    fileMetaPdf.textContent = `${currentPdf.name} • ${(currentPdf.size / 1024).toFixed(1)} KB • PDF`;
    fileMetaPdf.title = currentPdf.name;
  } else {
    const totalKb = currentPdfs.reduce((sum, f) => sum + (f.size || 0), 0) / 1024;
    fileMetaPdf.textContent = `${currentPdfs.length} PDFs • ${totalKb.toFixed(1)} KB`;
    fileMetaPdf.title = currentPdfs.map(f => f.name).join("\n");
  }

  if (currentPdfs.length === 1) {
    ensureUploadIdForCurrentPdf().catch(err => showError(err.message || String(err)));
  } else {
    ensureUploadIdForMultiplePdfs().catch(err => showError(err.message || String(err)));
  }

  renderPdfPicker();
  loadPdfForPreview(currentPdf).catch(err => {
    showError("PDF-Vorschau fehlgeschlagen: " + (err?.message || err));
    resetPreview();
  });

  updateActionButtons();
}

function setExcel(file) {
  currentExcel = file || null;

  if (!currentExcel) {
    removeBtnXls.style.display = "none";
    fileMetaXls.style.display = "none";
    updateActionButtons();
    return;
  }

  const name = (currentExcel.name || "").toLowerCase();
  const ok = name.endsWith(".xlsx") || name.endsWith(".xls") || name.endsWith(".csv");
  if (!ok) {
    currentExcel = null;
    showError("Bitte nur Excel-Dateien (.xlsx/.xls) oder .csv hochladen.");
    removeBtnXls.style.display = "none";
    fileMetaXls.style.display = "none";
    updateActionButtons();
    return;
  }

  removeBtnXls.style.display = "inline-block";
  fileMetaXls.style.display = "block";
  fileMetaXls.textContent = `${currentExcel.name} • ${(currentExcel.size / 1024).toFixed(1)} KB`;

  updateActionButtons();
}

function setIndd(file) {
  currentIndd = file || null;

  if (!currentIndd) {
    removeBtnIndd.style.display = "none";
    fileMetaIndd.style.display = "none";
    updateActionButtons();
    return;
  }

  const name = (currentIndd.name || "").toLowerCase();
  const ok = name.endsWith(".indd");
  if (!ok) {
    currentIndd = null;
    showError("Bitte nur InDesign-Dateien (.indd) hochladen.");
    removeBtnIndd.style.display = "none";
    fileMetaIndd.style.display = "none";
    updateActionButtons();
    return;
  }

  removeBtnIndd.style.display = "inline-block";
  fileMetaIndd.style.display = "block";
  fileMetaIndd.textContent = `${currentIndd.name} • ${(currentIndd.size / 1024).toFixed(1)} KB • INDD`;

  updateActionButtons();
}

function updateActionButtons() {
  const pdfCount = currentPdfs.length;
  const hasAnyPdf = pdfCount > 0;
  const hasSinglePdf = pdfCount === 1;
  const hasMultiplePdfs = pdfCount > 1;

  analyzeBtn.disabled = !hasSinglePdf;
  plausiBtn.disabled = !hasSinglePdf;

  if (excelBtn) excelBtn.disabled = !(hasSinglePdf && currentExcel);

  const ciBtn = document.getElementById("ciBtn");
  if (ciBtn) ciBtn.disabled = hasMultiplePdfs || !(currentPdf || currentIndd);

  if (legalBtn) legalBtn.disabled = !hasSinglePdf;
  if (competitionBtn) competitionBtn.disabled = !hasMultiplePdfs;

  if (exportBtn) exportBtn.disabled = !(hasSinglePdf && currentUploadId);

  clearBtn.disabled = !hasAnyPdf && !(resultBox.textContent || "").length;
}

const infocheckWrap = document.getElementById("infocheckWrap");
const infocheckMenu = document.getElementById("infocheckMenu");
const infocheckDetail = document.getElementById("infocheckDetail");
const infocheckTitle = document.getElementById("infocheckTitle");
const infocheckDetailBody = document.getElementById("infocheckDetailBody");
const infocheckBackBtn = document.getElementById("infocheckBackBtn");

function showInfoMenu() {
  infocheckWrap.style.display = "block";
  infocheckMenu.style.display = "grid";
  infocheckDetail.style.display = "none";
  emptyBox.style.display = "none";
  ticketsWrap.style.display = "none";
  resultBox.style.display = "none";
}

function showInfoDetail(title) {
  infocheckWrap.style.display = "block";
  infocheckMenu.style.display = "none";
  infocheckDetail.style.display = "block";
  infocheckTitle.textContent = title || "Details";
  emptyBox.style.display = "none";
  ticketsWrap.style.display = "none";
  resultBox.style.display = "none";
}

infocheckBackBtn.addEventListener("click", () => {
  infocheckDetailBody.innerHTML = "";
  showInfoMenu();
});


function openJsonDrawer(title, obj) {
  openDrawer(title, typeof obj === "string" ? obj : JSON.stringify(obj, null, 2));
}

function asArray(x) { return Array.isArray(x) ? x : (x ? [x] : []); }

function renderInfoCheck(payload) {
  const per = Array.isArray(payload?.per_product) ? payload.per_product : [];

  showInfoDetail(infocheckTitle.textContent || "Abgleich Werbeliste");

  const body = infocheckDetailBody;
  body.innerHTML = "";

  if (!per.length) {
    body.innerHTML = `
      <div class="alert">
        <div class="alertTitle">Warte auf Ergebnisse…</div>
        <div class="muted">(Noch keine Produkt-Vergleiche angekommen.)</div>
      </div>
    `;
    return;
  }

  const normMM = (mm) => {
    const x = String(mm || "").trim().toUpperCase();
    if (x === "NONE" || x === "LOW" || x === "HIGH") return x;
    return "LOW";
  };

  per.forEach((item, i) => {
    const product = item?.product || {};
    const compare = item?.compare || {};
    const mm = normMM(
      compare?.products?.[0]?.mismatch ??
      compare?.mismatch
    );

    const title =
      product?.title ||
      compare?.title ||
      `Produkt ${item?.product_index ?? (i + 1)}`;

    const reason =
      String(compare?.mismatch_reason || "").trim() ||
      (mm === "HIGH" ? "Starke Abweichung gefunden." :
        mm === "LOW" ? "Leichte Abweichung gefunden." :
          "Keine Abweichung.");

    const card = document.createElement("div");
    card.className = `ticket mm-${mm}`;

    card.innerHTML = `
      <div class="ticketTop">
        <div class="ticketMain">
          <div class="ticketKVs">
            <div class="kv">
              <span class="k">Produkt:</span>
              <span class="v">${escapeHtml(title)}</span>
            </div>
            <div class="kv">
              <span class="k">Mismatch:</span>
              <span class="v">${escapeHtml(mm)}</span>
            </div>
            <div class="kv">
              <span class="k">Grund:</span>
              <span class="v">${escapeHtml(reason)}</span>
            </div>
          </div>
        </div>

        <div class="badges">
          <div class="badge">${escapeHtml(mm)}</div>
        </div>
      </div>
    `;

    card.addEventListener("click", () => {
      openJsonDrawer(`Infocheck • ${mm} • ${title}`, item);
    });

    body.appendChild(card);
  });
}


function renderHeader(title) {
  showInfoDetail(title);
  infocheckDetailBody.innerHTML = "";
  return infocheckDetailBody;
}


function exportName(originalName) {
  const name = originalName || "document.pdf";
  const lower = name.toLowerCase();
  if (lower.endsWith(".pdf")) return name.slice(0, -4) + "_Kommentiert.pdf";
  return name + "_Kommentiert.pdf";
}

function filenameFromContentDisposition(cd) {
  if (!cd) return null;
  const mStar = cd.match(/filename\*\s*=\s*UTF-8''([^;]+)/i);
  if (mStar && mStar[1]) return decodeURIComponent(mStar[1].trim());
  const m = cd.match(/filename\s*=\s*"?([^"]+)"?/i);
  if (m && m[1]) return m[1].trim();
  return null;
}



async function doExport() {
  if (currentExportMode === "wettbewerbsanalyse_bericht") {
    clearError();
    setResult(
      "Wettbewerbsanalyse Bericht-Export ist aktuell ein Platzhalter.\n\n" +
      "Die Funktion wird spaeter mit einem eigenen Backend-Export angebunden."
    );
    return;
  }

  if (!currentPdf || currentPdfs.length !== 1) {
    showError("Export ist nur mit genau einer PDF moeglich.");
    return;
  }
  if (!currentUploadId) {
    showError("Bitte zuerst eine Analyse durchführen (damit ein upload_id erzeugt wird).");
    return;
  }
  clearError();
  exportBtn.disabled = true;
  const oldLabel = exportBtnLabel.textContent;
  exportBtnLabel.textContent = "Exportiere…";
  try {
    const fd = new FormData();
    fd.append("pdf", currentPdf);
    fd.append("upload_id", currentUploadId);
    fd.append("export_mode", currentExportMode);
    const res = await fetch("http://localhost:8001/api/export_pdf", { method: "POST", body: fd });
    if (!res.ok) throw new Error(await res.text());
    const blob = await res.blob();
    const cd = res.headers.get("content-disposition") || "";
    const serverName = filenameFromContentDisposition(cd);
    const outName = serverName || exportName(currentPdf.name);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = outName;
    document.body.appendChild(a); a.click(); a.remove();
    URL.revokeObjectURL(url);
  } catch (err) {
    showError(err?.message || String(err));
  } finally {
    exportBtnLabel.textContent = oldLabel;
    updateActionButtons();
  }
}




function renderProductTicket(container, idx, title, subtitle, badges = [], onOpen) {
  const card = document.createElement("div");
  card.className = "ticket"; 
  card.innerHTML = `
    <div class="ticketTop">
      <div class="ticketMain">
        <div class="ticketKVs">
          <div class="kv"><span class="k">#</span><span class="v">${idx + 1}</span></div>
          <div class="kv"><span class="k">Produkt:</span><span class="v">${escapeHtml(title || "")}</span></div>
          ${subtitle ? `<div class="kv"><span class="k">Info:</span><span class="v">${escapeHtml(subtitle)}</span></div>` : ``}
        </div>
      </div>
      <div class="badges">
        ${badges.map(b => `<div class="badge">${escapeHtml(b)}</div>`).join("")}
      </div>
    </div>
  `;
  card.addEventListener("click", onOpen);
  container.appendChild(card);
}

function renderExtracted(products) {
  const body = renderHeader("1) Extrahierte Produkte");
  products.forEach((p, i) => {
    const price = p?.pricing?.normal_offer?.price_after || "";
    renderProductTicket(
      body,
      i,
      p?.title,
      price ? `Preis: ${price}` : "",
      [],
      () => openJsonDrawer(`Extracted #${i + 1}`, p)
    );
  });
}

function renderFuzzy(products, fuzzyResults) {
  const body = renderHeader("2) Fuzzy-Suchergebnisse");
  fuzzyResults.forEach((fr, i) => {
    const pTitle = products[i]?.title || fr?.query || `Product ${i + 1}`;
    const matchCount = asArray(fr?.matches).length;
    const topScore = asArray(fr?.matches)[0]?.score;
    renderProductTicket(
      body,
      i,
      pTitle,
      `${matchCount} Treffer` + (topScore != null ? ` • bester Score ${topScore}` : ""),
      matchCount === 0 ? ["KEIN TREFFER"] : [],
      () => openJsonDrawer(`Fuzzy #${i + 1}`, fr)
    );
  });
}

function renderFiltered(products, filtered) {
  const body = renderHeader("3) Gefilterte Fuzzy-Treffer");

  if (Array.isArray(filtered)) {
    filtered.forEach((item, i) => {
      const pTitle = products[i]?.title || item?.query || `Product ${i + 1}`;
      const kept = asArray(item?.matches).length;
      renderProductTicket(
        body,
        i,
        pTitle,
        `${kept} behaltene Kandidaten`,
        kept === 0 ? ["LEER"] : [],
        () => openJsonDrawer(`Filtered #${i + 1}`, item)
      );
    });
    return;
  }

  const blob = document.createElement("div");
  blob.className = "alert";
  blob.innerHTML = `
    <div class="alertTitle">Gefiltert (roh)</div>
    <div class="muted">Konnte nicht als Liste interpretieren; zeige Rohdaten.</div>
    <button class="btn ghost" id="openFilteredRaw" style="margin-top:10px">Rohdaten öffnen</button>
  `;
  blob.querySelector("#openFilteredRaw").addEventListener("click", () => openJsonDrawer("Filtered (raw)", filtered));
  body.appendChild(blob);
}


function renderSelectedCompareDetails(item) {
  const compare = item?.compare || {};
  const product = item?.product || {};
  const mm = String(compare?.mismatch || "").toUpperCase();

  if (!DEV_MODE) {
    infocheckDetailBody.innerHTML = `
      <div class="ticket">
        <div class="ticketHeader">
          <div class="badge">${escapeHtml(mm || "LOW")}</div>
          <div class="ticketTitle">${escapeHtml(product?.title || compare?.title || "Produkt")}</div>
        </div>

        <div class="ticketBody">
          ${compare?.mismatch_reason ? `
            <div class="row">
              <div class="k">Grund</div>
              <div class="v">${escapeHtml(compare.mismatch_reason)}</div>
            </div>` : ""}

          ${compare?.pricing_diff ? `
            <div class="row">
              <div class="k">Preis-Diff</div>
              <div class="v">${escapeHtml(String(compare.pricing_diff))}</div>
            </div>` : ""}

          ${compare?.fields ? `
            <div class="row">
              <div class="k">Felder</div>
              <div class="v">${escapeHtml(JSON.stringify(compare.fields))}</div>
            </div>` : ""}
        </div>
      </div>
    `;
    return;
  }

  infocheckDetailBody.innerHTML = `
    <div class="devBlocks">
      <div class="devBlock">
        <div class="devTitle">Compare</div>
        <pre class="json">${escapeHtml(JSON.stringify(compare, null, 2))}</pre>
      </div>
      <div class="devBlock">
        <div class="devTitle">Produkt (Extraction)</div>
        <pre class="json">${escapeHtml(JSON.stringify(product, null, 2))}</pre>
      </div>
      <div class="devBlock">
        <div class="devTitle">Candidates (BM25)</div>
        <pre class="json">${escapeHtml(JSON.stringify(item?.candidates || [], null, 2))}</pre>
      </div>
      <div class="devBlock">
        <div class="devTitle">Phrase</div>
        <pre class="json">${escapeHtml(String(item?.phrase || ""))}</pre>
      </div>
    </div>
  `;
}


function renderCompareProductsClickable(payload) {
  const per = Array.isArray(payload?.per_product) ? payload.per_product : [];

  const visible = DEV_MODE ? per : per.filter(x => String(x?.compare?.mismatch || "").toUpperCase() !== "NONE");

  if (!visible.length) {
    infocheckMenu.innerHTML = "";
    infocheckDetailBody.innerHTML = `
      <div class="alert">
        <div class="alertTitle">Keine Abweichungen</div>
        <div class="muted">Alle Produkte sind “NONE”.</div>
      </div>
    `;
    return;
  }

  if (selectedCompareProductIdx >= visible.length) selectedCompareProductIdx = 0;


  const list = document.createElement("div");
  list.className = "productCardList";

  visible.forEach((item, idx) => {
    const compare = item?.compare || {};
    const product = item?.product || {};
    const mm = String(compare?.mismatch || "LOW").toUpperCase();


    const cls =
      mm === "HIGH" ? "high" :
        mm === "LOW" ? "low" :
          "none";

    const title = product?.title || compare?.title || `Produkt ${item?.product_index || (idx + 1)}`;
    const variant = product?.variant || "";

    const card = document.createElement("button");
    card.type = "button";
    card.className = `pCard ${cls} ${idx === selectedCompareProductIdx ? "active" : ""}`;
    card.innerHTML = `
      <div class="pCardTitle">${escapeHtml(title)}</div>
      ${variant ? `<div class="pCardSub">${escapeHtml(variant)}</div>` : ""}
      <div class="pCardBadge">${escapeHtml(mm)}</div>
    `;

    card.addEventListener("click", () => {
      selectedCompareProductIdx = idx;
      renderCompareProductsClickable(payload); 
    });

    list.appendChild(card);
  });

  infocheckMenu.innerHTML = "";
  infocheckMenu.appendChild(list);

  const selected = visible[selectedCompareProductIdx];
  renderSelectedCompareDetails(selected);
}


function tryParseJson(x) {
  if (!x) return null;
  if (typeof x === "object") return x;
  if (typeof x !== "string") return x;
  try { return JSON.parse(x); } catch { return x; }
}

function tryParseJsonMaybePython(x) {
  if (!x) return null;
  if (typeof x === "object") return x;
  if (typeof x !== "string") return x;

  const trimmed = x.trim();
  if (trimmed.startsWith("{") || trimmed.startsWith("[")) {
    try { return JSON.parse(trimmed); } catch { }
  }
  return x; 
}

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    closeDrawer();
    pinnedTicket = null;
    clearHighlight();
  }
});



// ---- PDF.js preview state ----
let pdfDoc = null;
let pdfPageNum = 1;
let pdfTotalPages = 0;
let pdfRenderTask = null;

const ctx = pdfCanvas.getContext("2d");

function setPreviewEnabled(enabled) {
  prevPageBtn.disabled = !enabled;
  nextPageBtn.disabled = !enabled;
  pageInput.disabled = !enabled;
  goPageBtn.disabled = !enabled;
}

function resetPreview() {
  if (pdfRenderTask && pdfRenderTask.cancel) {
    try { pdfRenderTask.cancel(); } catch { }
  }
  pdfDoc = null;
  pdfPageNum = 1;
  pdfTotalPages = 0;

  ctx.clearRect(0, 0, pdfCanvas.width, pdfCanvas.height);
  pdfCanvas.width = 0;
  pdfCanvas.height = 0;
  textLayerDiv.innerHTML = "";

  pageNowEl.textContent = "–";
  pageTotalEl.textContent = "–";
  pageInput.value = "";
  setPreviewEnabled(false);
}

function updatePageUI() {
  pageNowEl.textContent = String(pdfPageNum || "–");
  pageTotalEl.textContent = String(pdfTotalPages || "–");

  prevPageBtn.disabled = !pdfDoc || pdfPageNum <= 1;
  nextPageBtn.disabled = !pdfDoc || pdfPageNum >= pdfTotalPages;

  pageInput.min = 1;
  pageInput.max = pdfTotalPages || 1;
}

async function renderPage(pageNum) {
  if (!pdfDoc) return;

  pdfPageNum = Math.min(Math.max(1, pageNum), pdfTotalPages);

  if (pdfRenderTask && pdfRenderTask.cancel) {
    try { pdfRenderTask.cancel(); } catch { }
  }

  const page = await pdfDoc.getPage(pdfPageNum);

  const baseViewport = page.getViewport({ scale: 1 });

  const pad = 12 * 2;
  const availW = pdfViewport.clientWidth - pad;
  const availH = pdfViewport.clientHeight - pad;

  const scale = Math.min(availW / baseViewport.width, availH / baseViewport.height) * 2;

  const viewport = page.getViewport({ scale });

  window.pageViewports = window.pageViewports || new Map();
  window.pageViewports.set(pdfPageNum, viewport);

  pdfCanvas.width = Math.floor(viewport.width);
  pdfCanvas.height = Math.floor(viewport.height);

  pdfPageWrap.style.width = pdfCanvas.width + "px";
  pdfPageWrap.style.height = pdfCanvas.height + "px";
  textLayerDiv.style.width = pdfCanvas.width + "px";
  textLayerDiv.style.height = pdfCanvas.height + "px";
  textLayerDiv.innerHTML = "";

  pdfRenderTask = page.render({ canvasContext: ctx, viewport });
  await pdfRenderTask.promise;

  const textContent = await page.getTextContent();
  pageItems.set(pdfPageNum, textContent.items.map((it, i) => ({ t: it.str || "", idx: i })));

  pageIndex.set(pdfPageNum, buildIndex(textContent));

  const textDivs = [];
  await pdfjsLib.renderTextLayer({
    textContent,
    container: textLayerDiv,
    viewport,
    textDivs
  }).promise;

  pageTextDivs.set(pdfPageNum, textDivs);

  pageBlocks.set(pdfPageNum, computeBlocksFromTextDivs(textDivs));



  updatePageUI();

  syncOutputToPreviewPage();


}

async function loadPdfForPreview(file) {
  resetPreview();
  if (!file) return;

  const buf = await file.arrayBuffer();
  pdfDoc = await pdfjsLib.getDocument({ data: buf }).promise;

  pdfTotalPages = pdfDoc.numPages;
  pdfPageNum = 1;

  setPreviewEnabled(true);
  updatePageUI();
  await renderPage(1);
}

window.addEventListener("resize", () => {
  if (pdfDoc) renderPage(pdfPageNum);
});



prevPageBtn.addEventListener("click", () => {
  if (!pdfDoc) return;
  renderPage(pdfPageNum - 1);
});

nextPageBtn.addEventListener("click", () => {
  if (!pdfDoc) return;
  renderPage(pdfPageNum + 1);
});

function goToPageFromInput() {
  if (!pdfDoc) return;
  const n = Number(pageInput.value);
  if (!Number.isFinite(n)) return;
  renderPage(n);
}

goPageBtn.addEventListener("click", goToPageFromInput);
pageInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") goToPageFromInput();
});



function highlightPdfBboxOnCurrentPage(bbox, pinned = false) {
  if (!bbox || !Array.isArray(bbox) || bbox.length !== 4) return;

  const viewport = window.pageViewports?.get(pdfPageNum);
  if (!viewport) return;

  const r = viewport.convertToViewportRectangle(bbox);

  const x1 = Math.min(r[0], r[2]);
  const y1 = Math.min(r[1], r[3]);
  const x2 = Math.max(r[0], r[2]);
  const y2 = Math.max(r[1], r[3]);

  drawBlockHighlight({ x1, y1, x2, y2 }, pinned ? "pinned" : "hover");
}


function wireDropzone(dropEl, inputEl, onFile, { multiple = false } = {}) {
  dropEl.addEventListener("click", () => inputEl.click());
  dropEl.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") inputEl.click();
  });

  inputEl.addEventListener("change", (e) => {
    const files = Array.from(e.target.files || []);
    onFile(multiple ? files : (files[0] || null));
  });

  dropEl.addEventListener("dragenter", () => dropEl.classList.add("drag"));
  dropEl.addEventListener("dragover", (e) => e.preventDefault());
  dropEl.addEventListener("dragleave", () => dropEl.classList.remove("drag"));
  dropEl.addEventListener("drop", (e) => {
    e.preventDefault();
    dropEl.classList.remove("drag");
    const files = Array.from(e.dataTransfer.files || []);
    onFile(multiple ? files : (files[0] || null));
  });
}

wireDropzone(dropzonePdf, fileInputPdf, setPdf, { multiple: true });
wireDropzone(dropzoneXls, fileInputXls, setExcel);
wireDropzone(dropzoneIndd, fileInputIndd, setIndd);

if (pdfPickerSelect) {
  pdfPickerSelect.addEventListener("change", (e) => {
    const idx = Number((e.target && e.target.value) || 0);
    if (!Number.isFinite(idx) || idx < 0 || idx >= currentPdfs.length) return;
    currentPdf = currentPdfs[idx];
    loadPdfForPreview(currentPdf).catch(err => {
      showError("PDF-Vorschau fehlgeschlagen: " + (err?.message || err));
      resetPreview();
    });
  });
}

removeBtnPdf.addEventListener("click", (e) => {
  e.stopPropagation();
  fileInputPdf.value = "";
  setPdf(null);
});

removeBtnXls.addEventListener("click", (e) => {
  e.stopPropagation();
  fileInputXls.value = "";
  setExcel(null);
});

removeBtnIndd.addEventListener("click", (e) => {
  e.stopPropagation();
  fileInputIndd.value = "";
  setIndd(null);
});

// ---- paging state ----
let metaText = "";                 
let pagesTotal = 0;
let currentPageIndex = 0;          

const pageText = new Map();        
const pageStats = new Map();       
const pageIssues = new Map();      

const competitionExtractionPages = new Map(); 
const competitionResults = new Map();         

function competitionValueLines(compareObj) {
  if (!compareObj || typeof compareObj !== "object") return [];
  const order = [
    ["quantity", "Menge"],
    ["price_regular", "Regulaerer Preis"],
    ["price_offer", "Angebotspreis"],
    ["price_special", "Spezialpreis"],
    ["unit_price_regular", "Grundpreis regulaer"],
    ["unit_price_offer", "Grundpreis Angebot"],
    ["unit_price_special", "Grundpreis Spezial"],
    ["promo_type", "Promo Typ"],
    ["promo_details", "Promo Details"],
    ["overall", "Gesamtfazit"],
  ];
  const rows = [];
  for (const [key, label] of order) {
    const value = compareObj[key];
    const status = compareObj[`${key}_status`];
    if ((value == null || value === "") && (status == null || status === "")) continue;
    rows.push({
      label,
      status: status || "",
      value: value || "",
    });
  }
  return rows;
}

function renderCompetitionCategory(payload, categoryLabel) {
  ticketsWrap.innerHTML = "";

  if (!payload || payload.error) {
    const box = document.createElement("div");
    box.className = "alert";
    box.innerHTML = `
      <div class="alertTitle">Kategorie ${escapeHtml(categoryLabel || "unknown")}</div>
      <div class="muted" style="white-space:pre-wrap">${escapeHtml(payload?.error || payload?.raw || "(leer)")}</div>
    `;
    ticketsWrap.appendChild(box);
    showTickets();
    return;
  }

  const match = payload.match;
  const groups = Array.isArray(match?.match_groups) ? match.match_groups : [];
  const unmatched = Array.isArray(match?.unmatched_product_ids) ? match.unmatched_product_ids : [];

  if (!groups.length) {
    const box = document.createElement("div");
    box.className = "alert";
    box.innerHTML = `
      <div class="alertTitle">Kategorie ${escapeHtml(categoryLabel || "unknown")}</div>
      <div class="muted" style="white-space:pre-wrap">${escapeHtml(payload?.raw || JSON.stringify(match || {}, null, 2) || "(leer)")}</div>
    `;
    ticketsWrap.appendChild(box);
    showTickets();
    return;
  }

  for (const group of groups) {
    const card = document.createElement("div");
    card.className = "ticket";

    const matchedProducts = Array.isArray(group?.matched_products) ? group.matched_products : [];
    const compareRows = competitionValueLines(group?.compare);

    const matchedHtml = matchedProducts.length
      ? matchedProducts.map((item) => `
          <div class="kv">
            <span class="k">Produkt</span>
            <span class="v">${escapeHtml(item?.product_id || "-")}</span>
          </div>
          <div class="kv">
            <span class="k">Dokument</span>
            <span class="v">${escapeHtml(item?.document_id || "-")}</span>
          </div>
        `).join("")
      : `<div class="kv"><span class="k">Matched Products</span><span class="v">Keine</span></div>`;

    const compareHtml = compareRows.length
      ? compareRows.map((row) => `
          <div class="kv">
            <span class="k">${escapeHtml(row.label)}${row.status ? ` (${escapeHtml(row.status)})` : ""}</span>
            <span class="v">${escapeHtml(row.value)}</span>
          </div>
        `).join("")
      : `<div class="kv"><span class="k">Compare</span><span class="v">Keine Details</span></div>`;

    card.innerHTML = `
      <div class="ticketTop">
        <div class="ticketMain">
          <div class="alertTitle">${escapeHtml(group?.match_id || "match")}</div>
          <div class="muted">${escapeHtml(group?.reason || "Kein Grund angegeben")}</div>
        </div>
        <div class="badges">
          <span class="badge">${escapeHtml(group?.match_level || "unknown")}</span>
          <span class="badge">Confidence ${escapeHtml(String(group?.confidence ?? "-"))}</span>
        </div>
      </div>
      <div class="ticketDetails" style="display:grid">
        <div class="ticketKVs">
          <div class="kv">
            <span class="k">Kategorie</span>
            <span class="v">${escapeHtml(match?.category_path || categoryLabel || "unknown")}</span>
          </div>
          ${matchedHtml}
          ${compareHtml}
        </div>
      </div>
    `;
    ticketsWrap.appendChild(card);
  }

  if (unmatched.length) {
    const box = document.createElement("div");
    box.className = "alert";
    box.innerHTML = `
      <div class="alertTitle">Unmatched Products</div>
      <div class="muted" style="white-space:pre-wrap">${escapeHtml(unmatched.join("\n"))}</div>
    `;
    ticketsWrap.appendChild(box);
  }

  showTickets();
}

function renderCompetitionOverview() {
  ticketsWrap.innerHTML = "";

  const overview = document.createElement("div");
  overview.className = "alert";
  overview.innerHTML = `
    <div class="alertTitle">Wettbewerbsanalyse</div>
    <div class="muted" style="white-space:pre-wrap">${escapeHtml(metaText || "")}</div>
  `;
  ticketsWrap.appendChild(overview);

  const pageKeys = Array.from(pageText.keys())
    .filter((idx) => idx < 10000)
    .sort((a, b) => a - b);

  if (pageKeys.length) {
    const box = document.createElement("div");
    box.className = "alert";
    box.innerHTML = `<div class="alertTitle">Extrahierte Produkte</div>`;

    for (const p of pageKeys) {
      const btn = document.createElement("div");
      btn.className = "ticket";
      btn.innerHTML = `
        <div class="ticketTop">
          <div class="ticketMain">
            <div class="alertTitle">Seite ${p}</div>
            <div class="muted">Extrahierte Produkte und Rohoutput der Seite anzeigen</div>
          </div>
        </div>
      `;
      btn.addEventListener("click", () => {
        currentPageIndex = p;
        renderTabsAndContent();
      });
      box.appendChild(btn);
    }
    ticketsWrap.appendChild(box);
  }

  if (competitionTabOrder.length) {
    const box = document.createElement("div");
    box.className = "alert";
    box.innerHTML = `<div class="alertTitle">Vergleichs Ergebnis</div>`;

    for (const idx of competitionTabOrder) {
      const label = competitionTabLabels.get(idx) || "unknown";
      const payload = competitionResults.get(idx);
      const groups = Array.isArray(payload?.match?.match_groups) ? payload.match.match_groups.length : 0;
      const btn = document.createElement("div");
      btn.className = "ticket";
      btn.innerHTML = `
        <div class="ticketTop">
          <div class="ticketMain">
            <div class="alertTitle">Kategorie ${escapeHtml(label)}</div>
            <div class="muted">${escapeHtml(groups ? `${groups} Match-Gruppen` : "Compare-Output anzeigen")}</div>
          </div>
        </div>
      `;
      btn.addEventListener("click", () => {
        currentPageIndex = idx;
        renderTabsAndContent();
      });
      box.appendChild(btn);
    }
    ticketsWrap.appendChild(box);
  }

  showTickets();
}


function getCurrentCompetitionExtractionPayload() {
  if (currentMode !== "wettbewerbsanalyse") return null;
  if (!currentPdf || !currentPdfs.length) return null;

  const currentDocIndex = currentPdfs.findIndex((f) => f === currentPdf) + 1;
  if (currentDocIndex <= 0) return null;

  const currentDocPage = pdfPageNum;

  for (const payload of competitionExtractionPages.values()) {
    if (
      Number(payload?.document_index) === Number(currentDocIndex) &&
      Number(payload?.doc_page) === Number(currentDocPage)
    ) {
      return payload;
    }
  }

  return null;
}




function renderCompetitionExtractionSection() {
  const payload = getCurrentCompetitionExtractionPayload();

  const wrap = document.createElement("div");
  wrap.className = "alert";

  const currentDocIndex = currentPdfs.findIndex((f) => f === currentPdf) + 1;
  const currentDocPage = pdfPageNum;

  if (!payload) {
    wrap.innerHTML = `
      <div class="alertTitle">Extraktion – PDF ${escapeHtml(String(currentDocIndex))}, Seite ${escapeHtml(String(currentDocPage))}</div>
      <div class="muted">Für diese sichtbare PDF-Seite liegt noch kein Extraktions-Ergebnis vor.</div>
    `;
    return wrap;
  }

  const parsed = payload?.result || {};
  const products = Array.isArray(parsed?.products) ? parsed.products : [];
  const documentId = payload?.document_id || "-";
  const docPage = payload?.doc_page || "-";
  const runPage = payload?.run_page || "-";

  wrap.innerHTML = `
    <div class="alertTitle">Extraktion – PDF ${escapeHtml(String(currentDocIndex))}, Seite ${escapeHtml(String(currentDocPage))}</div>
    <div class="ticketKVs" style="margin-top:10px">
      <div class="kv"><span class="k">document_id:</span><span class="v">${escapeHtml(String(documentId))}</span></div>
      <div class="kv"><span class="k">doc_page:</span><span class="v">${escapeHtml(String(docPage))}</span></div>
      <div class="kv"><span class="k">run_page:</span><span class="v">${escapeHtml(String(runPage))}</span></div>
      <div class="kv"><span class="k">Produkte:</span><span class="v">${escapeHtml(String(products.length))}</span></div>
    </div>
  `;

  const btn = document.createElement("button");
  btn.className = "btn ghost";
  btn.type = "button";
  btn.style.marginTop = "12px";
  btn.textContent = "Extraction Output öffnen";
  btn.addEventListener("click", () => {
    openJsonDrawer(`Wettbewerb Extraction • PDF ${currentDocIndex} • Seite ${currentDocPage}`, payload);
  });

  wrap.appendChild(btn);

  if (products.length) {
  const list = document.createElement("div");
  list.style.display = "grid";
  list.style.gap = "10px";
  list.style.marginTop = "14px";

  products.forEach((prod, idx) => {
    const title =
      prod?.product_name_raw ||
      prod?.product_name_norm ||
      prod?.brand_raw ||
      prod?.brand_norm ||
      "—";

    const category = prod?.category_path || "—";
    const price =
      prod?.price_offer ??
      prod?.price_regular ??
      prod?.price_member ??
      "—";

    const card = document.createElement("div");
    card.className = "ticket";

    card.innerHTML = `
      <div class="ticketTop extractionToggle" style="cursor:pointer;">
        <div class="ticketMain">
          <div class="ticketKVs">
            <div class="kv"><span class="k">#</span><span class="v">${idx + 1}</span></div>
            <div class="kv"><span class="k">Produkt:</span><span class="v">${escapeHtml(title)}</span></div>
            <div class="kv"><span class="k">Kategorie:</span><span class="v">${escapeHtml(category)}</span></div>
            <div class="kv"><span class="k">Preis:</span><span class="v">${escapeHtml(String(price))}</span></div>
          </div>
        </div>
        <div class="badges">
          <div class="badge">Aufklappen</div>
        </div>
      </div>

      <div class="ticketDetails extractionDetails" style="display:none;">
        <div class="ticketKVs">
          <div class="kv"><span class="k">Brand:</span><span class="v">${escapeHtml(prod?.brand_raw || prod?.brand_norm || "—")}</span></div>
          <div class="kv"><span class="k">Produktname:</span><span class="v">${escapeHtml(prod?.product_name_raw || prod?.product_name_norm || "—")}</span></div>
          <div class="kv"><span class="k">Größe:</span><span class="v">${escapeHtml(prod?.size_raw || prod?.size_norm || "—")}</span></div>
          <div class="kv"><span class="k">Menge:</span><span class="v">${escapeHtml(prod?.count_raw || prod?.count_norm || "—")}</span></div>
          <div class="kv"><span class="k">Regulärer Preis:</span><span class="v">${escapeHtml(String(prod?.price_regular ?? "—"))}</span></div>
          <div class="kv"><span class="k">Angebotspreis:</span><span class="v">${escapeHtml(String(prod?.price_offer ?? "—"))}</span></div>
          <div class="kv"><span class="k">Sonderpreis:</span><span class="v">${escapeHtml(String(prod?.price_member ?? "—"))}</span></div>
        </div>

        <div class="ticketActions" style="margin-top:10px;">
          <button class="btn ghost btnExtractionRaw" type="button">Rohdaten</button>
        </div>
      </div>
    `;

    const toggle = card.querySelector(".extractionToggle");
    const details = card.querySelector(".extractionDetails");
    const badge = card.querySelector(".badge");
    const rawBtn = card.querySelector(".btnExtractionRaw");

    if (toggle && details) {
      toggle.addEventListener("click", () => {
        const isOpen = details.style.display !== "none";
        details.style.display = isOpen ? "none" : "block";
        if (badge) badge.textContent = isOpen ? "Aufklappen" : "Zuklappen";
      });
    }

    if (rawBtn) {
      rawBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        openJsonDrawer(`Extrahiertes Produkt #${idx + 1} • PDF ${currentDocIndex} • Seite ${currentDocPage}`, prod);
      });
    }

    list.appendChild(card);
  });

  wrap.appendChild(list);
}

  return wrap;
}



function compareFieldLabelDe(key) {
  const labels = {
    quantity: "Menge",
    price_regular: "Regulärer Preis",
    price_offer: "Angebotspreis",
    price_special: "Sonderpreis",
    unit_price_regular: "Grundpreis regulär",
    unit_price_offer: "Grundpreis Angebot",
    unit_price_special: "Grundpreis Sonderpreis",
    promo_type: "Aktionstyp",
    promo_details: "Aktionsdetails",
    overall: "Gesamtfazit",
  };
  return labels[key] || key;
}

function compareStatusLabelDe(status) {
  const s = String(status || "").trim().toLowerCase();
  const labels = {
    same: "Gleich",
    different: "Unterschiedlich",
    partial: "Teilweise",
    missing: "Fehlend",
  };
  return labels[s] || (status || "—");
}

function compareStatusClass(status) {
  const s = String(status || "").trim().toLowerCase();
  if (s === "same") return "cmp-same";
  if (s === "different") return "cmp-different";
  if (s === "partial") return "cmp-partial";
  if (s === "missing") return "cmp-missing";
  return "cmp-neutral";
}

function getCompareRows(compareObj) {
  if (!compareObj || typeof compareObj !== "object") return [];

  const keys = [
    "quantity",
    "price_regular",
    "price_offer",
    "price_special",
    "unit_price_regular",
    "unit_price_offer",
    "unit_price_special",
    "promo_type",
    "promo_details",
    "overall",
  ];

  const rows = [];
  for (const key of keys) {
    const value = compareObj[key];
    const status = compareObj[`${key}_status`] || "";
    if ((value == null || value === "") && key !== "overall") continue;

    rows.push({
      key,
      label: compareFieldLabelDe(key),
      value: value || "",
      status,
      statusLabel: compareStatusLabelDe(status),
      statusClass: compareStatusClass(status),
    });
  }

  return rows;
}



function renderCompetitionCompareSection() {
  const wrap = document.createElement("div");
  wrap.className = "alert";
  wrap.style.marginTop = "14px";

  const categoryEntries = Array.from(competitionResults.entries());

  const visibleEntries = categoryEntries.filter(([_, payload]) => {
    return !!payload?.match || !!payload?.error;
  });

  wrap.innerHTML = `
    <div class="alertTitle">Vergleichsergebnisse</div>
    <div class="muted" style="margin-top:6px">
      ${visibleEntries.length ? "Fertige Kategorien aus dem Vergleich." : "Noch keine fertigen Vergleichsergebnisse vorhanden."}
    </div>
  `;

  if (!visibleEntries.length) return wrap;

  const list = document.createElement("div");
  list.style.display = "grid";
  list.style.gap = "12px";
  list.style.marginTop = "14px";

  for (const [categoryPath, payload] of visibleEntries) {
    const hasError = !!payload?.error;
    const match = payload?.match || {};
    const groups = Array.isArray(match?.match_groups) ? match.match_groups : [];
    const unmatched = Array.isArray(match?.unmatched_product_ids) ? match.unmatched_product_ids : [];

    const categoryBox = document.createElement("div");
    categoryBox.className = "alert";
    categoryBox.innerHTML = `
      <div class="alertTitle">Kategorie: ${escapeHtml(categoryPath)}</div>
      <div class="ticketKVs" style="margin-top:10px">
        <div class="kv"><span class="k">Status:</span><span class="v">${hasError ? "Fehler" : "Fertig"}</span></div>
        <div class="kv"><span class="k">Match-Gruppen:</span><span class="v">${escapeHtml(String(groups.length))}</span></div>
        <div class="kv"><span class="k">Unmatched:</span><span class="v">${escapeHtml(String(unmatched.length))}</span></div>
      </div>
    `;

    const rawBtn = document.createElement("button");
    rawBtn.className = "btn ghost";
    rawBtn.type = "button";
    rawBtn.style.marginTop = "10px";
    rawBtn.textContent = "Rohdaten öffnen";
    rawBtn.addEventListener("click", () => {
      openJsonDrawer(`Compare • ${categoryPath}`, payload);
    });
    categoryBox.appendChild(rawBtn);

    list.appendChild(categoryBox);

    if (hasError) {
      const errBox = document.createElement("div");
      errBox.className = "ticket";
      errBox.innerHTML = `
        <div class="ticketTop">
          <div class="ticketMain">
            <div class="ticketKVs">
              <div class="kv"><span class="k">Fehler:</span><span class="v">${escapeHtml(String(payload.error || "unknown"))}</span></div>
            </div>
          </div>
          <div class="badges">
            <div class="badge">ERROR</div>
          </div>
        </div>
      `;
      list.appendChild(errBox);
      continue;
    }

    if (!groups.length) {
      const emptyBox = document.createElement("div");
      emptyBox.className = "ticket";
      emptyBox.innerHTML = `
        <div class="ticketTop">
          <div class="ticketMain">
            <div class="ticketKVs">
              <div class="kv"><span class="k">Info:</span><span class="v">Keine Match-Gruppen vorhanden.</span></div>
            </div>
          </div>
        </div>
      `;
      list.appendChild(emptyBox);
      continue;
    }

    for (const group of groups) {
      const rows = getCompareRows(group?.compare);
      const matchedProducts = Array.isArray(group?.matched_products) ? group.matched_products : [];

      const matchedHtml = matchedProducts.length
        ? matchedProducts.map((item, idx) => `
            <div class="kv">
              <span class="k">Produkt ${idx + 1}</span>
              <span class="v">${escapeHtml(item?.product_id || "-")}<br><small>${escapeHtml(item?.document_id || "-")}</small></span>
            </div>
          `).join("")
        : `<div class="kv"><span class="k">Produkte</span><span class="v">Keine</span></div>`;

      const rowsHtml = rows.length
        ? rows.map((row, idx) => `
            <div class="cmpField ${row.statusClass}">
              <button class="cmpFieldHead" type="button" data-cmp-toggle="${idx}">
                <div class="cmpFieldHeadLeft">
                  <div class="cmpFieldTitle">${escapeHtml(row.label)}</div>
                  ${row.status ? `<div class="cmpStatusPill ${row.statusClass}">${escapeHtml(row.statusLabel)}</div>` : ``}
                </div>
                <div class="cmpChevron">▾</div>
              </button>

              <div class="cmpFieldBody" data-cmp-body="${idx}">
                <div class="cmpFieldText">${escapeHtml(String(row.value || "—"))}</div>
              </div>
            </div>
          `).join("")
        : `
          <div class="cmpField cmp-neutral">
            <div class="cmpFieldBody" style="display:block">
              <div class="cmpFieldText">Keine Compare-Details vorhanden.</div>
            </div>
          </div>
        `;

      const card = document.createElement("div");
      card.className = "ticket";
      card.innerHTML = `
        <div class="ticketTop">
          <div class="ticketMain">
            <div class="alertTitle">${escapeHtml(group?.match_id || "match")}</div>
            <div class="muted">${escapeHtml(group?.reason || "Kein Grund angegeben")}</div>
          </div>
          <div class="badges">
            <div class="badge">${escapeHtml(group?.match_level || "unknown")}</div>
            <div class="badge">Conf. ${escapeHtml(String(group?.confidence ?? "-"))}</div>
          </div>
        </div>

        <div class="ticketDetails" style="display:grid; gap:12px;">
          <div class="ticketKVs">
            <div class="kv"><span class="k">Kategorie</span><span class="v">${escapeHtml(match?.category_path || categoryPath)}</span></div>
            ${matchedHtml}
          </div>

          <div class="cmpFieldsWrap">
            ${rowsHtml}
          </div>

          <div class="ticketActions">
            <button class="btn ghost btnCompareRaw" type="button">Rohdaten</button>
          </div>
        </div>
      `;

      const rawMatchBtn = card.querySelector(".btnCompareRaw");
      if (rawMatchBtn) {
        rawMatchBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          openJsonDrawer(`Match • ${group?.match_id || "match"} • ${categoryPath}`, group);
        });
      }

      const toggleBtns = card.querySelectorAll("[data-cmp-toggle]");
      toggleBtns.forEach((btn) => {
        btn.addEventListener("click", (e) => {
          e.stopPropagation();
          const idx = btn.getAttribute("data-cmp-toggle");
          const body = card.querySelector(`[data-cmp-body="${idx}"]`);
          const chevron = btn.querySelector(".cmpChevron");
          if (!body) return;

          const isOpen = body.style.display !== "none";
          body.style.display = isOpen ? "none" : "block";
          if (chevron) chevron.textContent = isOpen ? "▸" : "▾";
        });
      });

      list.appendChild(card);
    }

    if (unmatched.length) {
      const unmatchedBox = document.createElement("div");
      unmatchedBox.className = "ticket";
      unmatchedBox.innerHTML = `
        <div class="ticketTop">
          <div class="ticketMain">
            <div class="alertTitle">Nicht zugeordnete Produkte</div>
            <div class="muted">${escapeHtml(String(unmatched.length))} Produkte ohne Match</div>
          </div>
        </div>
        <div class="ticketActions" style="margin-top:10px;">
          <button class="btn ghost btnUnmatchedRaw" type="button">Rohdaten</button>
        </div>
      `;
      const unmatchedBtn = unmatchedBox.querySelector(".btnUnmatchedRaw");
      if (unmatchedBtn) {
        unmatchedBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          openJsonDrawer(`Unmatched • ${categoryPath}`, unmatched);
        });
      }
      list.appendChild(unmatchedBox);
    }
  }

  wrap.appendChild(list);
  return wrap;
}

function renderCompetitionView() {
  ticketsWrap.innerHTML = "";

  if (currentPageIndex === 0) {
    const overview = document.createElement("div");
    overview.className = "alert";
    overview.innerHTML = `
      <div class="alertTitle">Wettbewerbsanalyse – Überblick</div>
      <div class="muted" style="white-space:pre-wrap">${escapeHtml(metaText || "")}</div>
    `;
    ticketsWrap.appendChild(overview);
    ticketsWrap.appendChild(renderCompetitionCompareSection());
    showTickets();
    return;
  }

  ticketsWrap.appendChild(renderCompetitionExtractionSection());
  ticketsWrap.appendChild(renderCompetitionCompareSection());
  showTickets();
}





function renderTabsAndContent() {
  const activeKeys = (() => {
    if (currentMode === "infocheck") return Array.from(pageInfo.keys());
    if (currentMode === "plausi") return Array.from(pageIssues.keys());
    if (currentMode === "wettbewerbsanalyse") {
  return Array.from(competitionExtractionPages.keys());
}
    return Array.from(pageText.keys()); 
  })();

  const haveAnyPage = (pagesTotal > 0) || (activeKeys.length > 0);
  if (!haveAnyPage) {
    pageTabs.style.display = "none";
    return;
  }

  pageTabs.style.display = "block";
  pageTabs.className = "tabs";

  // ---- Build tabs ----
  const tabs = [{ label: "Übersicht", idx: 0 }];

  if (currentMode === "wettbewerbsanalyse") {
  const maxPage =
    pagesTotal ||
    (Array.from(competitionExtractionPages.keys()).length
      ? Math.max(...Array.from(competitionExtractionPages.keys()))
      : 0);

  for (let p = 1; p <= maxPage; p++) {
    const payload = competitionExtractionPages.get(p);
    const products = Array.isArray(payload?.result?.products) ? payload.result.products.length : null;

    tabs.push({
      label: `Seite ${p}`,
      idx: p,
      sub: products != null ? `${products} Produkte` : null
    });
  }
} else {
    const maxPage =
      pagesTotal ||
      (activeKeys.length ? Math.max(...activeKeys) : 0);

    for (let p = 1; p <= maxPage; p++) {
      const stat = pageStats.get(p);
      const chars = stat?.text_chars ?? null;
      tabs.push({
        label: `Seite ${p}`,
        idx: p,
        sub: chars != null ? `${chars} Zeichen` : null
      });
    }
  }

  pageTabs.innerHTML = "";
  for (const t of tabs) {
    const btn = document.createElement("div");
    btn.className = "tab" + (t.idx === currentPageIndex ? " active" : "");
    btn.innerHTML = t.sub ? `${t.label} <small>• ${t.sub}</small>` : t.label;
    btn.addEventListener("click", () => {
      currentPageIndex = t.idx;
      renderTabsAndContent();
    });
    pageTabs.appendChild(btn);
  }

  // ---- Overview ----
  if (currentPageIndex === 0) {
  if (currentMode === "wettbewerbsanalyse") {
    renderCompetitionView();
    return;
  }
    ticketsWrap.innerHTML = "";
    const box = document.createElement("div");
    box.className = "alert";
    box.innerHTML = `
      <div class="alertTitle">Überblick</div>
      <div class="muted" style="white-space:pre-wrap">${escapeHtml((currentMode === "infocheck" ? infoMetaText : metaText) || "")}</div>
    `;
    ticketsWrap.appendChild(box);
    showTickets();
    return;
  }

  const p = currentPageIndex;

  // ---- Infocheck page render ----
  if (currentMode === "infocheck") {
    const payload = pageInfo.get(p);

    showInfoDetail(`Abgleich Werbeliste – Seite ${p}`);

    if (!payload) {
      infocheckDetailBody.innerHTML = `
        <div class="alert">
          <div class="alertTitle">Warte auf Ergebnis…</div>
          <div class="muted">(Kein Ergebnis bis jetzt erhalten.)</div>
        </div>
      `;
      return;
    }


    renderInfoCheck(payload); 
    return;
  }

  if (currentMode === "wettbewerbsanalyse") {
  renderCompetitionView();
  return;
}

  const payload = pageIssues.get(p);
  if (payload) {
    renderIssueTickets(payload.issues, payload.metaNote);
  } else {
    ticketsWrap.innerHTML = "";
    const box = document.createElement("div");
    box.className = "alert";
    box.innerHTML = `
      <div class="alertTitle">Warte auf Ergebnis…</div>
      <div class="muted">(Kein Ergebnis bis jetzt erhalten.)</div>
    `;
    ticketsWrap.appendChild(box);
    showTickets();
  }
}

function drawBlockHighlight(rect, mode) {
  clearHighlight();

  const box = document.createElement("div");
  box.className = "hlBox " + (mode || "");
  box.style.left = rect.x1 + "px";
  box.style.top = rect.y1 + "px";
  box.style.width = (rect.x2 - rect.x1) + "px";
  box.style.height = (rect.y2 - rect.y1) + "px";
  hlLayer.appendChild(box);

  box.classList.remove("pop");
  void box.offsetWidth;
  box.classList.add("pop");

  const targetY = Math.max(0, rect.y1 - 80);
  pdfViewport.scrollTo({ top: targetY, behavior: "smooth" });
}


function highlightTicketForCurrentPage(ticket, pinned = false) {
  if (!pdfDoc) return;

  const bb = ticket?.bbox;
  if (Array.isArray(bb) && bb.length === 4) {
    highlightPdfBboxOnCurrentPage(bb, pinned);
    return;
  }

  const p = pdfPageNum;
  const items = pageItems.get(p);
  const textDivs = pageTextDivs.get(p);

  const found = String(ticket.Found || "").trim();
  if (found && items && textDivs && window.fuzzysort) {
    const res = fuzzysort.go(found, items, {
      key: "t",
      limit: 1,
      threshold: -1500,
    });

    if (res && res.length) {
      const hitIdx = res[0].obj.idx;
      const d = textDivs[hitIdx];
      if (d) {
        clearHighlight();

        const wrap = pdfPageWrap.getBoundingClientRect();
        const r = d.getBoundingClientRect();

        const pad = 3;
        const rect = {
          x1: (r.left - wrap.left) - pad,
          y1: (r.top - wrap.top) - pad,
          x2: (r.right - wrap.left) + pad,
          y2: (r.bottom - wrap.top) + pad,
        };

        drawBlockHighlight(rect, pinned ? "pinned" : "hover");
        return;
      }
    }
  }

  const idx = pageIndex.get(p);
  const blocks = pageBlocks.get(p);
  if (!idx || !blocks) return;

  const location = String(ticket.Location || "").trim();

  let match = findBestMatch(idx.fullText, location);
  if (!match && found) match = findBestMatch(idx.fullText, found);
  if (!match) { clearHighlight(); return; }

  const hitItems = matchToItemIndices(idx.charMap, match);
  if (!hitItems.length) { clearHighlight(); return; }

  const minI = Math.min(...hitItems);
  const maxI = Math.max(...hitItems);

  let best = null;
  let bestScore = -1;

  for (const b of blocks) {
    const overlap = Math.max(0, Math.min(b.endIdx, maxI) - Math.max(b.startIdx, minI) + 1);
    const span = (maxI - minI + 1);
    const score = overlap / span;
    if (score > bestScore) { bestScore = score; best = b; }
  }

  if (!best) { clearHighlight(); return; }
  drawBlockHighlight(best.rect, pinned ? "pinned" : "hover");
}

function showTickets() {
  ticketsWrap.style.display = "grid";
  emptyBox.style.display = "none";
  clearBtn.disabled = false;
}
function showEmpty() {
  ticketsWrap.style.display = "none";
  ticketsWrap.innerHTML = "";
  emptyBox.style.display = "block";
  clearBtn.disabled = true;
}

function normalizeType(t) {
  const s = String(t || "").trim().toLowerCase();
  if (s.includes("spell")) return "spelling";
  if (s.includes("gram")) return "grammar";
  if (s.includes("intern")) return "intern_rule_violation";
  if (s.includes("format")) return "formatting";
  return s || "unknown";
}

function openDrawer(title, content) {
  drawerTitle.textContent = title || "Details";
  drawerBody.textContent = content || "";
  drawer.classList.add("open");
  drawerBackdrop.style.display = "block";
  drawer.setAttribute("aria-hidden", "false");
}
function closeDrawer() {
  drawer.classList.remove("open");
  drawerBackdrop.style.display = "none";
  drawer.setAttribute("aria-hidden", "true");
}
drawerCloseBtn.addEventListener("click", closeDrawer);
drawerBackdrop.addEventListener("click", closeDrawer);
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeDrawer(); });

function safeParseIssues(rawText) {
  if (!rawText || !rawText.trim()) return { issues: [], meta: "empty" };

  if (rawText.trim() === "Keine Korrekturen gefunden.") {
    return { issues: [], meta: "Keine Korrekturen gefunden." };
  }

  try {
    const obj = JSON.parse(rawText);
    const list = obj.Issues_list || obj.issues_list || obj.issues || [];
    if (!Array.isArray(list)) return { issues: [], meta: "invalid_issues_list" };
    return { issues: list, meta: null };
  } catch {
    return { issues: [], meta: "non_json" };
  }
}

function renderIssueTickets(issues, metaNote) {
  ticketsWrap.innerHTML = "";

  let renderedCount = 0;



  if (!issues || issues.length === 0) {
    const box = document.createElement("div");
    box.className = "alert";
    box.innerHTML = `
      <div class="alertTitle">Keine Issues</div>
      <div class="muted">${metaNote ? metaNote : "Keine Korrekturen gefunden."}</div>
     `;
    ticketsWrap.appendChild(box);
    showTickets();
    return;
  }

  for (let i = 0; i < issues.length; i++) {
    const it = issues[i] || {};

    const severity = String(it.Severity ?? it.severity ?? "").trim();
    const typeRaw = String(it.Type ?? it.type ?? "").trim();



    if (typeRaw.toLowerCase() === "font") {
      renderedCount++;

      const found = String(it.Found ?? it.found ?? "").trim();
      const viols = Array.isArray(it.violations) ? it.violations : [];
      const first = viols[0] || {};
      const firstText = String(first.text || "").trim();
      const firstBbox = first.bbox;
      const firstPage = Number(first.page || pdfPageNum || 1);

      const moreCount = Math.max(0, viols.length - 1);

      const card = document.createElement("div");
      card.className = "ticket type-formatting";

      card.innerHTML = `
       <div class="ticketTop">
         <div class="ticketMain">
           <div class="ticketKVs">
             <div class="kv"><span class="k">Font:</span><span class="v">${escapeHtml(found || "Non-approved font")}</span></div>
             <div class="kv"><span class="k">Beispiel:</span>
               <span class="v" data-font-example>${escapeHtml(firstText || "—")}</span>
             </div>
           </div>
         </div>

         <div class="badges">
           <div class="badge">FONT</div>
           ${moreCount ? `<div class="badge">+${moreCount}</div>` : ``}
         </div>
       </div>

       <div class="ticketDetails">
         <div class="kv"><span class="k">Seite:</span>
           <span class="v" data-font-page>${escapeHtml(String(firstPage))}</span>
         </div>

      ${Array.isArray(firstBbox) && firstBbox.length === 4 ? `
        <div class="kv"><span class="k">BBox:</span>
          <span class="v" data-font-bbox>${escapeHtml(JSON.stringify(firstBbox))}</span>
        </div>
      ` : ``}

      <div class="ticketActions">
        <button class="btn ghost btnFontAll" type="button">Alle Treffer</button>
        ${viols.length > 1 ? `<button class="btn ghost btnFontNext" type="button">Nächster</button>` : ``}
        ${viols.length > 1 ? `<div class="badge" data-font-count>1/${viols.length}</div>` : ``}
      </div>
        </div>
      `;

      const btnAll = card.querySelector(".btnFontAll");
      if (btnAll) {
        btnAll.addEventListener("click", (e) => {
          e.stopPropagation();
          openDrawer("Font violations", JSON.stringify(it, null, 2));
        });
      }

      let fontIdx = 0;

      const exampleEl = card.querySelector("[data-font-example]");
      const pageEl = card.querySelector("[data-font-page]");
      const bboxEl = card.querySelector("[data-font-bbox]");
      const countEl = card.querySelector("[data-font-count]");

      async function showFontViolation(idx) {
        if (!viols.length) return;

        fontIdx = (idx + viols.length) % viols.length;
        const v = viols[fontIdx] || {};

        const txt = String(v.text || "").trim() || "—";
        const p = Number(v.page || pdfPageNum || 1);
        const bb = v.bbox;

        if (p !== pdfPageNum) await renderPage(p);
        highlightPdfBboxOnCurrentPage(bb, true);

        if (exampleEl) exampleEl.textContent = txt;
        if (pageEl) pageEl.textContent = String(p);
        if (bboxEl) bboxEl.textContent = (Array.isArray(bb) ? JSON.stringify(bb) : "—");
        if (countEl) countEl.textContent = `${fontIdx + 1}/${viols.length}`;
      }

      card.addEventListener("mouseenter", () => {
        if (pinnedTicket) return;
        const v = viols[fontIdx] || first;
        const bb = v.bbox || firstBbox;
        const p = Number(v.page || firstPage);
        if (p !== pdfPageNum) return;
        highlightPdfBboxOnCurrentPage(bb, false);
      });

      card.addEventListener("mouseleave", () => {
        if (pinnedTicket) return;
        clearHighlight();
      });

      card.addEventListener("click", async () => {
        pinnedTicket = it;
        card.classList.toggle("open");
        await showFontViolation(fontIdx);
      });

      const btnNext = card.querySelector(".btnFontNext");
      if (btnNext) {
        btnNext.addEventListener("click", async (e) => {
          e.stopPropagation();
          await showFontViolation(fontIdx + 1);
        });
      }

      ticketsWrap.appendChild(card);
      continue;
    }




    const type = normalizeType(typeRaw);

    const found = String(it.Found ?? it.found ?? "").trim();
    const sugg = String(it.Suggestion ?? it.suggestion ?? "").trim();
    const loc = String(it.Location ?? it.location ?? "").trim();

    const thinking = String(it.thinking ?? it.Thinking ?? "").trim();
    const reason = String(it.Reason ?? it.reason ?? "").trim();



    renderedCount++;


    const card = document.createElement("div");
    card.className = `ticket type-${type}`;

    card.addEventListener("mouseenter", () => {
      if (pinnedTicket) return;
      highlightTicketForCurrentPage(it, false);
    });

    card.addEventListener("mouseleave", () => {
      if (pinnedTicket) return;
      clearHighlight();
    });

    card.addEventListener("click", () => {
      pinnedTicket = it;
      highlightTicketForCurrentPage(it, true);
      card.classList.toggle("open");
    });



    card.innerHTML = `
        <div class="ticketTop">
          <div class="ticketMain">
            <div class="ticketKVs">
              <div class="kv"><span class="k">Gefunden:</span><span class="v">${escapeHtml(found)}</span></div>
              <div class="kv"><span class="k">Korrekturvorschlag:</span><span class="v">${escapeHtml(sugg)}</span></div>
            </div>
          </div>

        <div class="badges">
          ${severity ? `<div class="badge">${escapeHtml(severity)}</div>` : ``}
          ${typeRaw ? `<div class="badge">${escapeHtml(typeRaw)}</div>` : ``}
        </div>
         </div>
      
         <div class="ticketDetails">
           ${loc ? `<div class="kv"><span class="k">Position im PDF:</span><span class="v">${escapeHtml(loc)}</span></div>` : ``}
      
           <div class="ticketActions">
             ${thinking ? `<button class="btn ghost btnThinking" type="button">Gedanken</button>` : ``}
             ${reason ? `<button class="btn ghost btnReason" type="button">Begründung</button>` : ``}
           </div>
         </div>
       `;

    const btnThinking = card.querySelector(".btnThinking");
    const btnReason = card.querySelector(".btnReason");

    if (btnThinking) {
      btnThinking.addEventListener("click", (e) => {
        e.stopPropagation();
        openDrawer("Gedanken", thinking);
      });
    }
    if (btnReason) {
      btnReason.addEventListener("click", (e) => {
        e.stopPropagation();
        openDrawer("Begründung", reason);
      });
    }

    ticketsWrap.appendChild(card);
  }


  if (renderedCount === 0) {
    const box = document.createElement("div");
    box.className = "alert";
    box.innerHTML = `
       <div class="alertTitle">Keine Fehlern</div>
       <div class="muted">${metaNote || "Keine Korrekturen"}</div>
     `;
    ticketsWrap.appendChild(box);
  }


  showTickets();
}

function escapeHtml(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function resetPaging() {
  lastRunId = null;
  metaText = "";
  pagesTotal = 0;
  currentPageIndex = 0;

  pageText.clear();
  pageStats.clear();
  pageIssues.clear();

  competitionExtractionPages.clear();
  competitionResults.clear();

  pageTabs.style.display = "none";
  pageTabs.innerHTML = "";
}

plausiBtn.addEventListener("click", async () => {
  if (!currentPdf || currentPdfs.length !== 1) return;

  clearError();
  resetPaging();
  setResult("");

  const endpoint = "http://localhost:8001/api/plausicheck";

  const uid = await ensureUploadIdForCurrentPdf();
  const fd = new FormData();
  fd.append("pdf", currentPdf);
  fd.append("upload_id", uid);

  const res = await fetch(endpoint, { method: "POST", body: fd });
  if (!res.ok) {
    setResult("ERROR:\n" + await res.text());
    return;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop();

    for (const line of lines) {
      if (!line.trim()) continue;

      let msg;
      try { msg = JSON.parse(line); }
      catch { metaText += `\n[non-json] ${line}\n`; renderTabsAndContent(); continue; }

      if (msg.type === "start") {
        currentMode = "plausi";

        pagesTotal = Number(msg.pages) || 0;
        metaText += `Starte PlausiCheck. Seiten: ${pagesTotal}\n`;
        currentPageIndex = 0;

        if (msg.run_id) {
          lastRunId = msg.run_id;
          if (msg.upload_id) currentUploadId = msg.upload_id;
        }

        updateActionButtons();

      }


      if (msg.type === "page_result") {
        const p = Number(msg.page);
        pageStats.set(p, { text_chars: msg.text_chars });

        const raw = (msg.result || "").trim();
        pageText.set(p, raw);

        const parsed = safeParseIssues(raw);
        pageIssues.set(p, { issues: parsed.issues, metaNote: parsed.meta });
      }

      if (msg.type === "done") {
        metaText += `\n✅ DONE\n`;
      }

      renderTabsAndContent();
    }
  }

  if (buffer.trim()) {
    try {
      const msg = JSON.parse(buffer);
      if (msg.type === "done") metaText += `\n✅ DONE\n`;
    } catch { }
    renderTabsAndContent();
  }
});




ciBtn.addEventListener("click", async () => {
  if (!currentPdf || currentPdfs.length !== 1) return;

  clearError();
  resetPaging();
  setResult("");

  const endpoint = "http://localhost:8001/api/cicheck";

  const uid = await ensureUploadIdForCurrentPdf();
  const fd = new FormData();
  fd.append("pdf", currentPdf);
  fd.append("upload_id", uid);

  const res = await fetch(endpoint, { method: "POST", body: fd });
  if (!res.ok) {
    setResult("ERROR:\n" + await res.text());
    return;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop();

    for (const line of lines) {
      if (!line.trim()) continue;

      let msg;
      try { msg = JSON.parse(line); }
      catch { continue; }

      if (msg.type === "start") {
        currentMode = "ci";

        pagesTotal = Number(msg.pages) || 0;
        metaText += `Starte CI-Konformitätscheck. Seiten: ${pagesTotal}\n`;
        currentPageIndex = 0;

        if (msg.run_id) {
          lastRunId = msg.run_id;
          if (msg.upload_id) currentUploadId = msg.upload_id;
        }

        updateActionButtons();
      }

      if (msg.type === "page_result") {
        const p = Number(msg.page);
        pageStats.set(p, { text_chars: msg.text_chars ?? 0 });

        const raw = (msg.result || "").trim();
        pageText.set(p, raw);

        const parsed = safeParseIssues(raw);
        pageIssues.set(p, { issues: parsed.issues, metaNote: parsed.meta });
      }

      if (msg.type === "done") {
        metaText += `\n✅ DONE\n`;
      }

      renderTabsAndContent();
    }
  }

  if (buffer.trim()) {
    try {
      const msg = JSON.parse(buffer);
      if (msg.type === "done") metaText += `\n✅ DONE\n`;
    } catch { }
    renderTabsAndContent();
  }
});

legalBtn.addEventListener("click", async () => {
  if (!currentPdf || currentPdfs.length !== 1) return;

  clearError();
  resetPaging();
  setResult("");

  const endpoint = "http://localhost:8001/api/rechtskonformitaet";

  const uid = await ensureUploadIdForCurrentPdf();
  const fd = new FormData();
  fd.append("pdf", currentPdf);
  fd.append("upload_id", uid);

  const res = await fetch(endpoint, { method: "POST", body: fd });
  if (!res.ok) {
    setResult("ERROR:\n" + await res.text());
    return;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop();

    for (const line of lines) {
      if (!line.trim()) continue;

      let msg;
      try { msg = JSON.parse(line); }
      catch { continue; }

      if (msg.type === "start") {
        currentMode = "rechtskonformitaet";

        pagesTotal = Number(msg.pages) || 0;
        metaText += `Starte Rechtskonformitätscheck. Seiten: ${pagesTotal}\n`;
        currentPageIndex = 0;

        if (msg.run_id) {
          lastRunId = msg.run_id;
          if (msg.upload_id) currentUploadId = msg.upload_id;
        }

        updateActionButtons();
      }

      if (msg.type === "page_result") {
        const p = Number(msg.page);
        pageStats.set(p, { text_chars: msg.text_chars ?? 0 });

        const raw = (msg.result || "").trim();
        pageText.set(p, raw);

        const parsed = safeParseIssues(raw);
        pageIssues.set(p, { issues: parsed.issues, metaNote: parsed.meta });
      }

      if (msg.type === "done") {
        metaText += `\n✅ DONE\n`;
      }

      renderTabsAndContent();
    }
  }

  if (buffer.trim()) {
    try {
      const msg = JSON.parse(buffer);
      if (msg.type === "done") metaText += `\n✅ DONE\n`;
    } catch { }
    renderTabsAndContent();
  }
});

competitionBtn.addEventListener("click", async () => {
  if (currentPdfs.length < 2) return;

  clearError();
  resetPaging();
  resetInfoPaging(); 
  setResult("");

  currentMode = "wettbewerbsanalyse";

  try {
    const uid = await ensureUploadIdForMultiplePdfs();
    if (!uid) throw new Error("No upload_id created for multi PDF upload.");

    metaText = `Starte Wettbewerbsanalyse...\nPDFs: ${currentPdfs.length}\nupload_id: ${uid}\n`;
    pagesTotal = 0;          
    currentPageIndex = 0;

    updateActionButtons();
    renderTabsAndContent();

    const fd = new FormData();
    fd.append("upload_id", uid);
    fd.append("dpi", "300");

    const endpoint = "http://localhost:8001/api/wettbewerbanalyze";
    const res = await fetch(endpoint, { method: "POST", body: fd });
    if (!res.ok) throw new Error(await res.text());

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";


    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop();

      for (const line of lines) {
        if (!line.trim()) continue;

        let msg;
        try { msg = JSON.parse(line); }
        catch { continue; }

        if (msg.type === "start") {
          pagesTotal = Number(msg.pages_total || 0);
          metaText += `Gesamtseiten: ${pagesTotal}\n`;
          if (msg.run_id) lastRunId = msg.run_id;
          if (msg.upload_id) currentUploadId = msg.upload_id;

          renderTabsAndContent();
          continue;
        }

        if (msg.type === "doc_start") {
          metaText += `\n--- PDF ${msg.document_index}: ${msg.filename} ---\n`;
          renderTabsAndContent();
          continue;
        }

        if (msg.type === "page_result") {
  const p = Number(msg.run_page);
  if (!Number.isFinite(p) || p <= 0) continue;

  pageStats.set(p, { text_chars: 0 });

  competitionExtractionPages.set(p, {
    run_page: p,
    document_index: msg.document_index,
    document_id: msg.document_id,
    doc_page: msg.doc_page,
    products: msg.products,
    result: msg.result ?? {},
  });

  const prodCount = Number(msg.products || 0);
  metaText += `✅ run_page ${p}: PDF ${msg.document_index} Seite ${msg.doc_page} → Produkte: ${prodCount}\n`;

  if (currentPageIndex === 0) currentPageIndex = p;

  renderTabsAndContent();
  continue;
}

        if (msg.type === "page_error") {
          const p = Number(msg.run_page);
          metaText += `❌ run_page ${p}: PDF ${msg.document_index} Seite ${msg.doc_page} Fehler: ${msg?.error?.error || "unknown"}\n`;
          renderTabsAndContent();
          continue;
        }

        if (msg.type === "doc_done") {
          metaText += `--- PDF ${msg.document_index} fertig (${msg.pages} Seiten) ---\n`;
          renderTabsAndContent();
          continue;
        }

        if (msg.type === "compare_phase_start") {
          metaText += `\nVergleichsphase startet. Kategorien: ${Number(msg.categories_total || 0)}\n`;
          renderTabsAndContent();
          continue;
        }

        if (msg.type === "category_start") {
  const categoryPath = msg.category_path || "unknown";
  const raw = JSON.stringify({
    status: "running",
    category_path: categoryPath,
  }, null, 2);

  competitionResults.set(categoryPath, {
    raw,
    match: null,
    error: null,
  });

  metaText += `Starte Vergleich fuer Kategorie ${categoryPath}\n`;
  renderTabsAndContent();
  continue;
}

        if (msg.type === "category_done") {
  const categoryPath = msg.category_path || "unknown";
  const raw = typeof msg.raw_output === "string"
    ? msg.raw_output
    : JSON.stringify(msg.match ?? {}, null, 2);

  competitionResults.set(categoryPath, {
    raw,
    match: msg.match ?? null,
    error: null,
  });

  metaText += `✅ Kategorie ${categoryPath} verglichen\n`;
  renderTabsAndContent();
  continue;
}

        if (msg.type === "category_error") {
  const categoryPath = msg.category_path || "unknown";
  const raw = JSON.stringify({
    category_path: categoryPath,
    error: msg.error || "unknown",
  }, null, 2);

  competitionResults.set(categoryPath, {
    raw,
    match: null,
    error: msg.error || "unknown",
  });

  metaText += `❌ Kategorie ${categoryPath} Fehler: ${msg.error || "unknown"}\n`;
  renderTabsAndContent();
  continue;
}

        if (msg.type === "done") {
          metaText += `\n✅ DONE (run_id=${msg.run_id || lastRunId || "?"})\n`;
          updateActionButtons();
          renderTabsAndContent();
          continue;
        }

        if (msg.type === "fatal_error") {
          metaText += `\n❌ FATAL: ${msg.error || "unknown"}\n`;
          updateActionButtons();
          renderTabsAndContent();
          continue;
        }
      }
    }

  } catch (err) {
    showError(err?.message || String(err));
  }
});



analyzeBtn.addEventListener("click", async () => {
  if (!currentPdf || currentPdfs.length !== 1) return;

  clearError();
  resetPaging();
  setResult("");

  const endpoint = (pdfEndpoint?.value || "http://localhost:8001/api/pdfcheck").trim();

  const uid = await ensureUploadIdForCurrentPdf();
  const fd = new FormData();
  fd.append("pdf", currentPdf);
  fd.append("upload_id", uid);

  const res = await fetch(endpoint, { method: "POST", body: fd });
  if (!res.ok) {
    setResult("ERROR:\n" + await res.text());
    return;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop();

    for (const line of lines) {
      if (!line.trim()) continue;

      let msg;
      try {
        msg = JSON.parse(line);
      } catch (e) {
        metaText += `\n[non-json] ${line}\n`;
        renderTabsAndContent();
        continue;
      }

      if (msg.type === "start") {
        currentMode = "pdfcheck";

        pagesTotal = Number(msg.pages) || 0;
        metaText += `Starte PDF-Kontrolle. Seiten: ${pagesTotal}\n`;
        currentPageIndex = 0;

        if (msg.run_id) {
          lastRunId = msg.run_id;
          if (msg.upload_id) currentUploadId = msg.upload_id;
        }

        updateActionButtons(); 

      }

      if (msg.type === "page_result") {
        const p = Number(msg.page);
        pageStats.set(p, { text_chars: msg.text_chars });

        const raw = (msg.result || "").trim();
        pageText.set(p, raw);

        const parsed = safeParseIssues(raw);
        pageIssues.set(p, { issues: parsed.issues, metaNote: parsed.meta });
      }


      if (msg.type === "done") {
        metaText += `\n✅ DONE\n`;
      }

      renderTabsAndContent();
    }
  }

  if (buffer.trim()) {
    try {
      const msg = JSON.parse(buffer);
      if (msg.type === "done") metaText += `\n✅ DONE\n`;
    } catch { }
    renderTabsAndContent();
  }
});


clearBtn.addEventListener("click", () => {
  resetPaging();
  showEmpty();
});
