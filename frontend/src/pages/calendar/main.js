const API_BASE_URL = window.ALGO_API_BASE_URL;
const status = document.querySelector("#calendar-status");
const body = document.querySelector("#calendar-events");
const fromInput = document.querySelector("#calendar-from");
const toInput = document.querySelector("#calendar-to");
const currencyInput = document.querySelector("#calendar-currency");
const impactInput = document.querySelector("#calendar-impact");
const searchInput = document.querySelector("#calendar-search");
let allEvents = [];

function setStatus(message, state = "idle") {
  status.textContent = message;
  status.dataset.state = state;
}
function node(tag, className, text) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (text !== undefined) item.textContent = text;
  return item;
}
function nyParts(value) {
  const date = new Date(value);
  return {
    day: new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", year: "numeric", month: "short", day: "2-digit" }).format(date),
    time: new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(date),
    utc: new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(date)
  };
}
function showEmpty(message) {
  const row = document.createElement("tr");
  const cell = node("td", "calendar-empty", message);
  cell.colSpan = 6;
  row.append(cell);
  body.replaceChildren(row);
}
function render() {
  const start = fromInput.value;
  const end = toInput.value;
  const currency = currencyInput.value;
  const impact = impactInput.value;
  const search = searchInput.value.trim().toLocaleLowerCase();
  const events = allEvents.filter((event) => {
    const day = event.datetime_ny.slice(0, 10);
    return (!start || day >= start) && (!end || day <= end)
      && (currency === "ALL" || event.currency === currency)
      && (impact === "ALL" || event.impact === impact)
      && (!search || `${event.event} ${event.currency}`.toLocaleLowerCase().includes(search));
  });
  document.querySelector("#calendar-count").textContent = events.length.toLocaleString("en-US");
  document.querySelector("#calendar-high-count").textContent = events.filter((event) => event.impact === "High").length.toLocaleString("en-US");
  if (!events.length) {
    showEmpty("No events match these filters.");
    return;
  }
  const rows = events.map((event) => {
    const time = nyParts(event.datetime_ny);
    const row = document.createElement("tr");
    row.append(node("td", "calendar-date", time.day));
    row.append(node("td", "calendar-time", time.time));
    row.append(node("td", "calendar-currency", event.currency));
    const impactCell = document.createElement("td");
    impactCell.append(node("span", `calendar-impact impact-${event.impact.toLowerCase()}`, event.impact));
    row.append(impactCell);
    row.append(node("td", "calendar-event-name", event.event));
    row.append(node("td", "calendar-utc", time.utc));
    return row;
  });
  body.replaceChildren(...rows);
}
async function loadCalendar() {
  setStatus("Loading supplied calendar snapshot…", "loading");
  try {
    const result = await window.AlgoApi.getJson(`${API_BASE_URL}/api/calendar`);
    allEvents = Array.isArray(result.events) ? result.events : [];
    [...new Set(allEvents.map((event) => event.currency))].sort()
      .forEach((currency) => currencyInput.append(node("option", "", currency)));
    if (result.available_from) {
      fromInput.min = result.available_from;
      fromInput.value = result.available_from;
    }
    if (result.available_to) {
      fromInput.max = result.available_to;
      toInput.min = result.available_from || "";
      toInput.max = result.available_to;
      toInput.value = result.available_to;
      document.querySelector("#calendar-coverage").textContent = `${result.available_from} – ${result.available_to}`;
    } else {
      document.querySelector("#calendar-coverage").textContent = "No data";
    }
    document.querySelector("#calendar-source").textContent = `Source: ${result.source || "CSV snapshot"}`;
    render();
    setStatus(`${allEvents.length.toLocaleString("en-US")} supplied events loaded · New York time`, "success");
  } catch (error) {
    showEmpty(error instanceof Error ? error.message : String(error));
    setStatus(error instanceof Error ? error.message : String(error), "error");
  }
}
[fromInput, toInput, currencyInput, impactInput].forEach((control) => control.addEventListener("change", render));
searchInput.addEventListener("input", render);
document.querySelector("#calendar-reset").addEventListener("click", () => {
  fromInput.value = fromInput.min || "";
  toInput.value = toInput.max || "";
  currencyInput.value = "ALL";
  impactInput.value = "ALL";
  searchInput.value = "";
  render();
});
loadCalendar();
