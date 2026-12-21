const API_URL = window.ALGO_API_BASE_URL + "/api/candle-analysis";
const SYMBOLS = ["EURUSD", "GBPUSD", "USDJPY", "GBPJPY"];
const TIMEFRAMES = ["M1", "M15", "M30", "H1", "H4", "D1", "W1"];
const ACCENTS = ["blue", "mint", "violet", "amber"];
const interactionPatterns = window.InteractionPatterns;
const INTERACTION_FIELDS = [
  ["High vs previous high", "high_vs_previous_high"],
  ["Low vs previous low", "low_vs_previous_low"],
  ["Close vs previous high", "close_vs_previous_high"],
  ["Close vs previous low", "close_vs_previous_low"],
  ["Open vs previous high", "open_vs_previous_high"],
  ["Open vs previous low", "open_vs_previous_low"],
];

const symbolFilters = document.querySelector("#analysis-symbols");
const timeframeFilters = document.querySelector("#analysis-timeframes");
const compareFilters = document.querySelector("#analysis-compare-symbols");
const candleTimeInput = document.querySelector("#analysis-candle-time");
const latestButton = document.querySelector("#latest-candle-button");
const analyzeButton = document.querySelector("#analyze-candle-button");
const statusElement = document.querySelector("#analysis-status");
const emptyState = document.querySelector("#analysis-empty-state");
const resultsElement = document.querySelector("#analysis-results");

let selectedSymbol = "EURUSD";
let selectedTimeframe = "H1";
let selectedCompareSymbol = null;
let latestTimestamp = null;
let latestInputValue = null;
let activeController = null;
let activeRequestId = 0;

const nyDateTimeFormatter = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});
const nyDisplayFormatter = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  dateStyle: "medium",
  timeStyle: "short",
});
const numberFormat = new Intl.NumberFormat("en-US");

function setStatus(message, state = "idle") {
  statusElement.textContent = message;
  statusElement.dataset.state = state;
}

function addFilter(container, group, value, label, accent, selected = false) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "choice-button";
  button.dataset.group = group;
  button.dataset.value = value;
  button.dataset.accent = accent;
  button.setAttribute("aria-pressed", String(selected));
  button.textContent = label;
  container.append(button);
}

function initializeFilters() {
  SYMBOLS.forEach((symbol, index) => {
    addFilter(
      symbolFilters,
      "symbol",
      symbol,
      symbol,
      ACCENTS[index % ACCENTS.length],
      symbol === selectedSymbol,
    );
  });

  TIMEFRAMES.forEach((timeframe) => {
    addFilter(
      timeframeFilters,
      "timeframe",
      timeframe,
      timeframe,
      "cyan",
      timeframe === selectedTimeframe,
    );
  });

  addFilter(compareFilters, "compare", "NONE", "None", "blue", true);
  SYMBOLS.forEach((symbol, index) => {
    addFilter(
      compareFilters,
      "compare",
      symbol,
      symbol,
      ACCENTS[index % ACCENTS.length],
    );
  });
}

function updateFilterSelection() {
  symbolFilters.querySelectorAll(".choice-button").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.value === selectedSymbol));
  });
  timeframeFilters.querySelectorAll(".choice-button").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.value === selectedTimeframe));
  });
  compareFilters.querySelectorAll(".choice-button").forEach((button) => {
    const selectedValue = selectedCompareSymbol ?? "NONE";
    button.setAttribute("aria-pressed", String(button.dataset.value === selectedValue));
    const unavailable = button.dataset.value === selectedSymbol;
    button.disabled = unavailable;
    button.title = unavailable ? "Choose a different symbol to compare." : "";
  });
}

function clearCurrentResult(message = "Filters changed. Choose a time to load analysis.") {
  activeController?.abort();
  activeController = null;
  activeRequestId += 1;
  setBusy(false);
  latestTimestamp = null;
  latestInputValue = null;
  resultsElement.hidden = true;
  emptyState.hidden = false;
  setStatus(message, "idle");
}

function formatNyInput(timestamp) {
  const parts = Object.fromEntries(
    nyDateTimeFormatter.formatToParts(new Date(timestamp)).map(({ type, value }) => [type, value]),
  );
  return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`;
}

function getSelectedLocalTimestamp() {
  return candleTimeInput.value;
}

function toApiLocalTimestamp(value) {
  const match = /^(\d{4})-(\d{2})-(\d{2})T([01]\d|2[0-3]):([0-5]\d)$/.exec(value);
  if (!match) return null;

  const [, yearText, monthText, dayText, hourText, minuteText] = match;
  const year = Number(yearText);
  const month = Number(monthText);
  const day = Number(dayText);
  const dateCheck = new Date(Date.UTC(year, month - 1, day));
  if (
    dateCheck.getUTCFullYear() !== year
    || dateCheck.getUTCMonth() !== month - 1
    || dateCheck.getUTCDate() !== day
  ) {
    return null;
  }

  // FastAPI receives this as a naive New York wall time, matching the
  // analysis endpoint's existing handling for manually selected timestamps.
  return `${yearText}-${monthText}-${dayText}T${hourText}:${minuteText}:00`;
}

function formatNyDisplay(timestamp) {
  const date = new Date(timestamp);
  return Number.isNaN(date.getTime()) ? String(timestamp) : nyDisplayFormatter.format(date);
}

function beginRequest() {
  activeController?.abort();
  activeController = new AbortController();
  activeRequestId += 1;
  return { controller: activeController, id: activeRequestId };
}

function isCurrentRequest(id) {
  return id === activeRequestId;
}

async function fetchLatestCandle() {
  const { controller, id } = beginRequest();
  setBusy(true);
  setStatus(`Retrieving latest ${selectedSymbol} ${selectedTimeframe} candle…`, "loading");

  try {
    const params = new URLSearchParams({
      symbol: selectedSymbol,
      timeframe: selectedTimeframe,
    });
    const payload = await window.AlgoApi.getJson(`${API_URL}/latest?${params}`, {
      signal: controller.signal,
    });
    const timestamp = typeof payload === "string" ? payload : payload?.time;
    if (typeof timestamp !== "string" || Number.isNaN(new Date(timestamp).getTime())) {
      throw new Error("The latest-candle endpoint did not return a valid timestamp.");
    }
    if (!isCurrentRequest(id)) return;

    latestTimestamp = timestamp;
    const localParts = formatNyInput(timestamp);
    candleTimeInput.value = localParts;
    latestInputValue = getSelectedLocalTimestamp();

    // The latest button completes the full flow: fetch the latest available time, set the
    // timestamp control, then request analysis for that exact returned instant.
    await loadAnalysis(timestamp);
  } catch (error) {
    if (error.name === "AbortError" || !isCurrentRequest(id)) return;
    setStatus(error instanceof Error ? error.message : String(error), "error");
  } finally {
    if (isCurrentRequest(id)) setBusy(false);
  }
}

async function loadAnalysis(timestampOverride = null) {
  const localTimestamp = getSelectedLocalTimestamp();
  if (!timestampOverride && !localTimestamp) {
    setStatus("Choose a candle time or fetch the latest closed candle.", "error");
    candleTimeInput.focus();
    return;
  }

  let candleTimestamp = timestampOverride;
  if (!candleTimestamp && latestTimestamp && localTimestamp === latestInputValue) {
    candleTimestamp = latestTimestamp;
  } else if (!candleTimestamp) {
    candleTimestamp = toApiLocalTimestamp(localTimestamp);
    if (!candleTimestamp) {
      setStatus("Enter a valid New York date and time in 24-hour HH:mm format.", "error");
      candleTimeInput.focus();
      return;
    }
  }
  const { controller, id } = beginRequest();
  setBusy(true);
  setStatus(`Loading ${selectedSymbol} ${selectedTimeframe} analysis…`, "loading");

  try {
    const params = new URLSearchParams({
      timeframe: selectedTimeframe,
      left_symbol: selectedSymbol,
      candle_time: candleTimestamp,
    });
    if (selectedCompareSymbol) params.set("right_symbol", selectedCompareSymbol);

    const result = await window.AlgoApi.getJson(`${API_URL}?${params}`, {
      signal: controller.signal,
    });
    if (!isCurrentRequest(id)) return;

    renderAnalysis(result);
    setStatus("Candle analysis loaded", "success");
  } catch (error) {
    if (error.name === "AbortError" || !isCurrentRequest(id)) return;
    setStatus(error instanceof Error ? error.message : String(error), "error");
  } finally {
    if (isCurrentRequest(id)) setBusy(false);
  }
}

function setBusy(busy) {
  latestButton.disabled = busy;
  analyzeButton.disabled = busy;
  latestButton.classList.toggle("is-loading", busy && statusElement.dataset.state === "loading");
}

function makeNode(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function pricePrecision(symbol) {
  if (symbol.endsWith("JPY")) return 3;
  return 5;
}

function renderOhlc(container, candle, symbol) {
  const precision = pricePrecision(symbol);
  if (!candle || !Number.isFinite(Number(candle.open))) {
    container.replaceChildren(makeNode("p", "ohlc-missing", "Candle data unavailable."));
    return;
  }
  const values = [
    ["OPEN", candle.open, "open"],
    ["HIGH", candle.high, "high"],
    ["LOW", candle.low, "low"],
    ["CLOSE", candle.close, "close"],
  ];
  container.replaceChildren(...values.map(([label, value, kind]) => {
    const card = makeNode("div", `ohlc-value-card ohlc-${kind}`);
    card.append(
      makeNode("span", "ohlc-label", label),
      makeNode("strong", "ohlc-value", Number(value).toFixed(precision)),
    );
    return card;
  }));
}

function setCandleSummary(candle, symbol, timeSelector, ohlcSelector, spreadSelector) {
  const timeElement = document.querySelector(timeSelector);
  const container = document.querySelector(ohlcSelector);
  const spreadElement = document.querySelector(spreadSelector);
  timeElement.textContent = candle?.time ? formatNyDisplay(candle.time) : "Unavailable";
  renderOhlc(container, candle, symbol);
  spreadElement.textContent = candle && candle.spread !== undefined
    ? `Spread · ${candle.spread} points`
    : "Spread · unavailable";
}

const SVG_NS = "http://www.w3.org/2000/svg";

function svgElement(tag, attributes = {}) {
  const element = document.createElementNS(SVG_NS, tag);
  for (const [name, value] of Object.entries(attributes)) {
    element.setAttribute(name, String(value));
  }
  return element;
}

function svgText(svg, x, y, value, className = "") {
  const text = svgElement("text", { x, y, class: className });
  text.textContent = value;
  svg.append(text);
  return text;
}

function candleColor(candle) {
  return Number(candle.close) >= Number(candle.open) ? "#58d8b3" : "#f17e96";
}

function drawPriceCandle(svg, candle, x, scaleY, color, label) {
  const open = Number(candle.open);
  const close = Number(candle.close);
  const high = Number(candle.high);
  const low = Number(candle.low);
  const top = Math.min(scaleY(open), scaleY(close));
  const bodyHeight = Math.max(2, Math.abs(scaleY(open) - scaleY(close)));
  const width = 34;

  svg.append(
    svgElement("line", {
      x1: x, x2: x, y1: scaleY(high), y2: scaleY(low),
      stroke: color, "stroke-width": 2,
    }),
    svgElement("rect", {
      x: x - width / 2, y: top, width, height: bodyHeight,
      rx: 2, fill: color, "fill-opacity": .88,
    }),
    svgElement("line", {
      x1: x - width / 2 - 7, x2: x - width / 2, y1: scaleY(open), y2: scaleY(open),
      stroke: color, "stroke-width": 2,
    }),
    svgElement("line", {
      x1: x + width / 2, x2: x + width / 2 + 7, y1: scaleY(close), y2: scaleY(close),
      stroke: color, "stroke-width": 2,
    }),
  );
  svgText(svg, x, 209, label, "plot-x-label");
}

function renderInteractionPlot(previous, current, symbol) {
  const container = document.querySelector("#result-interaction-plot");
  if (!previous || !current) {
    container.replaceChildren(makeNode("p", "detail-empty", "Both current and previous candles are required to plot this interaction."));
    return;
  }

  const prices = [previous.high, previous.low, current.high, current.low].map(Number);
  if (!prices.every(Number.isFinite)) {
    container.replaceChildren(makeNode("p", "detail-empty", "Candle prices are unavailable."));
    return;
  }

  const width = 520;
  const top = 18;
  const bottom = 188;
  const minimum = Math.min(...prices);
  const maximum = Math.max(...prices);
  const spread = Math.max(maximum - minimum, 10 ** -pricePrecision(symbol));
  const paddedMinimum = minimum - spread * .1;
  const paddedMaximum = maximum + spread * .1;
  const scaleY = (price) => top + ((paddedMaximum - price) / (paddedMaximum - paddedMinimum)) * (bottom - top);
  const svg = svgElement("svg", {
    viewBox: `0 0 ${width} 220`,
    role: "img",
    "aria-label": `Previous and current ${symbol} candles with previous high and low marked`,
    preserveAspectRatio: "xMidYMid meet",
  });
  const precision = pricePrecision(symbol);
  const previousHighY = scaleY(Number(previous.high));
  const previousLowY = scaleY(Number(previous.low));

  for (let step = 0; step <= 4; step += 1) {
    const y = top + ((bottom - top) * step) / 4;
    const price = paddedMaximum - ((paddedMaximum - paddedMinimum) * step) / 4;
    svg.append(svgElement("line", {
      x1: 59, x2: 503, y1: y, y2: y,
      stroke: "rgba(142, 163, 193, .12)", "stroke-width": 1,
    }));
    svgText(svg, 3, y + 3, price.toFixed(precision), "plot-price-label");
  }

  for (const [y, text] of [[previousHighY, "PREV HIGH"], [previousLowY, "PREV LOW"]]) {
    svg.append(svgElement("line", {
      x1: 59, x2: 503, y1: y, y2: y,
      stroke: "#77a9de", "stroke-width": 1.2, "stroke-dasharray": "5 4", "stroke-opacity": .78,
    }));
    svgText(svg, 500, Math.max(12, Math.min(202, y - 4)), text, "plot-level-label");
  }

  drawPriceCandle(svg, previous, 178, scaleY, candleColor(previous), "PREVIOUS");
  drawPriceCandle(svg, current, 360, scaleY, candleColor(current), "CURRENT");
  container.replaceChildren(svg);
}

function renderProportionalCandle(container, parts, direction, className = "") {
  const upper = Math.max(0, Number(parts?.upper_wick ?? parts?.up) || 0);
  const body = Math.max(0, Number(parts?.body) || 0);
  const lower = Math.max(0, Number(parts?.lower_wick ?? parts?.down) || 0);
  const total = upper + body + lower;
  if (!total) {
    container.replaceChildren(makeNode("span", "detail-empty", "Shape unavailable."));
    return;
  }

  const svg = svgElement("svg", {
    viewBox: "0 0 100 100",
    class: `proportional-candle ${className}`.trim(),
    role: "img",
    "aria-label": `Candle shape: upper wick ${upper.toFixed(1)} percent, body ${body.toFixed(1)} percent, lower wick ${lower.toFixed(1)} percent`,
  });
  const totalHeight = 74;
  const yStart = 9;
  const upperHeight = (upper / total) * totalHeight;
  const bodyHeight = (body / total) * totalHeight;
  const lowerHeight = (lower / total) * totalHeight;
  const bodyTop = yStart + upperHeight;
  const bodyDrawHeight = Math.max(bodyHeight, 2);
  const color = direction === "CENTER"
    ? "#88baf1"
    : direction === "BEARISH" ? "#f17e96" : "#58d8b3";

  svg.append(
    svgElement("line", {
      x1: 50, x2: 50, y1: yStart, y2: yStart + totalHeight,
      stroke: color, "stroke-width": 3, "stroke-linecap": "round",
    }),
    svgElement("rect", {
      x: 34, y: bodyTop, width: 32, height: bodyDrawHeight,
      rx: 2, fill: color, "fill-opacity": .9,
    }),
  );
  container.replaceChildren(svg);
}

function relationLabel(value) {
  return ({ AB: "AB · Above", EQ: "EQ · Equal", BL: "BL · Below" })[value] || value || "—";
}

function renderInteraction(interaction) {
  const container = document.querySelector("#result-interaction");
  if (!interaction) {
    container.replaceChildren(makeNode("p", "detail-empty", "No interaction record was returned."));
    return;
  }

  container.replaceChildren(...INTERACTION_FIELDS.map(([label, key]) => {
    const row = makeNode("div", "interaction-value-row");
    row.append(
      makeNode("span", "interaction-value-label", label),
      makeNode("strong", `relation-value relation-${String(interaction[key]).toLowerCase()}`, relationLabel(interaction[key])),
    );
    return row;
  }));
}

function renderInteractionSummary(interaction) {
  const summary = document.querySelector("#result-pattern-summary");
  const labelElement = document.querySelector("#result-interaction-setup");
  const descriptionElement = document.querySelector("#result-interaction-description");
  const idElement = document.querySelector("#result-interaction-id");

  if (!interaction) {
    summary.dataset.setup = "unavailable";
    labelElement.textContent = "Interaction unavailable";
    descriptionElement.textContent = "No saved interaction was returned for this candle.";
    idElement.textContent = "—";
    return;
  }

  const interactionId = interaction.id || INTERACTION_FIELDS
    .map(([, key]) => interaction[key])
    .join("-");

  try {
    const pattern = interactionPatterns.classify(interactionId);
    summary.dataset.setup = pattern.key;
    labelElement.textContent = pattern.label;
    descriptionElement.textContent = pattern.description;
    idElement.textContent = pattern.id;
    idElement.title = "Six price relationships; direction is separate.";
  } catch (error) {
    summary.dataset.setup = "unavailable";
    labelElement.textContent = "Interaction pattern unavailable";
    descriptionElement.textContent = error instanceof Error
      ? error.message
      : "The saved interaction could not be decoded.";
    idElement.textContent = interactionId || "—";
  }
}

function renderGeometry(geometry) {
  const container = document.querySelector("#result-geometry");
  const idBadge = document.querySelector("#result-geometry-id");
  const sketch = document.querySelector("#result-geometry-sketch");
  if (!geometry) {
    idBadge.textContent = "Not saved";
    sketch.replaceChildren();
    container.replaceChildren(makeNode("p", "detail-empty", "No saved candle geometry for this closure."));
    return;
  }

  idBadge.textContent = geometry.id || geometry.direction || "—";
  idBadge.title = geometry.direction || "Candle geometry";
  renderProportionalCandle(sketch, geometry, geometry.direction, "geometry-candle-svg");
  const measurements = [
    ["Upper wick", geometry.upper_wick],
    ["Body", geometry.body],
    ["Lower wick", geometry.lower_wick],
  ];
  container.replaceChildren(...measurements.map(([label, value]) => {
    const numericValue = Math.max(0, Math.min(100, Number(value) || 0));
    const row = makeNode("div", "geometry-row");
    const meta = makeNode("div", "geometry-meta");
    meta.append(makeNode("span", "", label), makeNode("strong", "", `${numericValue}%`));
    const track = makeNode("span", "geometry-track");
    const fill = makeNode("span", "geometry-fill");
    fill.style.width = `${numericValue}%`;
    track.append(fill);
    row.append(meta, track);
    return row;
  }));
}

function normalizeClusterCenters(centers) {
  if (Array.isArray(centers)) {
    return centers.map((row, index) => ({ index, ...(Array.isArray(row)
      ? { up: row[0], body: row[1], down: row[2] }
      : row) }));
  }
  if (!centers || typeof centers !== "object") return [];

  // pandas split orientation: {columns, index, data}
  if (Array.isArray(centers.data) && Array.isArray(centers.columns)) {
    return centers.data.map((values, rowIndex) => ({
      index: centers.index?.[rowIndex] ?? rowIndex,
      ...Object.fromEntries(centers.columns.map((column, columnIndex) => [column, values[columnIndex]])),
    }));
  }

  // pandas records orientation or an indexed object of row objects.
  const keys = Object.keys(centers);
  const shapeKeys = ["up", "upper_wick", "body", "down", "lower_wick"];
  if (shapeKeys.some((key) => key in centers)) {
    const columnValues = Object.values(centers).filter((value) => value && typeof value === "object");
    if (columnValues.length && columnValues.every((value) => !Array.isArray(value))) {
      const indexes = [...new Set(columnValues.flatMap((column) => Object.keys(column)))];
      return indexes.map((index) => ({
        index,
        ...Object.fromEntries(shapeKeys.map((key) => [key, centers[key]?.[index] ?? centers[key]])),
      }));
    }
    return [{ index: 0, ...centers }];
  }

  return keys.map((index) => ({
    index,
    ...(centers[index] && typeof centers[index] === "object" ? centers[index] : {}),
  }));
}

function renderCluster(clusterData, geometry) {
  const classBadge = document.querySelector("#result-cluster-class");
  const assignment = document.querySelector("#result-cluster-assignment");
  const grid = document.querySelector("#result-cluster-centers");

  if (!clusterData || typeof clusterData !== "object") {
    classBadge.textContent = "Unavailable";
    assignment.replaceChildren(makeNode("p", "detail-empty", "No saved cluster assignment was returned for this candle."));
    grid.replaceChildren();
    return;
  }

  const assignedIndex = Number(clusterData.class);
  classBadge.textContent = Number.isFinite(assignedIndex) ? `CLUSTER ${assignedIndex}` : "Assigned";
  const assignmentCard = makeNode("div", "cluster-assignment-card");
  const candleSketch = makeNode("div", "cluster-assignment-candle");
  renderProportionalCandle(candleSketch, geometry || {}, geometry?.direction, "cluster-current-candle");
  const copy = makeNode("div", "cluster-assignment-copy");
  copy.append(
    makeNode("span", "cluster-assignment-label", "ASSIGNED SHAPE"),
    makeNode("strong", "", Number.isFinite(assignedIndex) ? `Cluster ${assignedIndex}` : "Cluster not specified"),
    makeNode("small", "", geometry?.id || "Geometry unavailable"),
  );
  assignmentCard.append(candleSketch, copy);
  assignment.replaceChildren(assignmentCard);

  const centers = normalizeClusterCenters(clusterData.centers);
  if (!centers.length) {
    grid.replaceChildren(makeNode("p", "detail-empty", "The API returned no serializable cluster centers."));
    return;
  }

  grid.replaceChildren(...centers.map((center, position) => {
    const index = Number(center.index ?? position);
    const active = Number.isFinite(assignedIndex) && index === assignedIndex;
    const card = makeNode("article", `cluster-center-card${active ? " is-assigned" : ""}`);
    const top = makeNode("div", "cluster-center-top");
    top.append(
      makeNode("strong", "", `C${index}`),
      makeNode("span", "", active ? "MATCH" : "CENTER"),
    );
    const visual = makeNode("div", "cluster-center-visual");
    renderProportionalCandle(visual, center, "CENTER", "cluster-center-candle");
    const metrics = makeNode("div", "cluster-center-metrics");
    for (const [label, value] of [
      ["UP", center.up ?? center.upper_wick],
      ["BODY", center.body],
      ["DOWN", center.down ?? center.lower_wick],
    ]) {
      const metric = makeNode("span", "");
      metric.append(makeNode("b", "", label), makeNode("strong", "", `${(Number(value) || 0).toFixed(1)}%`));
      metrics.append(metric);
    }
    card.append(top, visual, metrics);
    return card;
  }));
}

function renderRelationships(relationships) {
  const pairBadge = document.querySelector("#result-compare-pair");
  const container = document.querySelector("#result-relationships");
  const smt = relationships?.smt;
  const psp = relationships?.psp;
  pairBadge.textContent = relationships?.compare_symbol || "No comparison";

  const cards = [];
  for (const [label, record] of [["SMT", smt], ["PSP", psp]]) {
    const card = makeNode("div", `relationship-result-card${record ? " is-present" : ""}`);
    const top = makeNode("div", "relationship-result-top");
    top.append(
      makeNode("strong", "", label),
      makeNode("span", record ? "record-state present" : "record-state", record ? "Saved" : "None"),
    );
    card.append(top);
    if (record) {
      const flow = makeNode("div", "relationship-trend-flow");
      for (const [side, symbol, trend] of [
        ["LEFT", record.left_symbol, record.left_trend],
        ["RIGHT", record.right_symbol, record.right_trend],
      ]) {
        const trendCard = makeNode("div", `trend-chip trend-${String(trend || "none").toLowerCase()}`);
        const arrow = trend === "BULLISH" ? "↗" : trend === "BEARISH" ? "↘" : "→";
        trendCard.append(
          makeNode("span", "trend-side", side),
          makeNode("strong", "", `${symbol || "—"} ${arrow}`),
          makeNode("small", "", trend || "No trend"),
        );
        flow.append(trendCard);
      }
      card.append(flow);
      if (label === "SMT") {
        const highSignal = record.high || null;
        const lowSignal = record.low || null;

        if ((highSignal || lowSignal) && window.RelationshipVisuals) {
          const signalMap = makeNode("div", "relationship-signal-list");
          signalMap.append(window.RelationshipVisuals.createSmtVisual({
            leftSymbol: record.left_symbol,
            rightSymbol: record.right_symbol,
            leftTrend: record.left_trend,
            rightTrend: record.right_trend,
            high: highSignal,
            low: lowSignal,
          }));
          card.append(signalMap);
        } else if (highSignal || lowSignal) {
          const summary = [
            highSignal ? `${highSignal.diverging_symbol || "—"} swept previous high` : null,
            lowSignal ? `${lowSignal.diverging_symbol || "—"} swept previous low` : null,
          ].filter(Boolean).join(" · ");
          card.append(makeNode("p", "relationship-note", summary));
        } else if (record.manipulator) {
          // Keep old saved-analysis responses readable during API rollout.
          card.append(makeNode("p", "relationship-note", `Manipulator ${record.manipulator} · ${record.direction || "SMT"}`));
        }
      } else {
        if (label === "PSP" && window.RelationshipVisuals) {
          card.append(window.RelationshipVisuals.createPspVisual({
            leftSymbol: record.left_symbol,
            rightSymbol: record.right_symbol,
            leftTrend: record.left_trend,
            rightTrend: record.right_trend,
          }));
        }
        // The opposing candle directions are already shown by the trend chips and sketch.
      }
      if (record.time) {
        card.append(makeNode("time", "relationship-time", formatNyDisplay(record.time)));
      }
    } else {
      card.append(makeNode("p", "", `No ${label} record at this timestamp.`));
    }
    cards.push(card);
  }
  container.replaceChildren(...cards);
}

function formatCloseThrough(closeThrough, swept) {
  const threshold = swept === "previous_high" ? "previous high" : "previous low";
  if (closeThrough === true) {
    return `closed beyond ${threshold}`;
  }
  if (closeThrough === false) return `did not close beyond ${threshold}`;
  return "close unknown";
}

function renderMitigations(mitigations) {
  const container = document.querySelector("#result-mitigations");
  const count = Array.isArray(mitigations) ? mitigations.length : 0;

  document.querySelector("#result-mitigation-count").textContent =
    numberFormat.format(count);

  if (!count) {
    container.replaceChildren(makeNode(
      "p",
      "detail-empty mitigation-empty",
      "No saved POI mitigation events in this candle window.",
    ));
    return;
  }

  container.replaceChildren(...mitigations.map((event, index) => {
    const card = makeNode("article", "mitigation-result-card");
    card.style.animationDelay = `${Math.min(index, 12) * 18}ms`;

    const header = makeNode("div", "mitigation-result-header");
    const typeBlock = makeNode("div", "mitigation-type-block");
    typeBlock.append(
      makeNode("strong", "mitigation-type", event.type || "POI"),
      makeNode(
        "span",
        "mitigation-source",
        `${event.poi_timeframe || "—"} · ${event.level_or_zone || "POI"}`,
      ),
    );
    header.append(
      typeBlock,
      makeNode("span", "mitigation-poi-id", `#${event.poi_id ?? "—"}`),
    );

    const times = makeNode("div", "mitigation-times");
    const formed = makeNode("div", "mitigation-time-cell");
    formed.append(
      makeNode("span", "", "FORMED"),
      makeNode("strong", "", formatNyDisplay(event.poi_time)),
    );

    const touched = makeNode("div", "mitigation-time-cell touched-time");
    touched.append(
      makeNode("span", "", "TOUCHED"),
      makeNode("strong", "", formatNyDisplay(event.mitigated_at)),
    );
    times.append(formed, touched);

    const respected = event.is_respected;
    const statusClass = respected === true
      ? "is-respected"
      : respected === false ? "is-disrespected" : "is-unknown";
    const statusText = respected === true
      ? "Respected"
      : respected === false ? "Disrespected" : "Unknown reaction";
    const respectStatus = makeNode(
      "div",
      `previous-event-reaction ${statusClass}`,
      statusText,
    );

    const reaction = makeNode("div", "reaction-grid");
    for (const [field, value] of Object.entries(event.reaction || {})) {
      const item = makeNode("div", "reaction-item");
      const label = field
        .replace(/^candle_/, "")
        .replace(/_vs_poi_/g, " vs POI ")
        .replaceAll("_", " ");

      item.append(
        makeNode("span", "", label),
        makeNode(
          "strong",
          `relation-value relation-${String(value).toLowerCase()}`,
          relationLabel(value),
        ),
      );
      reaction.append(item);
    }

    card.append(header, times, respectStatus, reaction);
    return card;
  }));
}

function renderPreviousCandleEvents(events, symbol) {
  const container = document.querySelector("#result-prev-candle-events");
  const count = Array.isArray(events) ? events.length : 0;
  document.querySelector("#result-prev-candle-event-count").textContent = numberFormat.format(count);

  if (!count) {
    container.replaceChildren(makeNode(
      "p",
      "detail-empty previous-event-empty",
      "No previous-candle sweep events in this candle window.",
    ));
    return;
  }

  container.replaceChildren(...events.map((event, index) => {
    const card = makeNode("article", "previous-event-result-card");
    card.style.animationDelay = `${Math.min(index, 12) * 18}ms`;

    const pivot = String(event.pivot || "").toUpperCase();
    const pivotLabel = pivot === "HIGH"
      ? "Previous high swept"
      : pivot === "LOW" ? "Previous low swept" : "Previous level swept";
    const header = makeNode("div", "previous-event-header");
    const source = makeNode("div", "previous-event-source");
    source.append(
      makeNode("strong", "previous-event-pivot", pivotLabel),
      makeNode(
        "span",
        "previous-event-timeframe",
        `${event.source_timeframe || "—"} · ${pivot || "PIVOT"}`,
      ),
    );

    const rawLevel = event.level;
    const level = rawLevel !== null && rawLevel !== undefined
      ? Number(rawLevel)
      : Number.NaN;
    const levelText = Number.isFinite(level)
      ? level.toFixed(pricePrecision(symbol))
      : "—";
    header.append(source, makeNode("span", "previous-event-level", levelText));

    const times = makeNode("div", "previous-event-times");
    const sourceTime = makeNode("div", "previous-event-time-cell");
    sourceTime.append(
      makeNode("span", "", "SOURCE CANDLE"),
      makeNode("strong", "", event.source_time ? formatNyDisplay(event.source_time) : "—"),
    );
    const interactionTime = makeNode("div", "previous-event-time-cell interaction-time");
    interactionTime.append(
      makeNode("span", "", "M1 INTERACTION"),
      makeNode("strong", "", event.interaction_time ? formatNyDisplay(event.interaction_time) : "—"),
    );
    times.append(sourceTime, interactionTime);

    const respected = event.is_respected;
    const reactionClass = respected === true
      ? "is-respected"
      : respected === false ? "is-disrespected" : "is-unknown";
    const reactionText = respected === true
      ? "Respected"
      : respected === false ? "Disrespected" : "Unknown reaction";
    const reaction = makeNode(
      "div",
      `previous-event-reaction ${reactionClass}`,
      reactionText,
    );

    card.append(header, times, reaction);
    return card;
  }));
}

function renderAnalysis(result) {
  const symbol = result.left_symbol || selectedSymbol;
  const timeframe = result.timeframe || selectedTimeframe;
  document.querySelector("#result-market-title").textContent = `${symbol} · ${timeframe}`;
  document.querySelector("#result-market-time").textContent = formatNyDisplay(result.time || result.candle?.time);
  renderInteractionSummary(result.interaction);

  setCandleSummary(
    result.candle,
    symbol,
    "#result-current-time",
    "#result-current-ohlc",
    "#result-current-spread",
  );
  setCandleSummary(
    result.prev_candle,
    symbol,
    "#result-previous-time",
    "#result-previous-ohlc",
    "#result-previous-spread",
  );
  renderInteractionPlot(result.prev_candle, result.candle, symbol);
  renderInteraction(result.interaction);
  renderGeometry(result.geometry);
  renderRelationships(result.relationships);
  renderCluster(result.cluster_data, result.geometry);
  renderMitigations(result.poi_mitigations);
  renderPreviousCandleEvents(result.prev_candle_events, symbol);

  emptyState.hidden = true;
  resultsElement.hidden = false;
}

function handleFilterClick(event) {
  const button = event.target.closest(".choice-button");
  if (!button || button.disabled) return;

  if (button.dataset.group === "symbol") {
    selectedSymbol = button.dataset.value;
    if (selectedCompareSymbol === selectedSymbol) selectedCompareSymbol = null;
  } else if (button.dataset.group === "timeframe") {
    selectedTimeframe = button.dataset.value;
  } else if (button.dataset.group === "compare") {
    selectedCompareSymbol = button.dataset.value === "NONE" ? null : button.dataset.value;
  }

  updateFilterSelection();
  clearCurrentResult();
}

document.addEventListener("click", handleFilterClick);
function invalidateLatestTimestampIfEdited() {
  if (getSelectedLocalTimestamp() !== latestInputValue) {
    latestTimestamp = null;
    latestInputValue = null;
  }
}

candleTimeInput.addEventListener("input", invalidateLatestTimestampIfEdited);
latestButton.addEventListener("click", fetchLatestCandle);
analyzeButton.addEventListener("click", () => loadAnalysis());
candleTimeInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter") loadAnalysis();
});

initializeFilters();
updateFilterSelection();
