const API_BASE_URL = window.ALGO_API_BASE_URL;
const PAGE_SIZE = 100;

const startInput = document.querySelector("#filter-start");
const endInput = document.querySelector("#filter-end");
const symbolFilters = document.querySelector("#symbol-filters");
const timeframeFilters = document.querySelector("#timeframe-filters");
const typeFilters = document.querySelector("#type-filters");
const loadButton = document.querySelector("#load-events");
const eventListElement = document.querySelector("#event-list");
const detailsElement = document.querySelector("#event-details");
const detailCaption = document.querySelector("#detail-caption");
const statusElement = document.querySelector("#mitigation-status");
const totalElement = document.querySelector("#total-events");
const pageEventsElement = document.querySelector("#page-events");
const pageLabel = document.querySelector("#page-label");
const previousButton = document.querySelector("#previous-page");
const nextButton = document.querySelector("#next-page");

const numberFormat = new Intl.NumberFormat("en-US");
const nyDateTime = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  month: "short",
  day: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23"
});

let currentOffset = 0;
let currentTotal = 0;

const SYMBOLS = ["EURUSD", "GBPUSD", "USDJPY", "GBPJPY"];
const TIMEFRAMES = ["M1", "M15", "M30", "H1", "H4", "D1", "W1"];
const POI_TYPES = [
  ["OB", "OB", "blue"], ["FVG", "FVG", "mint"], ["IFVG", "IFVG", "violet"],
  ["SWING_HIGH", "Swing H", "amber"], ["SWING_LOW", "Swing L", "amber"],
  ["DAILY_HIGH", "Daily H", "gold"], ["DAILY_LOW", "Daily L", "gold"],
  ["WEEKLY_HIGH", "Weekly H", "gold"], ["WEEKLY_LOW", "Weekly L", "gold"],
  ["ASIA_KZ_HIGH", "Asia H", "teal"], ["ASIA_KZ_LOW", "Asia L", "teal"],
  ["LONDON_KZ_HIGH", "London H", "blue"], ["LONDON_KZ_LOW", "London L", "blue"],
  ["NY_AM_KZ_HIGH", "NY AM H", "violet"], ["NY_AM_KZ_LOW", "NY AM L", "violet"],
  ["LDN_CLOSE_KZ_HIGH", "LDN close H", "mint"], ["LDN_CLOSE_KZ_LOW", "LDN close L", "mint"]
];

function createFilterChip(container, group, value, label, accent, selected = false) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "filter-chip";
  button.dataset.group = group;
  button.dataset.value = value;
  button.dataset.accent = accent;
  button.setAttribute("aria-pressed", String(selected));
  button.textContent = label;
  container.append(button);
}

function buildFilters() {
  SYMBOLS.forEach((symbol) => {
    createFilterChip(symbolFilters, "symbol", symbol, symbol, "blue", symbol === "EURUSD");
  });
  createFilterChip(timeframeFilters, "timeframe", "ALL", "All", "cyan", true);
  TIMEFRAMES.forEach((timeframe) => {
    createFilterChip(timeframeFilters, "timeframe", timeframe, timeframe, "cyan");
  });
  createFilterChip(typeFilters, "type", "ALL", "All", "blue", true);
  POI_TYPES.forEach(([value, label, accent]) => {
    createFilterChip(typeFilters, "type", value, label, accent);
  });
}

function selectedFilter(group) {
  return document.querySelector(`.filter-chip[data-group="${group}"][aria-pressed="true"]`)?.dataset.value;
}

function setFilterSelection(button) {
  const group = button.dataset.group;
  document.querySelectorAll(`.filter-chip[data-group="${group}"]`).forEach((chip) => {
    chip.setAttribute("aria-pressed", String(chip === button));
  });
}

function toNewYorkInput(date) {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-US", {
      timeZone: "America/New_York",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23"
    }).formatToParts(date).map(({ type, value }) => [type, value])
  );
  return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`;
}

function setDefaultDates() {
  const now = new Date();
  startInput.value = toNewYorkInput(new Date(now.getTime() - 30 * 86400000));
  endInput.value = toNewYorkInput(now);
}

function addText(parent, tag, value, className = "") {
  const element = document.createElement(tag);
  if (className) element.className = className;
  element.textContent = value === null || value === undefined || value === ""
    ? "—"
    : String(value);
  parent.append(element);
  return element;
}

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? String(value) : nyDateTime.format(date);
}

function formatPrice(value) {
  if (value === null || value === undefined) return "—";
  const symbol = selectedFilter("symbol") || "EURUSD";
  const digits = symbol.endsWith("JPY") ? 3 : 5;
  return Number(value).toFixed(digits);
}

function renderEmpty(message) {
  eventListElement.replaceChildren();
  addText(eventListElement, "p", message, "event-empty-state");
}

function renderDetails(event) {
  detailsElement.replaceChildren();
  if (!event) {
    detailCaption.textContent = "Select an event to inspect it.";
    addText(detailsElement, "p", "Event details will appear here.", "empty-state");
    return;
  }

  detailCaption.textContent = `${event.poi_type} · ${event.poi_timeframe}`;
  const range = document.createElement("div");
  range.className = "detail-range";
  const hasRange = event.low_price !== null && event.low_price !== undefined
    && event.high_price !== null && event.high_price !== undefined;
  addText(range, "span", hasRange && event.low_price === event.high_price
    ? "Mitigated level"
    : "POI price range", "detail-label");
  addText(range, "strong", !hasRange
    ? "Unavailable"
    : event.low_price === event.high_price
      ? formatPrice(event.high_price)
      : `${formatPrice(event.low_price)} — ${formatPrice(event.high_price)}`);
  detailsElement.append(range);

  if (event.source_candle) {
    const sourceCard = document.createElement("section");
    sourceCard.className = "source-candle-card";
    const sourceHeading = document.createElement("div");
    sourceHeading.className = "source-candle-heading";
    addText(sourceHeading, "strong", `${event.poi_timeframe} source candle`);
    addText(sourceHeading, "span", formatDate(event.source_candle.time));
    sourceCard.append(sourceHeading);

    const ohlc = document.createElement("div");
    ohlc.className = "source-ohlc-grid";
    for (const [label, key] of [["O", "open"], ["H", "high"], ["L", "low"], ["C", "close"]]) {
      const value = document.createElement("div");
      value.className = `source-ohlc-value ohlc-${label.toLowerCase()}`;
      addText(value, "span", label);
      addText(value, "strong", formatPrice(event.source_candle[key]));
      ohlc.append(value);
    }
    sourceCard.append(ohlc);
    detailsElement.append(sourceCard);
  } else {
    addText(detailsElement, "p", "Source timeframe candle is unavailable for this event.", "source-candle-missing");
  }

  const fields = [
    ["Mitigation candle", formatDate(event.candle_time)],
    ["POI formed", formatDate(event.poi_start_time)],
    ["POI confirmed", formatDate(event.poi_end_time)],
    ["Direction", event.trend || "Unavailable"],
    ["POI ID", `#${event.poi_id}`],
    ["Symbol", event.symbol],
    ["Source timeframe", event.poi_timeframe],
    ["POI type", event.poi_type],
    ["Distance", event.distance]
  ];

  if (event.open_price !== null && event.open_price !== undefined) {
    fields.push(["Open", formatPrice(event.open_price)]);
  }
  if (event.close_price !== null && event.close_price !== undefined) {
    fields.push(["Close", formatPrice(event.close_price)]);
  }
  if (!event.poi_found) {
    fields.push(["POI record", "The linked POI row is no longer available"]);
  }

  const grid = document.createElement("dl");
  grid.className = "detail-grid";
  for (const [label, value] of fields) {
    const item = document.createElement("div");
    item.className = "detail-item";
    addText(item, "dt", label);
    addText(item, "dd", value);
    grid.append(item);
  }
  detailsElement.append(grid);
}

function renderEvents(events) {
  if (!events.length) {
    renderEmpty("No mitigation events match these filters.");
    renderDetails(null);
    return;
  }

  eventListElement.replaceChildren();
  events.forEach((event, index) => {
    const card = document.createElement("button");
    card.type = "button";
    card.className = "event-card";
    card.dataset.direction = (event.trend || "none").toLowerCase();
    card.style.animationDelay = `${Math.min(index, 12) * 18}ms`;
    card.setAttribute("aria-pressed", String(index === 0));
    card.setAttribute(
      "aria-label",
      `${event.poi_type.replaceAll("_", " ")} ${event.poi_timeframe} mitigated ${formatDate(event.candle_time)}`
    );

    const top = document.createElement("span");
    top.className = "event-card-top";
    const type = document.createElement("strong");
    type.className = "event-card-type";
    type.textContent = event.poi_type.replaceAll("_", " ");
    const timeframe = document.createElement("span");
    timeframe.className = "event-card-timeframe";
    timeframe.textContent = event.poi_timeframe;
    const direction = document.createElement("span");
    direction.className = `event-card-direction ${event.trend === "BULLISH" ? "bullish" : event.trend === "BEARISH" ? "bearish" : "neutral"}`;
    direction.textContent = event.trend || "—";
    top.append(type, timeframe, direction);

    const bottom = document.createElement("span");
    bottom.className = "event-card-bottom";
    const timestamp = document.createElement("span");
    timestamp.className = "event-card-time";
    timestamp.textContent = formatDate(event.candle_time);
    const price = document.createElement("span");
    price.className = "event-card-price";
    price.textContent = event.low_price === null || event.low_price === undefined
      ? "POI unavailable"
      : event.low_price === event.high_price
        ? formatPrice(event.high_price)
        : `${formatPrice(event.low_price)} — ${formatPrice(event.high_price)}`;
    const id = document.createElement("span");
    id.className = "event-card-id";
    id.textContent = `#${event.poi_id}`;
    bottom.append(timestamp, price, id);

    card.append(top, bottom);

    const selectRow = () => {
      eventListElement.querySelectorAll(".event-card").forEach((candidate) => {
        candidate.setAttribute("aria-pressed", String(candidate === card));
      });
      renderDetails(event);
    };
    card.addEventListener("click", selectRow);
    eventListElement.append(card);
  });
  renderDetails(events[0]);
}

function updatePagination() {
  const page = Math.floor(currentOffset / PAGE_SIZE) + 1;
  const pages = Math.max(1, Math.ceil(currentTotal / PAGE_SIZE));
  pageLabel.textContent = `Page ${page} of ${pages}`;
  previousButton.disabled = currentOffset <= 0;
  nextButton.disabled = currentOffset + PAGE_SIZE >= currentTotal;
}

async function loadEvents({ resetOffset = false } = {}) {
  if (resetOffset) currentOffset = 0;
  const params = new URLSearchParams({
    symbol: selectedFilter("symbol") || "EURUSD",
    start_time: startInput.value,
    end_time: endInput.value,
    limit: String(PAGE_SIZE),
    offset: String(currentOffset)
  });
  const selectedTimeframe = selectedFilter("timeframe");
  const selectedType = selectedFilter("type");
  if (selectedTimeframe && selectedTimeframe !== "ALL") {
    params.set("poi_timeframe", selectedTimeframe);
  }
  if (selectedType && selectedType !== "ALL") {
    params.set("poi_type", selectedType);
  }

  loadButton.disabled = true;
  statusElement.textContent = "Loading saved mitigation events…";
  try {
    const result = await window.AlgoApi.getJson(`${API_BASE_URL}/api/mitigations?${params}`);

    currentTotal = result.total;
    totalElement.textContent = numberFormat.format(result.total);
    pageEventsElement.textContent = numberFormat.format(result.events.length);
    renderEvents(result.events);
    updatePagination();
    statusElement.textContent = result.total
      ? `Showing ${currentOffset + 1}–${Math.min(currentOffset + result.events.length, result.total)} of ${numberFormat.format(result.total)} saved events.`
      : "No saved mitigation events match the selected range.";
  } catch (error) {
    renderEmpty(error instanceof Error ? error.message : String(error));
    renderDetails(null);
    currentTotal = 0;
    totalElement.textContent = "0";
    pageEventsElement.textContent = "0";
    updatePagination();
    statusElement.textContent = error instanceof Error ? error.message : String(error);
  } finally {
    loadButton.disabled = false;
  }
}

buildFilters();
setDefaultDates();
document.querySelectorAll(".filter-chip-grid").forEach((container) => {
  container.addEventListener("click", (event) => {
    const button = event.target.closest(".filter-chip");
    if (button) setFilterSelection(button);
  });
});
loadButton.addEventListener("click", () => loadEvents({ resetOffset: true }));
previousButton.addEventListener("click", () => {
  currentOffset = Math.max(0, currentOffset - PAGE_SIZE);
  loadEvents();
});
nextButton.addEventListener("click", () => {
  if (currentOffset + PAGE_SIZE < currentTotal) currentOffset += PAGE_SIZE;
  loadEvents();
});
loadEvents({ resetOffset: true });
