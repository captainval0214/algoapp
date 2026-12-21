const API_BASE_URL = window.ALGO_API_BASE_URL;
const SYMBOLS = ["EURUSD", "GBPUSD", "USDJPY", "GBPJPY"];
const TIMEFRAMES = ["M1", "M15", "M30", "H1", "H4", "D1", "W1"];
const RESULT_LIMIT = 200;
const numberFormat = new Intl.NumberFormat("en-US");
const nyTimeFormat = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  dateStyle: "medium",
  timeStyle: "short",
});

const leftOptions = document.querySelector("#left-symbol-options");
const rightOptions = document.querySelector("#right-symbol-options");
const timeframeOptions = document.querySelector("#relationship-timeframes");
const statusPill = document.querySelector("#relationship-status");
const refreshButton = document.querySelector("#refresh-relationship-summary");
const recordsContainer = document.querySelector("#relationship-records");
const relationshipTabs = document.querySelector(".relationship-tabbar");
let selectedLeft = "EURUSD";
let selectedRight = "GBPUSD";
let selectedTimeframe = "M30";
let selectedView = "all";
let visibleRecords = [];
let totalRows = 0;
let requestNumber = 0;
let activeRequest;

function setStatus(message, state = "idle") {
  statusPill.textContent = message;
  statusPill.dataset.state = state;
}

function addChoice(container, value, selected, group, onSelect, index = 0) {
  const accents = ["blue", "mint", "violet", "amber"];
  const button = document.createElement("button");
  button.type = "button";
  button.className = "choice-button";
  button.dataset.value = value;
  button.dataset.accent = group === "timeframe" ? "cyan" : accents[index % accents.length];
  button.setAttribute("aria-pressed", String(selected));
  button.textContent = value;
  button.addEventListener("click", () => onSelect(value));
  container.append(button);
}

function updateFilterButtons() {
  leftOptions.querySelectorAll(".choice-button").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.value === selectedLeft));
  });
  rightOptions.querySelectorAll(".choice-button").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.value === selectedRight));
  });
  timeframeOptions.querySelectorAll(".choice-button").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.value === selectedTimeframe));
  });
}

function initializeFilters() {
  SYMBOLS.forEach((symbol, index) => {
    addChoice(leftOptions, symbol, symbol === selectedLeft, "symbol", (value) => {
      if (value === selectedRight) {
        setStatus("The left and right symbols must be different.", "error");
        return;
      }
      selectedLeft = value;
      updateFilterButtons();
      loadRelationshipData();
    }, index);

    addChoice(rightOptions, symbol, symbol === selectedRight, "symbol", (value) => {
      if (value === selectedLeft) {
        setStatus("The left and right symbols must be different.", "error");
        return;
      }
      selectedRight = value;
      updateFilterButtons();
      loadRelationshipData();
    }, index);
  });

  TIMEFRAMES.forEach((timeframe) => {
    addChoice(timeframeOptions, timeframe, timeframe === selectedTimeframe, "timeframe", (value) => {
      selectedTimeframe = value;
      updateFilterButtons();
      loadRelationshipData();
    });
  });
}

function formatTime(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : nyTimeFormat.format(date);
}

function makeRelationshipCard(event, index) {
  const card = document.createElement("article");
  const hasSmt = rowHasSmt(event);
  const hasPsp = rowHasPsp(event);
  card.className = `relationship-row-card${hasSmt && hasPsp ? " is-confluence" : ""}`;
  card.style.animationDelay = `${Math.min(index, 12) * 16}ms`;

  const header = document.createElement("div");
  header.className = "relationship-row-header";
  const timeBlock = document.createElement("div");
  timeBlock.className = "relationship-row-time";
  const time = document.createElement("time");
  time.dateTime = event.time || "";
  time.textContent = formatTime(event.time);
  const pair = document.createElement("span");
  pair.className = "relationship-row-pair";
  pair.textContent = `${event.left_symbol || selectedLeft} / ${event.right_symbol || selectedRight}`;
  timeBlock.append(time, pair);

  const badges = document.createElement("div");
  badges.className = "relationship-row-badges";
  if (hasSmt && hasPsp) badges.append(makeBadge("CONFLUENCE", "confluence"));
  if (hasSmt) badges.append(makeBadge("SMT", "smt"));
  if (hasPsp) badges.append(makeBadge("PSP", "psp"));
  header.append(timeBlock, badges);
  card.append(header);

  const trendline = document.createElement("div");
  trendline.className = "relationship-row-trends";
  trendline.append(
    makeTrendPill(event.left_symbol || selectedLeft, event.left_trend),
    makeTrendPill(event.right_symbol || selectedRight, event.right_trend),
  );
  card.append(trendline);

  const visuals = document.createElement("div");
  visuals.className = "relationship-row-visuals";
  if (window.RelationshipVisuals) {
    const highSignal = event.high_smt === true || event.high_smt_symbol
      ? {
          diverging_symbol: event.high_smt_symbol,
          close_through: event.high_smt_close_through,
        }
      : null;
    const lowSignal = event.low_smt === true || event.low_smt_symbol
      ? {
          diverging_symbol: event.low_smt_symbol,
          close_through: event.low_smt_close_through,
        }
      : null;
    if (highSignal || lowSignal) {
      visuals.append(window.RelationshipVisuals.createSmtVisual({
        leftSymbol: event.left_symbol || selectedLeft,
        rightSymbol: event.right_symbol || selectedRight,
        leftTrend: event.left_trend,
        rightTrend: event.right_trend,
        high: highSignal,
        low: lowSignal,
      }));
    }
    if (hasPsp) {
      visuals.append(window.RelationshipVisuals.createPspVisual({
        leftSymbol: event.left_symbol || selectedLeft,
        rightSymbol: event.right_symbol || selectedRight,
        leftTrend: event.left_trend,
        rightTrend: event.right_trend,
      }));
    }
  }

  if (hasSmt && hasPsp) {
    visuals.classList.add("has-smt", "has-psp");
  } else if (hasSmt) {
    visuals.classList.add("has-only-smt");
  } else if (hasPsp) {
    visuals.classList.add("has-only-psp");
  }

  if (visuals.childElementCount) {
    card.append(visuals);
  } else if (hasSmt && event.manipulator) {
    const legacyNote = document.createElement("p");
    legacyNote.className = "relationship-legacy-note";
    legacyNote.textContent = `Legacy SMT record · manipulator ${event.manipulator} · ${event.direction || "direction unavailable"}`;
    card.append(legacyNote);
  }
  return card;
}

function makeBadge(label, kind) {
  const badge = document.createElement("span");
  badge.className = `relationship-badge is-${kind}`;
  badge.textContent = label;
  return badge;
}

function makeTrendPill(symbol, trend) {
  const pill = document.createElement("span");
  const normalizedTrend = String(trend || "NONE").toLowerCase();
  pill.className = `relationship-trend-pill trend-${normalizedTrend}`;
  const arrow = trend === "BULLISH" ? "↗" : trend === "BEARISH" ? "↘" : "→";
  pill.textContent = `${symbol} ${arrow} ${trend || "NONE"}`;
  return pill;
}

function rowHasSmt(record) {
  return Boolean(
    record.has_smt === true
    || record.high_smt === true
    || record.low_smt === true
    || record.high_smt_symbol
    || record.low_smt_symbol
    || record.manipulator,
  );
}

function rowHasPsp(record) {
  if (typeof record.has_psp === "boolean") return record.has_psp;
  return Boolean(
    record.left_trend
    && record.right_trend
    && record.left_trend !== "NONE"
    && record.right_trend !== "NONE"
    && record.left_trend !== record.right_trend,
  );
}

function normalizeRelationshipEvents(data) {
  if (Array.isArray(data.records)) {
    const fetchedRecords = data.records.map((record) => ({
      ...record,
      left_symbol: record.left_symbol || data.left_symbol || selectedLeft,
      right_symbol: record.right_symbol || data.right_symbol || selectedRight,
    }));
    const records = fetchedRecords
      .filter((record) => rowHasSmt(record) || rowHasPsp(record))
      .sort((left, right) => new Date(right.time) - new Date(left.time));

    return {
      records,
      fetchedRowCount: fetchedRecords.length,
      rowCount: Number.isFinite(data.total) ? data.total : records.length,
    };
  }

  // Merge legacy event arrays by timestamp for a consistent one-row-per-candle view.
  const legacyRows = new Map();
  for (const event of data.smts || []) {
    const row = legacyRows.get(event.time) || { time: event.time };
    Object.assign(row, event, { has_smt: true });
    legacyRows.set(event.time, row);
  }
  for (const event of data.psps || []) {
    const row = legacyRows.get(event.time) || { time: event.time };
    Object.assign(row, event, { has_psp: true });
    legacyRows.set(event.time, row);
  }
  const records = [...legacyRows.values()].sort(
    (left, right) => new Date(right.time) - new Date(left.time),
  );
  return {
    records,
    fetchedRowCount: records.length,
    rowCount: records.length,
  };
}

function getRecordsForView(records, view) {
  if (view === "confluence") return records.filter((record) => rowHasSmt(record) && rowHasPsp(record));
  if (view === "smt") return records.filter(rowHasSmt);
  if (view === "psp") return records.filter(rowHasPsp);
  return records;
}

function updateTabCounts(records) {
  document.querySelector("#tab-count-all").textContent = numberFormat.format(records.length);
  document.querySelector("#tab-count-confluence").textContent =
    numberFormat.format(records.filter((record) => rowHasSmt(record) && rowHasPsp(record)).length);
  document.querySelector("#tab-count-smt").textContent =
    numberFormat.format(records.filter(rowHasSmt).length);
  document.querySelector("#tab-count-psp").textContent =
    numberFormat.format(records.filter(rowHasPsp).length);
}

function renderCurrentView() {
  const records = getRecordsForView(visibleRecords, selectedView);
  document.querySelector("#relationship-row-count").textContent =
    `${numberFormat.format(records.length)} shown`;
  if (!records.length) {
    const empty = document.createElement("p");
    empty.className = "module-empty";
    empty.textContent = selectedView === "confluence"
      ? "No timestamps in the loaded range contain both SMT and PSP."
      : selectedView === "smt"
        ? "No SMT timestamps in the loaded range."
        : selectedView === "psp"
          ? "No PSP timestamps in the loaded range."
              : "No recent pair timestamps contain SMT or PSP.";
    recordsContainer.replaceChildren(empty);
    return;
  }
  recordsContainer.replaceChildren(...records.map(makeRelationshipCard));
}

function selectRelationshipView(view) {
  selectedView = view;
  relationshipTabs.querySelectorAll(".relationship-tab").forEach((tab) => {
    const active = tab.dataset.view === view;
    tab.classList.toggle("is-active", active);
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    if (active) recordsContainer.setAttribute("aria-labelledby", tab.id);
  });
  renderCurrentView();
}

async function refreshSummary() {
  refreshButton.disabled = true;
  try {
    const data = await window.AlgoApi.getJson(`${API_BASE_URL}/api/relationships/summary`);
    document.querySelector("#stored-relationships").textContent =
      numberFormat.format(data.stored_records ?? 0);
  } catch (error) {
    setStatus(error instanceof Error ? error.message : String(error), "error");
  } finally {
    refreshButton.disabled = false;
  }
}

async function loadRelationshipData() {
  const currentRequest = ++requestNumber;
  activeRequest?.abort();
  activeRequest = new AbortController();

  const params = new URLSearchParams({
    left_symbol: selectedLeft,
    right_symbol: selectedRight,
    timeframe: selectedTimeframe,
    limit: String(RESULT_LIMIT),
  });
  setStatus(`Loading ${selectedLeft} / ${selectedRight} · ${selectedTimeframe}…`, "loading");

  try {
    const data = await window.AlgoApi.getJson(
      `${API_BASE_URL}/api/relationships/data?${params}`,
      { signal: activeRequest.signal },
    );
    if (currentRequest !== requestNumber) return;

    const result = normalizeRelationshipEvents(data);
    visibleRecords = result.records;
    totalRows = result.rowCount;
    const smtRows = visibleRecords.filter(rowHasSmt).length;
    const pspRows = visibleRecords.filter(rowHasPsp).length;
    document.querySelector("#smt-total").textContent = numberFormat.format(smtRows);
    document.querySelector("#psp-total").textContent = numberFormat.format(pspRows);
    updateTabCounts(visibleRecords);
    renderCurrentView();
    setStatus(
      `Showing ${numberFormat.format(visibleRecords.length)} event rows · ${numberFormat.format(result.fetchedRowCount)} loaded · ${numberFormat.format(totalRows)} matching events stored`,
      "success",
    );
  } catch (error) {
    if (error.name === "AbortError") return;
    setStatus(error instanceof Error ? error.message : String(error), "error");
  }
}

initializeFilters();
relationshipTabs.addEventListener("click", (event) => {
  const tab = event.target.closest(".relationship-tab");
  if (tab) selectRelationshipView(tab.dataset.view);
});
relationshipTabs.addEventListener("keydown", (event) => {
  if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
  const tabs = [...relationshipTabs.querySelectorAll(".relationship-tab")];
  const currentIndex = tabs.findIndex((tab) => tab.dataset.view === selectedView);
  const nextIndex = event.key === "Home"
    ? 0
    : event.key === "End"
      ? tabs.length - 1
      : (currentIndex + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
  event.preventDefault();
  const nextTab = tabs[nextIndex];
  selectRelationshipView(nextTab.dataset.view);
  nextTab.focus();
});
selectRelationshipView(selectedView);
refreshButton.addEventListener("click", () => {
  refreshSummary();
  loadRelationshipData();
});
refreshSummary();
loadRelationshipData();
