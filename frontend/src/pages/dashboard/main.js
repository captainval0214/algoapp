const API_BASE_URL = window.ALGO_API_BASE_URL;

const statusElement = document.querySelector("#dashboard-status");
const updatedElement = document.querySelector("#dashboard-updated");
const refreshButton = document.querySelector("#refresh-dashboard");
const databaseCardsElement = document.querySelector("#database-cards");
const databaseModal = document.querySelector("#database-modal");
const databaseModalTitle = document.querySelector("#database-modal-title");
const databaseModalSummary = document.querySelector("#database-modal-summary");
const databaseModalTables = document.querySelector("#database-modal-tables");
const closeDatabaseModalButton = document.querySelector("#close-database-modal");

const TIMEFRAME_ORDER = ["M1", "M15", "M30", "H1", "H4", "D1", "W1"];
const timeframeOrder = new Map(
  TIMEFRAME_ORDER.map((timeframe, index) => [timeframe, index])
);
const DATABASE_DESCRIPTIONS = {
  "Candle shapes": "Reusable candle geometry signatures.",
  "Candle closures": "Candle-to-candle interaction records.",
  "Time cache": "Processing cursors by symbol and timeframe.",
  "Entries and orders": "CISD entries and risk/reward orders.",
  CISDs: "Detected delivery shifts and their rally candles.",
  "Candle relationships": "SMT and PSP pair observations.",
  POIs: "Order blocks, gaps, and liquidity levels.",
  "POI mitigations": "First M1 touch records for POIs."
};

const groupedNumberFormatter = new Intl.NumberFormat("en-US");
const compactNumberFormatter = new Intl.NumberFormat("en-US", {
  notation: "compact",
  compactDisplay: "short",
  maximumFractionDigits: 1
});

const nyFormatter = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  month: "short",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23"
});

function formatDate(value) {
  if (!value) return "—";

  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? String(value)
    : nyFormatter.format(date);
}

function formatCount(value, compact = false) {
  if (value === null || value === undefined || value === "") return "—";

  const number = Number(value);
  if (!Number.isFinite(number)) return String(value);

  return (compact ? compactNumberFormatter : groupedNumberFormatter)
    .format(number);
}

function appendTextElement(parent, tagName, text, className = "") {
  const element = document.createElement(tagName);
  if (className) element.className = className;
  element.textContent =
    text === null || text === undefined ? "—" : String(text);
  parent.append(element);
  return element;
}

function renderTimeCache(records) {
  const container = document.querySelector("#time-cache-groups");
  container.replaceChildren();

  if (!records.length) {
    appendTextElement(
      container,
      "p",
      "No cached bars have been recorded.",
      "empty-state"
    );
    return;
  }

  const groups = new Map();

  for (const record of records) {
    if (!groups.has(record.symbol)) groups.set(record.symbol, []);
    groups.get(record.symbol).push(record);
  }

  const symbols = [...groups.keys()].sort((left, right) =>
    left.localeCompare(right)
  );

  for (const symbol of symbols) {
    const items = groups.get(symbol).sort((left, right) =>
      (timeframeOrder.get(left.timeframe) ?? Number.MAX_SAFE_INTEGER) -
      (timeframeOrder.get(right.timeframe) ?? Number.MAX_SAFE_INTEGER)
    );

    const card = document.createElement("article");
    card.className = "cache-symbol-card";
    card.dataset.symbol = symbol;

    const header = document.createElement("div");
    header.className = "cache-symbol-header";
    appendTextElement(header, "h3", symbol);
    appendTextElement(
      header,
      "span",
      items.length + " TF" + (items.length === 1 ? "" : "s"),
      "cache-symbol-count"
    );

    const heading = document.createElement("div");
    heading.className = "cache-column-head";
    appendTextElement(heading, "span", "Timeframe");
    appendTextElement(heading, "span", "Last closed");
    appendTextElement(heading, "span", "Next bar");

    const rows = document.createElement("div");
    rows.className = "cache-rows";

    for (const item of items) {
      const row = document.createElement("div");
      row.className = "cache-row";
      appendTextElement(row, "span", item.timeframe, "cache-timeframe");
      appendTextElement(row, "span", formatDate(item.last_time));
      appendTextElement(row, "span", formatDate(item.next_time));
      rows.append(row);
    }

    card.append(header, heading, rows);
    container.append(card);
  }
}

function renderDatabaseCards(databases) {
  databaseCardsElement.replaceChildren();

  if (!databases.length) {
    appendTextElement(
      databaseCardsElement,
      "p",
      "No database statistics were returned.",
      "empty-state"
    );
    return;
  }

  databases.forEach((database) => {
    const card = document.createElement("button");
    card.type = "button";
    card.className = "database-card";
    card.setAttribute("aria-haspopup", "dialog");
    card.setAttribute("aria-label", "Inspect " + database.name + " database");

    const content = document.createElement("span");
    content.className = "database-card-content";

    const kicker = document.createElement("span");
    kicker.className = "database-card-kicker";
    kicker.textContent = "DATA STORE";

    appendTextElement(content, "h3", database.name, "database-card-name");
    appendTextElement(
      content,
      "p",
      DATABASE_DESCRIPTIONS[database.name] || "Stored application data and schema.",
      "database-card-description"
    );

    const footer = document.createElement("span");
    footer.className = "database-card-footer";

    const recordCount = document.createElement("span");
    recordCount.className = "database-card-records";
    appendTextElement(
      recordCount,
      "strong",
      formatCount(database.record_count, true)
    );
    appendTextElement(recordCount, "small", "records");

    const inspect = document.createElement("span");
    inspect.className = "database-card-inspect";
    inspect.textContent = "Inspect schema ↗";

    footer.append(recordCount, inspect);
    content.prepend(kicker);
    content.append(footer);
    card.append(content);

    card.addEventListener("click", () => openDatabaseModal(database));
    databaseCardsElement.append(card);
  });
}

function makeModalMetric(label, value) {
  const metric = document.createElement("div");
  metric.className = "database-modal-metric";

  appendTextElement(metric, "strong", formatCount(value));
  appendTextElement(metric, "span", label);

  return metric;
}

function getColumnConstraints(column) {
  const constraints = [];

  if (column.primary_key_position) {
    constraints.push(
      column.primary_key_position > 1
        ? "PK " + column.primary_key_position
        : "PRIMARY KEY"
    );
  }
  if (column.not_null) constraints.push("NOT NULL");
  if (column.default_value !== null && column.default_value !== undefined) {
    constraints.push("DEFAULT " + column.default_value);
  }

  return constraints.length ? constraints.join(" · ") : "—";
}

function renderDatabaseModal(database) {
  databaseModalTitle.textContent = database.name;
  databaseModalSummary.replaceChildren();
  databaseModalSummary.append(
    makeModalMetric("Tables", database.table_count),
    makeModalMetric("Columns", database.column_count),
    makeModalMetric("Records", database.record_count)
  );

  databaseModalTables.replaceChildren();
  const tables = Array.isArray(database.tables) ? database.tables : [];

  if (!tables.length) {
    appendTextElement(
      databaseModalTables,
      "p",
      "No tables are present in this database.",
      "empty-state"
    );
    return;
  }

  tables.forEach((table, tableIndex) => {
    const tableDetails = document.createElement("details");
    tableDetails.className = "database-table-card";
    tableDetails.open = true;
    tableDetails.style.setProperty("--table-index", tableIndex);

    const summary = document.createElement("summary");
    appendTextElement(summary, "strong", table.name);
    appendTextElement(
      summary,
      "span",
      formatCount(table.row_count) + " rows  ·  " +
        formatCount(table.column_count) + " columns"
    );

    const columns = Array.isArray(table.columns) ? table.columns : [];
    const columnList = document.createElement("div");
    columnList.className = "database-column-list";

    const header = document.createElement("div");
    header.className = "database-column-row database-column-header";
    appendTextElement(header, "span", "Column");
    appendTextElement(header, "span", "Type");
    appendTextElement(header, "span", "Constraints");
    columnList.append(header);

    columns.forEach((column, columnIndex) => {
      const row = document.createElement("div");
      row.className = "database-column-row";
      row.style.setProperty("--column-index", columnIndex);

      appendTextElement(row, "code", column.name);
      appendTextElement(row, "span", column.data_type || "—");
      appendTextElement(
        row,
        "span",
        getColumnConstraints(column),
        "database-column-constraints"
      );

      columnList.append(row);
    });

    tableDetails.append(summary, columnList);
    databaseModalTables.append(tableDetails);
  });
}

function openDatabaseModal(database) {
  renderDatabaseModal(database);
  if (!databaseModal.open) databaseModal.showModal();
}

function closeDatabaseModal() {
  if (!databaseModal.open) return;

  databaseModal.classList.add("is-closing");
  window.setTimeout(() => {
    databaseModal.close();
    databaseModal.classList.remove("is-closing");
  }, 140);
}

function renderDashboard(result) {
  const summary = result.summary || {};
  const cacheRecords = Array.isArray(result.time_cache)
    ? result.time_cache
    : [];
  const databases = Array.isArray(result.databases)
    ? result.databases
    : [];

  document.querySelector("#stat-symbols").textContent =
    formatCount(summary.symbol_count);
  document.querySelector("#stat-cache-streams").textContent =
    formatCount(summary.cache_stream_count);
  document.querySelector("#stat-databases").textContent =
    formatCount(summary.database_count);

  const recordStat = document.querySelector("#stat-records");
  recordStat.textContent = formatCount(summary.record_count, true);
  recordStat.title = formatCount(summary.record_count);

  document.querySelector("#cache-count").textContent =
    formatCount(cacheRecords.length) + " streams";
  document.querySelector("#database-count").textContent =
    formatCount(databases.length);

  renderTimeCache(cacheRecords);
  renderDatabaseCards(databases);

  statusElement.textContent = "Dashboard data loaded.";
  updatedElement.textContent =
    "Updated " + formatDate(result.generated_at);
}

async function loadDashboard() {
  refreshButton.disabled = true;
  statusElement.textContent = "Loading dashboard data…";

  try {
    const result = await window.AlgoApi.getJson(API_BASE_URL + "/api/dashboard");

    renderDashboard(result);
  } catch (error) {
    statusElement.textContent =
      "Dashboard data is unavailable: " +
      (error.message || String(error));
  } finally {
    refreshButton.disabled = false;
  }
}

closeDatabaseModalButton.addEventListener("click", closeDatabaseModal);
databaseModal.addEventListener("click", (event) => {
  if (event.target === databaseModal) closeDatabaseModal();
});
databaseModal.addEventListener("cancel", (event) => {
  event.preventDefault();
  closeDatabaseModal();
});

refreshButton.addEventListener("click", loadDashboard);

document.addEventListener("DOMContentLoaded", loadDashboard);