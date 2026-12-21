const API_BASE_URL = window.ALGO_API_BASE_URL;
const API_URL = `${API_BASE_URL}/api/interactions`;

const symbolFilters = document.querySelector("#symbol-filters");
const timeframeFilters = document.querySelector("#timeframe-filters");
const viewFilters = document.querySelector("#view-filters");
const setupFilters = document.querySelector("#setup-filters");
const setupFilterGroup = document.querySelector("#setup-filter-group");
const refreshButton = document.querySelector("#refresh-interactions");
const totalClosuresElement = document.querySelector("#total-closures");
const uniqueInteractionsElement = document.querySelector("#unique-interactions");
const uniqueCountLabel = document.querySelector("#unique-count-label");
const interactionCountElement = document.querySelector("#interaction-count");
const interactionStatusElement = document.querySelector("#interaction-status");
const interactionListElement = document.querySelector("#interaction-list");
const interactionPanelTitle = document.querySelector("#interaction-panel-title");
const interactionPanelDescription = document.querySelector("#interaction-panel-description");
const interactionModal = document.querySelector("#interaction-modal");
const modalTitle = document.querySelector("#interaction-modal-title");
const modalSubtitle = document.querySelector("#interaction-modal-subtitle");
const modalSetupSummary = document.querySelector("#interaction-setup-summary");
const modalCloseButton = document.querySelector("#close-interaction-modal");
const comparisonList = document.querySelector("#interaction-comparisons");
const sketchElement = document.querySelector("#interaction-sketch");
const sketchNote = document.querySelector("#sketch-note");

const SYMBOLS = ["EURUSD", "GBPUSD", "USDJPY", "GBPJPY"];
const TIMEFRAMES = ["M1", "M15", "M30", "H1", "H4", "D1", "W1"];
const numberFormat = new Intl.NumberFormat("en-US");
const interactionPatterns = window.InteractionPatterns;
const RELATIONS = {
  AB: { label: "Above", accent: "above" },
  EQ: { label: "Equal", accent: "equal" },
  BL: { label: "Below", accent: "below" },
};
const INTERACTION_FIELDS = [
  ["High vs previous high", "high_vs_previous_high"],
  ["Low vs previous low", "low_vs_previous_low"],
  ["Close vs previous high", "close_vs_previous_high"],
  ["Close vs previous low", "close_vs_previous_low"],
  ["Open vs previous high", "open_vs_previous_high"],
  ["Open vs previous low", "open_vs_previous_low"],
];
const SETUP_FILTERS = [
  { key: "ALL", label: "All patterns", accent: "blue" },
  { key: "CRT", label: "CRT", accent: "mint" },
  { key: "CONTINUATION", label: "Continuation", accent: "violet" },
  { key: "NO_TRADE", label: "Inside / no trade", accent: "amber" },
  { key: "OTHER", label: "Other patterns", accent: "cyan" },
];

let requestController = null;
let selectedSetup = "ALL";
let selectedView = "interaction";
let currentItems = [];
let currentGroups = [];
let currentTotalClosures = 0;

function makeFilter(container, group, value, label, accent, selected = false) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "filter-chip";
  button.dataset.group = group;
  button.dataset.value = value;
  button.dataset.baseLabel = label;
  button.dataset.accent = accent;
  button.setAttribute("aria-pressed", String(selected));
  button.textContent = label;
  container.append(button);
}

function initializeFilters() {
  makeFilter(symbolFilters, "symbol", "ALL", "All", "blue", true);
  SYMBOLS.forEach((symbol, index) => {
    makeFilter(
      symbolFilters,
      "symbol",
      symbol,
      symbol,
      ["blue", "mint", "violet", "amber"][index % 4],
    );
  });

  makeFilter(timeframeFilters, "timeframe", "ALL", "All", "cyan", true);
  TIMEFRAMES.forEach((timeframe) => {
    makeFilter(timeframeFilters, "timeframe", timeframe, timeframe, "cyan");
  });

  makeFilter(viewFilters, "view", "interaction", "Interaction ID", "blue", true);
  makeFilter(viewFilters, "view", "group", "Group", "violet");

  SETUP_FILTERS.forEach(({ key, label, accent }, index) => {
    makeFilter(setupFilters, "setup", key, label, accent, index === 0);
  });
}

function selectedValue(group) {
  return document.querySelector(
    `.filter-chip[data-group="${group}"][aria-pressed="true"]`,
  )?.dataset.value ?? "ALL";
}

function selectFilter(button) {
  const group = button.dataset.group;
  document.querySelectorAll(`.filter-chip[data-group="${group}"]`).forEach((candidate) => {
    candidate.setAttribute("aria-pressed", String(candidate === button));
  });
}

function setStatus(message, state = "idle") {
  interactionStatusElement.textContent = message;
  interactionStatusElement.dataset.state = state;
}

function renderEmpty(message) {
  const empty = document.createElement("p");
  empty.className = "interaction-empty-state";
  empty.textContent = message;
  interactionListElement.replaceChildren(empty);
}

function canonicalizeInteractionId(interactionId) {
  return interactionPatterns.canonicalizeId(interactionId);
}

function setupForInteraction(interactionId) {
  return interactionPatterns.classify(interactionId);
}

function getVisibleItems() {
  if (selectedSetup === "ALL") return currentItems;
  return currentItems.filter((item) => item.setup.group === selectedSetup);
}

function createInteractionCard(item, index) {
  const card = document.createElement("button");
  card.type = "button";
  card.className = "interaction-card";
  card.dataset.setup = item.setup.key;

  const sharePercent = currentTotalClosures > 0
    ? (item.occurrence_count / currentTotalClosures) * 100
    : 0;
  card.setAttribute(
    "aria-label",
    `View ${item.setup.label}, pattern ${item.interaction_id}: ` +
      `${numberFormat.format(item.occurrence_count)} occurrences, ` +
      `${sharePercent.toFixed(2)} percent of selected closures`,
  );
  card.style.animationDelay = `${Math.min(index, 20) * 16}ms`;

  const top = document.createElement("span");
  top.className = "interaction-card-top";

  const rank = document.createElement("span");
  rank.className = "interaction-rank";
  rank.textContent = `#${String(index + 1).padStart(2, "0")}`;

  const setupBadge = document.createElement("span");
  setupBadge.className = "interaction-setup-badge";
  setupBadge.textContent = item.setup.label;

  const ring = document.createElement("span");
  ring.className = "interaction-share-ring";
  ring.style.setProperty("--share-progress", `${Math.min(100, sharePercent)}%`);
  ring.setAttribute("aria-hidden", "true");
  const ringLabel = document.createElement("span");
  ringLabel.textContent = `${sharePercent.toFixed(1)}%`;
  ring.append(ringLabel);
  top.append(rank, setupBadge, ring);

  const id = document.createElement("code");
  id.className = "interaction-id";
  id.textContent = item.interaction_id;

  const countRow = document.createElement("span");
  countRow.className = "interaction-card-count-row";
  const countLabel = document.createElement("span");
  countLabel.className = "interaction-count-label";
  countLabel.textContent = "OCCURRENCES";
  const count = document.createElement("strong");
  count.className = "interaction-occurrences";
  count.textContent = numberFormat.format(item.occurrence_count);
  countRow.append(countLabel, count);

  const summary = document.createElement("span");
  summary.className = "interaction-card-description";
  summary.textContent = item.setup.description;

  card.append(top, id, summary, countRow);
  card.addEventListener("click", () => showInteractionDetails(item));
  return card;
}

function createGroupCard(item, index) {
  const card = document.createElement("article");
  card.className = "interaction-card group-card";
  card.dataset.setup = "other";

  const sharePercent = currentTotalClosures > 0
    ? (item.occurrence_count / currentTotalClosures) * 100
    : 0;
  card.style.animationDelay = `${Math.min(index, 20) * 16}ms`;

  const top = document.createElement("div");
  top.className = "interaction-card-top";

  const rank = document.createElement("span");
  rank.className = "interaction-rank";
  rank.textContent = `#${String(index + 1).padStart(2, "0")}`;

  const badge = document.createElement("span");
  badge.className = "interaction-setup-badge";
  badge.textContent = "INTERACTION GROUP";

  const ring = document.createElement("span");
  ring.className = "interaction-share-ring";
  ring.style.setProperty("--share-progress", `${Math.min(100, sharePercent)}%`);
  const ringLabel = document.createElement("span");
  ringLabel.textContent = `${sharePercent.toFixed(1)}%`;
  ring.append(ringLabel);
  top.append(rank, badge, ring);

  const name = document.createElement("code");
  name.className = "interaction-id group-name";
  name.textContent = item.group;

  const description = document.createElement("p");
  description.className = "interaction-card-description group-description";
  description.textContent = item.description || "Patterns assigned to this interaction group.";

  const countRow = document.createElement("div");
  countRow.className = "interaction-card-count-row";
  const countLabel = document.createElement("span");
  countLabel.className = "interaction-count-label";
  countLabel.textContent = "OCCURRENCES";
  const count = document.createElement("strong");
  count.className = "interaction-occurrences";
  count.textContent = numberFormat.format(item.occurrence_count);
  countRow.append(countLabel, count);

  card.append(top, name, description, countRow);
  return card;
}

function normalizeGroupRows(data) {
  const source = data.groups
    ?? data.interaction_groups
    ?? data.interaction_group_frequencies
    ?? data.group_frequencies
    ?? data.frequencies
    ?? data.group_counts
    ?? data.interactions
    ?? data.items
    ?? [];

  let entries;
  if (Array.isArray(source)) {
    entries = source;
  } else if (source && typeof source === "object") {
    entries = Object.entries(source);
  } else {
    entries = [];
  }

  const rows = entries.map((entry) => {
    if (Array.isArray(entry)) {
      return { group: entry[0], occurrence_count: entry[1] };
    }
    if (entry && typeof entry === "object") {
      return {
        group: entry.group
          ?? entry.group_name
          ?? entry.group_id
          ?? entry.interaction_group
          ?? entry.name,
        description: entry.description,
        occurrence_count: entry.occurrence_count
          ?? entry.count
          ?? entry.occurrences
          ?? entry.occurrence
          ?? entry.frequency
          ?? entry.total,
      };
    }
    return null;
  }).filter((item) => item?.group != null);

  return rows.map((item) => ({
    group: String(item.group),
    description: item.description ? String(item.description) : "",
    occurrence_count: Number(item.occurrence_count) || 0,
  })).sort((left, right) =>
    right.occurrence_count - left.occurrence_count || left.group.localeCompare(right.group),
  );
}

function renderGroups(data) {
  currentTotalClosures = Number(
    data.total_closures
      ?? data.total_occurrences
      ?? data.total_count
      ?? data.total,
  ) || 0;
  currentGroups = normalizeGroupRows(data);

  if (!currentTotalClosures) {
    currentTotalClosures = currentGroups.reduce(
      (total, item) => total + item.occurrence_count,
      0,
    );
  }

  totalClosuresElement.textContent = numberFormat.format(currentTotalClosures);
  uniqueCountLabel.textContent = "Unique groups";
  uniqueInteractionsElement.textContent = numberFormat.format(currentGroups.length);
  interactionCountElement.textContent = `${numberFormat.format(currentGroups.length)} groups`;
  interactionPanelTitle.textContent = "Observed interaction groups";
  interactionPanelDescription.textContent = "Grouped pattern occurrences ranked by frequency.";

  if (!currentGroups.length) {
    renderEmpty("No interaction groups found for these filters.");
    return;
  }

  const fragment = document.createDocumentFragment();
  currentGroups.forEach((item, index) => {
    fragment.append(createGroupCard(item, index));
  });
  interactionListElement.replaceChildren(fragment);
}

function decodeInteractionId(interactionId) {
  return interactionPatterns.decodeId(interactionId);
}

function makeComparisonRow(label, value) {
  const row = document.createElement("div");
  row.className = "comparison-row";

  const field = document.createElement("span");
  field.className = "comparison-field";
  field.textContent = label;

  const badge = document.createElement("span");
  badge.className = "comparison-value";
  badge.dataset.relation = RELATIONS[value].accent;
  badge.textContent = `${value} · ${RELATIONS[value].label}`;

  row.append(field, badge);
  return row;
}

function categoryFromBoundRelations(vsPreviousHigh, vsPreviousLow) {
  const pair = `${vsPreviousHigh}-${vsPreviousLow}`;
  return {
    "AB-AB": "above",
    "EQ-AB": "at-high",
    "BL-AB": "inside",
    "BL-EQ": "at-low",
    "BL-BL": "below",
  }[pair] ?? null;
}

function samplePrice(category) {
  return {
    above: 120,
    "at-high": 100,
    inside: 50,
    "at-low": 0,
    below: -20,
  }[category];
}

function relationTo(value, boundary) {
  if (value > boundary) return "AB";
  if (value < boundary) return "BL";
  return "EQ";
}

function buildIllustrativeCandle(interaction) {
  const openCategory = categoryFromBoundRelations(
    interaction.open_vs_previous_high,
    interaction.open_vs_previous_low,
  );
  const closeCategory = categoryFromBoundRelations(
    interaction.close_vs_previous_high,
    interaction.close_vs_previous_low,
  );
  if (!openCategory || !closeCategory) return null;

  const open = samplePrice(openCategory);
  const close = samplePrice(closeCategory);
  const topOfBody = Math.max(open, close);
  const bottomOfBody = Math.min(open, close);
  let high;
  let low;

  if (interaction.high_vs_previous_high === "AB") {
    high = Math.max(120, topOfBody) + 8;
  } else if (interaction.high_vs_previous_high === "EQ") {
    high = 100;
    if (topOfBody > high) return null;
  } else {
    if (topOfBody >= 100) return null;
    high = topOfBody + (100 - topOfBody) / 2;
  }

  if (interaction.low_vs_previous_low === "AB") {
    if (bottomOfBody <= 0) return null;
    low = bottomOfBody / 2;
  } else if (interaction.low_vs_previous_low === "EQ") {
    low = 0;
    if (bottomOfBody < low) return null;
  } else {
    low = Math.min(-12, bottomOfBody - 12);
  }

  const matches =
    relationTo(high, 100) === interaction.high_vs_previous_high &&
    relationTo(low, 0) === interaction.low_vs_previous_low &&
    relationTo(close, 100) === interaction.close_vs_previous_high &&
    relationTo(close, 0) === interaction.close_vs_previous_low &&
    relationTo(open, 100) === interaction.open_vs_previous_high &&
    relationTo(open, 0) === interaction.open_vs_previous_low &&
    low <= bottomOfBody && high >= topOfBody;

  return matches ? { open, high, low, close } : null;
}

function renderCandleSketch(interaction) {
  const current = buildIllustrativeCandle(interaction);
  if (!current) {
    sketchElement.replaceChildren();
    sketchElement.classList.add("is-omitted");
    sketchElement.textContent = "No consistent schematic candle could be drawn for this pattern.";
    sketchNote.textContent = "The six decoded relationships remain exact; no candle direction is inferred.";
    return;
  }

  sketchElement.classList.remove("is-omitted");
  const y = (price) => 190 - ((price + 40) / 180) * 140;
  const bodyTop = y(Math.max(current.open, current.close));
  const bodyBottom = y(Math.min(current.open, current.close));
  const bodyHeight = Math.max(3, bodyBottom - bodyTop);
  const openY = y(current.open);
  const closeY = y(current.close);

  sketchElement.innerHTML = `
    <svg class="sketch-svg" viewBox="0 0 480 242" role="img" aria-label="Neutral schematic showing the current candle against the previous high and low">
      <line class="sketch-level" x1="34" y1="${y(100)}" x2="426" y2="${y(100)}"></line>
      <line class="sketch-level" x1="34" y1="${y(0)}" x2="426" y2="${y(0)}"></line>
      <text class="sketch-level-label" x="36" y="${y(100) - 7}">PREVIOUS HIGH</text>
      <text class="sketch-level-label" x="36" y="${y(0) + 14}">PREVIOUS LOW</text>

      <line class="sketch-wick previous-wick" x1="132" y1="${y(100)}" x2="132" y2="${y(0)}"></line>
      <rect class="sketch-body previous-body" x="115" y="${y(65)}" width="34" height="${y(35) - y(65)}" rx="2"></rect>

      <line class="sketch-wick current-wick" x1="292" y1="${y(current.high)}" x2="292" y2="${y(current.low)}"></line>
      <rect class="sketch-body current-body" x="273" y="${bodyTop}" width="38" height="${bodyHeight}" rx="2"></rect>
      <line class="sketch-open-tick" x1="267" y1="${openY}" x2="291" y2="${openY}"></line>
      <line class="sketch-close-tick" x1="293" y1="${closeY}" x2="317" y2="${closeY}"></line>
      <text class="sketch-price-label" x="260" y="${openY + 3}" text-anchor="end">O</text>
      <text class="sketch-price-label" x="324" y="${closeY + 3}">C</text>

      <text class="sketch-candle-label" x="132" y="224" text-anchor="middle">PREVIOUS</text>
      <text class="sketch-candle-label" x="292" y="224" text-anchor="middle">CURRENT · NEUTRAL</text>
    </svg>`;
  sketchNote.textContent = "Schematic positions show the six stored comparisons. The neutral body does not encode candle color or wick proportions.";
}

function showInteractionDetails(item) {
  let interaction;
  try {
    interaction = decodeInteractionId(item.interaction_id);
  } catch (error) {
    setStatus(error instanceof Error ? error.message : String(error), "error");
    return;
  }

  const sharePercent = currentTotalClosures > 0
    ? (item.occurrence_count / currentTotalClosures) * 100
    : 0;
  modalTitle.textContent = item.setup.label;
  modalSubtitle.textContent =
    `${numberFormat.format(item.occurrence_count)} occurrences · ${sharePercent.toFixed(2)}% of selected closures · ${item.interaction_id}`;
  modalSetupSummary.textContent = item.setup.description;

  comparisonList.replaceChildren(
    ...INTERACTION_FIELDS.map(([label, key]) => makeComparisonRow(label, interaction[key])),
  );
  renderCandleSketch(interaction);
  interactionModal.showModal();
}

function updateSetupFilterCounts() {
  const totalByGroup = new Map(SETUP_FILTERS.map(({ key }) => [key, 0]));
  for (const item of currentItems) {
    totalByGroup.set(
      item.setup.group,
      (totalByGroup.get(item.setup.group) ?? 0) + item.occurrence_count,
    );
    totalByGroup.set(
      "ALL",
      (totalByGroup.get("ALL") ?? 0) + item.occurrence_count,
    );
  }

  setupFilters.querySelectorAll(".filter-chip").forEach((button) => {
    const count = totalByGroup.get(button.dataset.value) ?? 0;
    button.textContent = `${button.dataset.baseLabel} · ${numberFormat.format(count)}`;
  });
}

function renderCurrentItems() {
  const visibleItems = getVisibleItems();
  interactionCountElement.textContent = `${numberFormat.format(visibleItems.length)} patterns`;

  if (!visibleItems.length) {
    const label = SETUP_FILTERS.find(({ key }) => key === selectedSetup)?.label ?? "patterns";
    renderEmpty(`No ${label.toLowerCase()} found for these filters.`);
    return;
  }

  const fragment = document.createDocumentFragment();
  visibleItems.forEach((item, index) => {
    fragment.append(createInteractionCard(item, index));
  });
  interactionListElement.replaceChildren(fragment);
}

function renderInteractions(data) {
  currentTotalClosures = Number(data.total_closures) || 0;
  totalClosuresElement.textContent = numberFormat.format(currentTotalClosures);
  uniqueCountLabel.textContent = "Unique patterns";
  interactionPanelTitle.textContent = "Observed interaction patterns";
  interactionPanelDescription.textContent = "Categorical IDs ranked by occurrence.";

  const aggregated = new Map();
  for (const rawItem of data.interactions ?? []) {
    const interactionId = canonicalizeInteractionId(rawItem.interaction_id);
    const current = aggregated.get(interactionId);
    const count = Number(rawItem.occurrence_count) || 0;
    aggregated.set(interactionId, {
      interaction_id: interactionId,
      occurrence_count: (current?.occurrence_count ?? 0) + count,
    });
  }

  currentItems = [...aggregated.values()]
    .map((item) => ({ ...item, setup: setupForInteraction(item.interaction_id) }))
    .sort((left, right) => right.occurrence_count - left.occurrence_count);

  uniqueInteractionsElement.textContent = numberFormat.format(currentItems.length);
  updateSetupFilterCounts();
  renderCurrentItems();
}

async function loadInteractions() {
  requestController?.abort();
  requestController = new AbortController();

  const params = new URLSearchParams();
  const symbol = selectedValue("symbol");
  const timeframe = selectedValue("timeframe");
  if (symbol !== "ALL") params.set("symbol", symbol);
  if (timeframe !== "ALL") params.set("timeframe", timeframe);

  const endpoint = selectedView === "group" ? `${API_URL}/group` : API_URL;
  setupFilterGroup.hidden = selectedView === "group";

  refreshButton.disabled = true;
  setStatus(
    selectedView === "group" ? "Loading group counts…" : "Loading interaction counts…",
    "loading",
  );
  try {
    const data = await window.AlgoApi.getJson(`${endpoint}?${params}`, { signal: requestController.signal });

    if (selectedView === "group") {
      renderGroups(data);
    } else {
      renderInteractions(data);
    }
    const scope = [data.symbol, data.timeframe].filter(Boolean).join(" · ")
      || "all symbols and timeframes";
    const itemCount = selectedView === "group" ? currentGroups.length : currentItems.length;
    const itemType = selectedView === "group" ? "groups" : "patterns";
    setStatus(
      `${numberFormat.format(itemCount)} ${itemType} across ` +
        `${numberFormat.format(currentTotalClosures)} closures · ${scope}.`,
      "ready",
    );
  } catch (error) {
    if (error.name === "AbortError") return;
    currentItems = [];
    currentGroups = [];
    renderEmpty(error instanceof Error ? error.message : String(error));
    setStatus(error instanceof Error ? error.message : String(error), "error");
  } finally {
    refreshButton.disabled = false;
  }
}

initializeFilters();

for (const container of [symbolFilters, timeframeFilters]) {
  container.addEventListener("click", (event) => {
    const button = event.target.closest(".filter-chip");
    if (!button) return;
    selectFilter(button);
    loadInteractions();
  });
}

viewFilters.addEventListener("click", (event) => {
  const button = event.target.closest(".filter-chip");
  if (!button) return;
  selectFilter(button);
  selectedView = button.dataset.value;
  selectedSetup = "ALL";
  setupFilters.querySelectorAll(".filter-chip").forEach((candidate) => {
    candidate.setAttribute("aria-pressed", String(candidate.dataset.value === "ALL"));
  });
  loadInteractions();
});

setupFilters.addEventListener("click", (event) => {
  const button = event.target.closest(".filter-chip");
  if (!button) return;
  selectFilter(button);
  selectedSetup = button.dataset.value;
  renderCurrentItems();
});

refreshButton.addEventListener("click", loadInteractions);
modalCloseButton.addEventListener("click", () => interactionModal.close());
interactionModal.addEventListener("click", (event) => {
  if (event.target === interactionModal) interactionModal.close();
});
loadInteractions();
