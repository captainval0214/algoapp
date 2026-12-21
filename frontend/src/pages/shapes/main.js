const API_BASE_URL = window.ALGO_API_BASE_URL;
const numberFormat = new Intl.NumberFormat("en-US");
const statusPill = document.querySelector("#shape-status");
const refreshButton = document.querySelector("#refresh-shape-summary");
const clusterGrid = document.querySelector("#cluster-centers");
const clusterPreview = document.querySelector("#selected-cluster-preview");

function setStatus(message, state = "idle") {
  statusPill.textContent = message;
  statusPill.dataset.state = state;
}

function svgElement(name, attributes = {}) {
  const element = document.createElementNS("http://www.w3.org/2000/svg", name);
  Object.entries(attributes).forEach(([key, value]) => element.setAttribute(key, String(value)));
  return element;
}

function makeCandleSvg(center, compact = false) {
  const [upperWick, bodySize] = center;
  const svg = svgElement("svg", {
    viewBox: "0 0 80 120",
    class: compact ? "cluster-candle-svg compact" : "cluster-candle-svg",
    role: "img",
    "aria-label": "Saved candle geometry profile"
  });
  const top = 8;
  const height = 104;
  const scale = height / 100;
  const bodyTop = top + upperWick * scale;
  const bodyBottom = Math.min(top + height, bodyTop + bodySize * scale);
  [20, 60, 100].forEach((y) => svg.append(svgElement("line", {
    x1: 9, y1: y, x2: 71, y2: y, class: "cluster-candle-gridline"
  })));
  svg.append(svgElement("line", {
    x1: 40, y1: top, x2: 40, y2: top + height, class: "cluster-candle-wick"
  }));
  svg.append(svgElement("rect", {
    x: 26, y: bodyTop, width: 28, height: Math.max(1.5, bodyBottom - bodyTop),
    rx: 1.5, class: "cluster-candle-body"
  }));
  return svg;
}

function showProfile(center, index, selectedButton) {
  clusterGrid.querySelectorAll(".cluster-center-button").forEach((button) => {
    button.setAttribute("aria-pressed", String(button === selectedButton));
  });
  const layout = document.createElement("div");
  layout.className = "cluster-preview-layout";
  layout.append(makeCandleSvg(center));
  const info = document.createElement("div");
  info.className = "cluster-preview-info";
  const heading = document.createElement("strong");
  heading.textContent = "Profile " + (index + 1);
  const caption = document.createElement("span");
  caption.textContent = "Saved geometry proportions";
  info.append(heading, caption);
  const values = document.createElement("div");
  values.className = "cluster-preview-values";
  [["Upper wick", center[0]], ["Body", center[1]], ["Lower wick", center[2]]].forEach(([label, value]) => {
    const row = document.createElement("div");
    const name = document.createElement("span");
    name.textContent = label;
    const amount = document.createElement("strong");
    amount.textContent = Number(value).toFixed(2) + "%";
    row.append(name, amount);
    values.append(row);
  });
  layout.append(info, values);
  clusterPreview.replaceChildren(layout);
}

function showEmpty(message) {
  document.querySelector("#saved-shape-count").textContent = "0";
  document.querySelector("#shape-model-state").textContent = "Unavailable";
  document.querySelector("#cluster-center-badge").textContent = "No saved snapshot";
  const gridMessage = document.createElement("p");
  gridMessage.className = "module-empty";
  gridMessage.textContent = message;
  clusterGrid.replaceChildren(gridMessage);
  const previewMessage = document.createElement("p");
  previewMessage.className = "module-empty";
  previewMessage.textContent = "Saved shape centers will appear here when available.";
  clusterPreview.replaceChildren(previewMessage);
}

function renderProfiles(result) {
  const centers = Array.isArray(result.centers)
    ? result.centers
        .filter((center) => Array.isArray(center) && center.length >= 3)
        .map((center) => center.slice(0, 3).map(Number))
        .filter((center) => center.every(Number.isFinite))
    : [];
  if (!centers.length) return false;

  document.querySelector("#saved-shape-count").textContent = numberFormat.format(centers.length);
  document.querySelector("#shape-model-state").textContent = "Saved";
  document.querySelector("#cluster-center-badge").textContent = centers.length + " saved profiles";

  let firstButton = null;
  clusterGrid.replaceChildren(...centers.map((center, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "cluster-center-button";
    button.setAttribute("aria-pressed", "false");
    button.setAttribute("aria-label", "Inspect profile " + (index + 1));
    button.append(makeCandleSvg(center, true));
    const copy = document.createElement("span");
    copy.className = "cluster-center-button-text";
    const title = document.createElement("strong");
    title.textContent = "Profile " + (index + 1);
    const detail = document.createElement("small");
    detail.textContent = "UP " + center[0].toFixed(1) + " · BODY " +
      center[1].toFixed(1) + " · DOWN " + center[2].toFixed(1);
    copy.append(title, detail);
    button.append(copy);
    button.addEventListener("click", () => showProfile(center, index, button));
    if (index === 0) firstButton = button;
    return button;
  }));
  if (firstButton) showProfile(centers[0], 0, firstButton);
  return true;
}

async function refreshSnapshot() {
  refreshButton.disabled = true;
  setStatus("Reading local analysis snapshot…", "running");
  try {
    const [summary, saved] = await Promise.all([
      window.AlgoApi.getJson(API_BASE_URL + "/api/shapes/summary"),
      window.AlgoApi.getJson(API_BASE_URL + "/api/shapes/centers")
    ]);
    document.querySelector("#stored-shape-count").textContent =
      numberFormat.format(summary.stored_shapes ?? 0);
    if (saved.available && renderProfiles(saved)) {
      setStatus("Saved profiles loaded · read only", "success");
    } else {
      showEmpty("No saved shape centers are available in this local dataset.");
      setStatus("No saved model snapshot · read only", "idle");
    }
  } catch (error) {
    setStatus(error instanceof Error ? error.message : String(error), "error");
    showEmpty("Could not load the saved snapshot. Confirm the local API is running.");
  } finally {
    refreshButton.disabled = false;
  }
}

refreshButton.addEventListener("click", refreshSnapshot);
refreshSnapshot();