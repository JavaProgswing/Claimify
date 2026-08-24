const DEFAULT_BACKEND = "http://127.0.0.1:8000";
const ALLOWED_BACKENDS = new Set([
  "http://127.0.0.1:8000",
  "http://localhost:8000",
]);

const $ = (selector) => document.querySelector(selector);
const form = $("#verify-form");
const input = $("#claim-input");
const button = $("#verify-button");
const loading = $("#loading");
const errorBox = $("#error");
const result = $("#result");
const backendInput = $("#backend-input");
const captureButtons = [...document.querySelectorAll("[data-page-mode]")];
const pageContext = $("#page-context");
const extensionApi = globalThis.chrome;

function storageGet(keys) {
  if (!extensionApi?.storage?.local) return Promise.resolve({});
  return new Promise((resolve) => extensionApi.storage.local.get(keys, resolve));
}

function storageSet(values) {
  if (!extensionApi?.storage?.local) return Promise.resolve();
  return new Promise((resolve) => extensionApi.storage.local.set(values, resolve));
}

function normalizeBackend(value) {
  let url;
  try {
    url = new URL(String(value).trim());
  } catch {
    throw new Error("Enter a valid local API address.");
  }
  if (!ALLOWED_BACKENDS.has(url.origin)) {
    throw new Error("Use 127.0.0.1:8000 or localhost:8000.");
  }
  return url.origin;
}

function hostname(value) {
  try {
    return new URL(value).hostname.replace(/^www\./, "");
  } catch {
    return "source";
  }
}

function cleanText(value, limit = 260) {
  const container = document.createElement("div");
  container.innerHTML = String(value ?? "")
    .replace(/!\[[^\]]*\]\([^)]*\)/g, " ")
    .replace(/\[([^\]]+)\]\([^)]*\)/g, "$1")
    .replace(/^\s{0,3}#{1,6}\s+/gm, "")
    .replace(/^\s{0,3}>\s?/gm, "")
    .replace(/[*_~`|]+/g, " ");
  const text = (container.textContent || "").replace(/\s+/g, " ").trim();
  return text.length > limit ? `${text.slice(0, limit - 1).trim()}…` : text;
}

function setStatus(state, label) {
  const node = $("#api-status");
  node.className = `status ${state}`;
  node.querySelector("span").textContent = label;
}

function setBusy(isBusy) {
  loading.hidden = !isBusy;
  button.disabled = isBusy;
  captureButtons.forEach((captureButton) => {
    captureButton.disabled = isBusy;
  });
  button.querySelector("span").textContent = isBusy ? "Verifying…" : "Verify claim";
}

function showError(message) {
  errorBox.textContent = message;
  errorBox.hidden = false;
}

function verdictLabel(verdict) {
  return {
    SUPPORTED: "Supported",
    CONTRADICTED: "Contradicted",
    DISPUTED: "Disputed",
    INSUFFICIENT: "Insufficient evidence",
  }[verdict] || verdict;
}

function renderSources(evidence = []) {
  const list = $("#sources");
  list.replaceChildren();
  const ordered = [...evidence]
    .sort((a, b) => Number(b.used_in_verdict) - Number(a.used_in_verdict) || b.contribution - a.contribution)
    .filter((item, index) => item.used_in_verdict || index < 3)
    .slice(0, 3);

  ordered.forEach((item) => {
    const card = document.createElement("article");
    card.className = "source";
    const top = document.createElement("div");
    top.className = "source-top";
    const link = document.createElement("a");
    link.href = item.source_url;
    link.target = "_blank";
    link.rel = "noreferrer";
    link.textContent = cleanText(item.source_title, 64) || hostname(item.source_url);
    const stance = document.createElement("em");
    stance.textContent = item.stance === "INSUFFICIENT" ? "Neutral" : item.stance;
    const excerpt = document.createElement("p");
    excerpt.textContent =
      cleanText(item.reference_text || item.text) || "No readable excerpt returned.";
    top.append(link, stance);
    card.append(top, excerpt);
    list.append(card);
  });

  $("#source-count").textContent = `${ordered.length} shown`;
}

function renderResult(data) {
  const confidence = Math.round(Number(data.confidence || 0) * 100);
  $("#result-verdict").textContent = verdictLabel(data.verdict);
  $("#result-confidence").textContent = `${confidence}%`;
  $("#confidence-meter").style.width = `${confidence}%`;
  $("#result-summary").textContent = cleanText(data.summary, 220);
  renderSources(data.evidence);
  result.hidden = false;
}

async function getBackend() {
  const stored = await storageGet("backend");
  return normalizeBackend(stored.backend || DEFAULT_BACKEND);
}

async function checkHealth() {
  if (!extensionApi?.runtime) {
    setStatus("", "Preview");
    return;
  }
  try {
    const backend = await getBackend();
    const response = await fetch(`${backend}/health`, { signal: AbortSignal.timeout(2500) });
    if (!response.ok) throw new Error();
    setStatus("ready", "API ready");
  } catch {
    setStatus("problem", "API offline");
  }
}

async function verifyClaim(claim) {
  const backend = await getBackend();
  const response = await fetch(`${backend}/verify`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ claim }),
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = payload.detail;
    throw new Error(typeof detail === "string" ? detail : "Claimify could not verify this claim.");
  }
  return payload;
}

function extractPageContent(mode, maxLength) {
  const normalize = (value) => String(value || "").replace(/\s+/g, " ").trim();
  const selected = normalize(globalThis.getSelection?.().toString());

  if (mode === "selection") {
    return {
      text: selected.slice(0, maxLength),
      title: document.title,
      url: location.href,
      kind: "Selection",
    };
  }

  const root =
    document.querySelector("article") ||
    document.querySelector("main, [role='main']") ||
    document.body;
  const nodes = [...root.querySelectorAll("h1, h2, h3, p, li")];
  const visible = nodes.filter((node) => {
    const style = getComputedStyle(node);
    const rect = node.getBoundingClientRect();
    return (
      style.display !== "none" &&
      style.visibility !== "hidden" &&
      rect.width > 0 &&
      rect.height > 0 &&
      rect.bottom >= 0 &&
      rect.top <= innerHeight
    );
  });
  const candidates = visible.length ? visible : nodes;
  const parts = [];
  const seen = new Set();

  for (const node of candidates) {
    const text = normalize(node.innerText);
    const key = text.toLowerCase();
    if (text.length < 20 || seen.has(key)) continue;
    seen.add(key);
    parts.push(text);
    if (parts.join(" ").length >= maxLength) break;
  }

  let text = normalize(parts.join(" "));
  if (!text) text = normalize(root.innerText);
  if (text.length > maxLength) {
    text = text.slice(0, maxLength).replace(/\s+\S*$/, "").trim();
  }
  return { text, title: document.title, url: location.href, kind: "Visible page" };
}

function setClaim(value) {
  input.value = String(value || "").trim().slice(0, 2000);
  input.dispatchEvent(new Event("input"));
}

function showPageContext(page) {
  if (!page?.url) {
    pageContext.hidden = true;
    return;
  }
  pageContext.textContent = `${page.kind || "Content"} from ${page.title || hostname(page.url)}`;
  pageContext.title = page.url;
  pageContext.hidden = false;
}

async function readActivePage(mode) {
  if (!extensionApi?.tabs || !extensionApi?.scripting) {
    throw new Error("Page reading is available in the installed extension.");
  }

  const tabs = await extensionApi.tabs.query({ active: true, currentWindow: true });
  const tab = tabs[0];
  if (!tab?.id || !/^https?:\/\//i.test(tab.url || "")) {
    throw new Error("Open a regular webpage, then try again.");
  }

  const [execution] = await extensionApi.scripting.executeScript({
    target: { tabId: tab.id },
    func: extractPageContent,
    args: [mode, 2000],
  });
  const page = execution?.result;
  if (!page?.text || page.text.length < 3) {
    throw new Error(
      mode === "selection"
        ? "Select a factual statement on the page first."
        : "No readable content is visible on this page.",
    );
  }
  return page;
}

async function submitClaim(claim) {
  if (claim.length < 3) {
    showError("Enter a complete factual claim.");
    return;
  }

  errorBox.hidden = true;
  result.hidden = true;
  setBusy(true);
  try {
    renderResult(await verifyClaim(claim));
    setStatus("ready", "API ready");
  } catch (error) {
    showError(error.message || "Could not connect to Claimify.");
    setStatus("problem", "API offline");
  } finally {
    setBusy(false);
  }
}

input.addEventListener("input", () => {
  $("#character-count").textContent = `${input.value.length} / 2000`;
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  await submitClaim(input.value.trim());
});

captureButtons.forEach((captureButton) => {
  captureButton.addEventListener("click", async () => {
    errorBox.hidden = true;
    try {
      const page = await readActivePage(captureButton.dataset.pageMode);
      setClaim(page.text);
      showPageContext(page);
      await submitClaim(page.text);
    } catch (error) {
      showError(error.message || "Could not read this page.");
    }
  });
});

$("#save-backend").addEventListener("click", async () => {
  errorBox.hidden = true;
  try {
    const backend = normalizeBackend(backendInput.value);
    backendInput.value = backend;
    await storageSet({ backend });
    await checkHealth();
  } catch (error) {
    showError(error.message);
  }
});

async function initialize() {
  const stored = await storageGet(["backend", "pendingClaim", "pendingPage"]);
  backendInput.value = stored.backend || DEFAULT_BACKEND;
  if (stored.pendingClaim) {
    setClaim(stored.pendingClaim);
    showPageContext(stored.pendingPage);
    await storageSet({ pendingClaim: "", pendingPage: null });
  }
  if (extensionApi?.action) extensionApi.action.setBadgeText({ text: "" });
  await checkHealth();
}

initialize();

// Kept global for browser-based visual regression checks.
globalThis.renderResult = renderResult;
globalThis.extractPageContent = extractPageContent;
