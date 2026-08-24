const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

const form = $("#verify-form");
const claimInput = $("#claim-input");
const verifyButton = $("#verify-button");
const progressPanel = $("#progress-panel");
const errorPanel = $("#error-panel");
const resultsPanel = $("#results");
const retryButton = $("#retry-button");
const characterCount = $("#character-count");

const progressSteps = [
  ["Searching the live web", "Finding candidate sources with Firecrawl...", 18],
  ["Ranking source authority", "Prioritizing primary and trusted sources...", 38],
  ["Extracting evidence", "Scraping and chunking the strongest pages...", 58],
  ["Comparing claim and evidence", "Running local natural-language inference...", 78],
  ["Aggregating independent sources", "Calculating the auditable verdict...", 90],
];

let progressTimer = null;
let lastClaim = "";

function setText(selector, value) {
  const node = $(selector);
  if (node) node.textContent = String(value);
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function percent(value) {
  return `${Math.round((Number(value) || 0) * 100)}%`;
}

function fixed(value, digits = 2) {
  return (Number(value) || 0).toFixed(digits);
}

function hostname(url) {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}


function cleanReferenceText(value, maxLength = 620) {
  let text = String(value || "")
    .replace(/!\[[^\]]*\]\([^)]*\)/g, " ")
    .replace(/\[([^\]]+)\]\([^)]*\)/g, "$1")
    .replace(/https?:\/\/\S+/g, " ")
    .replace(/<[^>]+>/g, " ")
    .replace(/\\(.)/g, "$1")
    .replace(/(^|\s)#{1,6}\s*/g, " ")
    .replace(/[|]+/g, " \u00b7 ")
    .replace(/[*_~`]+/g, "")
    .replace(/\s+/g, " ")
    .trim();

  if (text.length > maxLength) {
    text = `${text.slice(0, maxLength).replace(/\s+\S*$/, "")}\u2026`;
  }
  return text;
}

function friendlyModelName(model) {
  return String(model).toLowerCase().includes("deberta")
    ? "Local DeBERTa NLI"
    : "Local NLI";
}

async function checkHealth() {
  const status = $("#system-status");
  const copy = $(".status-copy", status);
  try {
    const response = await fetch("/health");
    if (!response.ok) throw new Error("Health check failed");
    const health = await response.json();
    status.className = health.firecrawl_configured
      ? "system-status ready"
      : "system-status problem";
    if (!health.firecrawl_configured) {
      copy.textContent = "API key missing";
    } else if (health.nli_loaded) {
      copy.textContent = "System ready";
    } else {
      copy.textContent = "Ready · model on demand";
    }
  } catch {
    status.className = "system-status problem";
    copy.textContent = "Server unavailable";
  }
}

function startProgress() {
  let index = 0;
  const update = () => {
    const [title, copy, amount] = progressSteps[index];
    setText("#progress-title", title);
    setText("#progress-copy", copy);
    $("#progress-bar").style.width = `${amount}%`;
    if (index < progressSteps.length - 1) index += 1;
  };

  update();
  progressTimer = window.setInterval(update, 4200);
}

function stopProgress(completed = false) {
  if (progressTimer) window.clearInterval(progressTimer);
  progressTimer = null;
  if (completed) $("#progress-bar").style.width = "100%";
}

function setLoading(loading) {
  verifyButton.disabled = loading;
  form.hidden = loading;
  progressPanel.hidden = !loading;
  if (loading) {
    errorPanel.hidden = true;
    resultsPanel.hidden = true;
    startProgress();
  }
}

function showError(message) {
  stopProgress(false);
  progressPanel.hidden = true;
  form.hidden = false;
  verifyButton.disabled = false;
  errorPanel.hidden = false;
  setText("#error-message", message);
}

function verdictPresentation(verdict) {
  const values = {
    SUPPORTED: ["Supported", "✓", "supported"],
    CONTRADICTED: ["Contradicted", "×", "contradicted"],
    DISPUTED: ["Disputed", "↔", "disputed"],
    INSUFFICIENT: ["Insufficient", "?", "insufficient"],
  };
  return values[verdict] || [verdict, "?", "insufficient"];
}

function renderVerdict(data) {
  const panel = $("#verdict-panel");
  const [title, icon, className] = verdictPresentation(data.verdict);
  panel.className = `verdict-panel ${className}`;
  setText("#verdict-title", title);
  setText("#verdict-icon", icon);
  setText("#verdict-summary", data.summary);
  setText("#confidence-value", percent(data.confidence));
  $("#confidence-bar").style.width = percent(data.confidence);

  setText("#searched-count", data.searched_results);
  setText("#scraped-count", data.scraped_pages);
  setText("#independent-count", data.independent_sources);
  setText("#support-score", fixed(data.scores.support));
  setText("#contradiction-score", fixed(data.scores.contradiction));
  setText("#insufficient-score", fixed(data.scores.insufficient));
  setText("#model-label", friendlyModelName(data.model));
}

function renderWarnings(warnings = []) {
  const panel = $("#warnings");
  panel.replaceChildren();
  if (!warnings.length) {
    panel.hidden = true;
    return;
  }

  const title = element("strong", null, "Some sources could not be used");
  const list = element("ul");
  warnings.forEach((warning) => list.append(element("li", null, warning)));
  panel.append(title, list);
  panel.hidden = false;
}

function addMetric(container, label, value) {
  const row = element("div");
  row.append(element("span", null, label), element("b", null, value));
  container.append(row);
}

function renderEvidence(evidence = []) {
  const list = $("#evidence-list");
  list.replaceChildren();

  if (!evidence.length) {
    list.append(
      element(
        "div",
        "empty-evidence",
        "No usable evidence passages were returned. Try a more specific claim.",
      ),
    );
    return;
  }

  const orderedEvidence = [...evidence].sort(
    (left, right) =>
      Number(right.used_in_verdict) - Number(left.used_in_verdict) ||
      Number(right.contribution) - Number(left.contribution),
  );

  orderedEvidence.forEach((item, index) => {
    const card = element(
      "article",
      `evidence-card${item.used_in_verdict ? " verdict-source" : ""}`,
    );
    const meta = element("div", "evidence-meta");
    const stanceClass = item.stance.toLowerCase();
    meta.append(element("span", `stance-pill ${stanceClass}`, item.stance));
    if (item.used_in_verdict) {
      meta.append(element("span", "used-tag", "Verdict source"));
    }

    const body = element("div", "evidence-body");
    const preview = element("div", "source-preview");
    const previewBar = element("div", "source-preview-bar");
    const sourceIdentity = element("div", "source-identity");
    const sourceMark = element(
      "span",
      "source-mark",
      hostname(item.source_url).slice(0, 1).toUpperCase(),
    );
    const sourceCopy = element("div");
    sourceCopy.append(
      element("strong", null, item.source_title || hostname(item.source_url)),
      element("span", null, hostname(item.source_url)),
    );
    sourceIdentity.append(sourceMark, sourceCopy);

    const sourceLink = element("a", "open-source", "Open source \u2197");
    sourceLink.href = item.source_url;
    sourceLink.target = "_blank";
    sourceLink.rel = "noreferrer";
    sourceLink.setAttribute("aria-label", `Open source: ${item.source_title}`);
    previewBar.append(sourceIdentity, sourceLink);

    const excerpt = element(
      "blockquote",
      "source-excerpt",
      cleanReferenceText(item.reference_text || item.text, 420) ||
        "No readable excerpt was returned.",
    );
    preview.append(previewBar, excerpt);
    const details = element("details", "evidence-details");
    details.append(element("summary", null, "Model breakdown"));

    const breakdown = element("div", "evidence-breakdown");
    const probabilities = element("div", "probability-row");
    const labels = [
      ["Support", item.probabilities.supported],
      ["Contradict", item.probabilities.contradicted],
      ["Neutral", item.probabilities.insufficient],
    ];
    labels.forEach(([label, value]) => {
      const span = element("span");
      span.append(document.createTextNode(`${label} `), element("b", null, percent(value)));
      probabilities.append(span);
    });
    const quality = element(
      "span",
      "quality-line",
      `${percent(item.nli_confidence)} NLI \u00b7 ${fixed(item.authority_score)} authority \u00b7 ${fixed(item.relevance_score)} relevance`,
    );
    breakdown.append(probabilities, quality);
    details.append(breakdown);

    body.append(preview, details);
    card.dataset.index = String(index);
    card.append(meta, body);
    list.append(card);
  });
}

function renderCandidates(candidates = []) {
  const list = $("#candidate-list");
  list.replaceChildren();
  setText("#candidate-summary", `${candidates.length} sources ranked`);

  candidates.forEach((candidate, index) => {
    const row = element("article", "candidate");
    const position = element(
      "span",
      "candidate-position",
      `#${String(index + 1).padStart(2, "0")}`,
    );
    const copy = element("div");
    const link = element("a", null, candidate.title || hostname(candidate.url));
    link.href = candidate.url;
    link.target = "_blank";
    link.rel = "noreferrer";
    const description = element(
      "p",
      null,
      cleanReferenceText(candidate.description, 180) || hostname(candidate.url),
    );
    copy.append(link, description);
    const score = element("span", "candidate-score", fixed(candidate.candidate_score));
    row.append(position, copy, score);
    list.append(row);
  });
}

function renderResults(data) {
  renderVerdict(data);
  renderWarnings(data.warnings);
  renderEvidence(data.evidence);
  renderCandidates(data.candidates);
  resultsPanel.hidden = false;
  window.setTimeout(() => {
    resultsPanel.scrollIntoView({ behavior: "smooth", block: "start" });
  }, 120);
}

async function verifyClaim(claim) {
  lastClaim = claim;
  setLoading(true);

  try {
    const response = await fetch("/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ claim }),
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(payload.detail || `Request failed with status ${response.status}`);
    }

    stopProgress(true);
    window.setTimeout(() => {
      progressPanel.hidden = true;
      form.hidden = false;
      verifyButton.disabled = false;
      renderResults(payload);
      checkHealth();
    }, 320);
  } catch (error) {
    showError(error instanceof Error ? error.message : "Unknown verification error");
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const claim = claimInput.value.trim();
  if (claim.length < 3) {
    claimInput.focus();
    return;
  }
  verifyClaim(claim);
});

claimInput.addEventListener("input", () => {
  characterCount.textContent = `${claimInput.value.length} / 2000`;
});

$$("[data-claim]").forEach((button) => {
  button.addEventListener("click", () => {
    claimInput.value = button.dataset.claim;
    claimInput.dispatchEvent(new Event("input"));
    claimInput.focus();
  });
});

retryButton.addEventListener("click", () => {
  errorPanel.hidden = true;
  if (lastClaim) verifyClaim(lastClaim);
});

checkHealth();
