import * as LightweightCharts from "lightweight-charts";

const API_BASE_URL = window.ALGO_API_BASE_URL;
const chartContainer = document.querySelector("#viz-chart");
const statusElement = document.querySelector("#viz-status");
const summaryElement = document.querySelector("#viz-summary");
const timeframeContainer = document.querySelector("#chart-timeframes");
const poiTimeframeContainer = document.querySelector("#poi-timeframes");
const poiTypeContainer = document.querySelector("#poi-types");
let chartLibrary = null;

const TIMEFRAMES = ["M15", "M30", "H1", "H4", "D1", "W1"];
const POI_TYPES = [
  ["OB", "OB", "blue", "Order block"],
  ["FVG", "FVG", "cyan", "Fair value gap"],
  ["SUPPLY", "Supply", "amber", "Supply zone"],
  ["DEMAND", "Demand", "teal", "Demand zone"],
  ["SWING_HIGH", "Swing H", "amber", "Swing high"],
  ["SWING_LOW", "Swing L", "amber", "Swing low"],
  ["ASIA_KZ", "Asia", "teal", "Asia killzone range"],
  ["LONDON_KZ", "London", "blue", "London killzone range"],
  ["NY_AM_KZ", "NY AM", "violet", "New York AM killzone range"],
  ["LDN_CLOSE_KZ", "LDN Close", "cyan", "London close killzone range"]
];
const KILLZONE_POI_TYPES = {
  ASIA_KZ: ["ASIA_KZ_HIGH", "ASIA_KZ_LOW"],
  LONDON_KZ: ["LONDON_KZ_HIGH", "LONDON_KZ_LOW"],
  NY_AM_KZ: ["NY_AM_KZ_HIGH", "NY_AM_KZ_LOW"],
  LDN_CLOSE_KZ: ["LDN_CLOSE_KZ_HIGH", "LDN_CLOSE_KZ_LOW"]
};
const MAX_POIS_TO_DRAW = 80;
const POI_ZONE_CANDLE_COUNT = 2;
const TIMEFRAME_SECONDS = {
  M15: 900,
  M30: 1800,
  H1: 3600,
  H4: 14400,
  D1: 86400,
  W1: 604800
};
const INITIAL_VISIBLE_CANDLES = 200;

const nyFormatter = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  month: "short",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23"
});


function toNyInputValue(date) {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23"
  }).formatToParts(date);
  const values = Object.fromEntries(parts.map((part) => [part.type, part.value]));
  return `${values.year}-${values.month}-${values.day}T${values.hour}:${values.minute}`;
}


function buildFilters() {
  for (const timeframe of TIMEFRAMES) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "viz-timeframe-card";
    button.dataset.timeframe = timeframe;
    button.setAttribute("aria-pressed", String(timeframe === "M15"));
    if (timeframe === "M15") button.classList.add("is-selected");
    button.textContent = timeframe;
    timeframeContainer.append(button);
  }

  for (const timeframe of ["CHART", ...TIMEFRAMES]) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "viz-filter-card";
    button.dataset.filterGroup = "poi-timeframe";
    button.dataset.value = timeframe;
    button.dataset.accent = "blue";
    const followsChartTimeframe = timeframe === "CHART";
    button.setAttribute("aria-pressed", String(followsChartTimeframe));
    button.classList.toggle("is-selected", followsChartTimeframe);
    button.textContent = timeframe === "CHART" ? "Chart TF" : timeframe;
    button.title = timeframe === "CHART" ? "Use the chart timeframe" : `${timeframe} POIs`;
    poiTimeframeContainer.append(button);
  }

  for (const [value, label, accent, description] of POI_TYPES) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "viz-filter-card";
    button.dataset.filterGroup = "poi-type";
    button.dataset.value = value;
    button.dataset.accent = accent;
    button.setAttribute("aria-pressed", "false");
    button.textContent = label;
    button.title = description;
    button.setAttribute("aria-label", description);
    poiTypeContainer.append(button);
  }
}


function selectedValues(name) {
  return [...document.querySelectorAll(
    `.viz-filter-card[data-filter-group="${name}"][aria-pressed="true"]`
  )].map((button) => button.dataset.value);
}


function expandPoiTypes(selectedTypes) {
  return [...new Set(selectedTypes.flatMap((type) =>
    KILLZONE_POI_TYPES[type] ?? [type]
  ))];
}


function selectedSymbol() {
  return document.querySelector(".viz-symbol-card.is-selected")?.dataset.symbol;
}


function selectedTimeframe() {
  return document.querySelector(".viz-timeframe-card.is-selected")?.dataset.timeframe;
}


function setPressed(button, pressed) {
  button.setAttribute("aria-pressed", String(pressed));
  button.classList.toggle("is-selected", pressed);
}


function setExclusiveSelection(container, selector, selectedButton) {
  container.querySelectorAll(selector).forEach((button) => {
    setPressed(button, button === selectedButton);
  });
}


const now = new Date();

document.querySelector("#viz-start-date").value = toNyInputValue(
  new Date(now.getTime() - 30 * 24 * 60 * 60 * 1000)
);
buildFilters();

let chart;
let candleSeries;
let cisdCanvas;
let cisdContext;
let loadedSeriesKey = null;
let activePricePrecision = 5;
let visibleCisds = [];
let visiblePois = [];
let visibleKillzones = [];
let chartCandleTimes = [];
let chartLastCandleTime = null;
let cisdRenderQueued = false;

function formatPrice(price) {
  return Number.isFinite(price)
    ? price.toFixed(activePricePrecision)
    : String(price);
}

function initializeChart() {
  chartLibrary = LightweightCharts;
  if (!chartLibrary) {
    statusElement.textContent =
      "The chart library did not load. Check your internet connection and refresh.";
    return false;
  }

  chart = chartLibrary.createChart(chartContainer, {
    autoSize: true,
    layout: {
      background: { type: "solid", color: "#070c15" },
      textColor: "#c8d7eb"
    },
    crosshair: {
      mode: chartLibrary.CrosshairMode.Normal
    },
    grid: {
      vertLines: { color: "#18253a" },
      horzLines: { color: "#18253a" }
    },
    rightPriceScale: {
      borderColor: "#26364c",
      minimumWidth: 90,
      scaleMargins: { top: 0.06, bottom: 0.06 },
      entireTextOnly: true,
      ticksVisible: true,
      mode: chartLibrary.PriceScaleMode.Normal
    },
    timeScale: {
      timeVisible: true,
      tickMarkFormatter: (time) =>
        nyFormatter.format(new Date(Number(time) * 1000))
    },
    localization: {
      timeFormatter: (time) =>
        nyFormatter.format(new Date(Number(time) * 1000)),
      priceFormatter: formatPrice
    }
  });

  const priceFormat = getForexPriceFormat(
    selectedSymbol()
  );
  activePricePrecision = priceFormat.precision;
  candleSeries = chart.addSeries(chartLibrary.CandlestickSeries, {
    upColor: "#089981",
    downColor: "#f23645",
    wickUpColor: "#089981",
    wickDownColor: "#f23645",
    borderVisible: false,
    priceFormat
  });
  chartContainer.style.position = "relative";
  cisdCanvas = document.createElement("canvas");
  cisdCanvas.setAttribute("aria-hidden", "true");
  Object.assign(cisdCanvas.style, {
    position: "absolute",
    inset: "0",
    zIndex: "5",
    width: "100%",
    height: "100%",
    pointerEvents: "none"
  });
  chartContainer.append(cisdCanvas);
  cisdContext = cisdCanvas.getContext("2d");

  chart.subscribeCrosshairMove(updateHoveredCandle);
  chart.timeScale().subscribeVisibleLogicalRangeChange(scheduleOverlayRender);
  new ResizeObserver(scheduleOverlayRender).observe(chartContainer);
  chartContainer.addEventListener("pointerup", scheduleOverlayRender);
  return true;
}


function updateHoveredCandle(param) {
  if (!param || !param.time || !candleSeries) {
    summaryElement.textContent = "Move the pointer over a candle to see its OHLC values.";
    return;
  }

  const candle = param.seriesData.get(candleSeries);
  if (!candle || !Number.isFinite(candle.open) || !Number.isFinite(candle.high) ||
      !Number.isFinite(candle.low) || !Number.isFinite(candle.close)) {
    summaryElement.textContent = "";
    return;
  }

  summaryElement.textContent =
    `O ${formatPrice(candle.open)}  H ${formatPrice(candle.high)}  ` +
    `L ${formatPrice(candle.low)}  C ${formatPrice(candle.close)}`;
}

function scheduleOverlayRender() {
  if (cisdRenderQueued) return;
  cisdRenderQueued = true;
  requestAnimationFrame(() => {
    cisdRenderQueued = false;
    renderChartOverlays();
  });
}


function timeCoordinate(time) {
  const timeScale = chart.timeScale();
  const exactCoordinate = timeScale.timeToCoordinate(time);
  if (exactCoordinate !== null) return exactCoordinate;
  if (!chartCandleTimes.length) return null;

  let low = 0;
  let high = chartCandleTimes.length;
  while (low < high) {
    const middle = (low + high) >> 1;
    if (chartCandleTimes[middle] < time) low = middle + 1;
    else high = middle;
  }

  if (low >= chartCandleTimes.length) return null;
  return timeScale.timeToCoordinate(chartCandleTimes[low]);
}


function renderChartOverlays() {
  if (!cisdCanvas || !cisdContext || !chart || !candleSeries) return;

  const width = chartContainer.clientWidth;
  const height = chartContainer.clientHeight;
  if (!width || !height) return;

  const pixelRatio = window.devicePixelRatio || 1;
  const canvasWidth = Math.round(width * pixelRatio);
  const canvasHeight = Math.round(height * pixelRatio);
  if (cisdCanvas.width !== canvasWidth || cisdCanvas.height !== canvasHeight) {
    cisdCanvas.width = canvasWidth;
    cisdCanvas.height = canvasHeight;
  }

  const context = cisdContext;
  context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
  context.clearRect(0, 0, width, height);

  for (const killzone of visibleKillzones) {
    drawPoiRectangle(
      context,
      killzone.start_time,
      killzone.end_time,
      killzone.high_price,
      killzone.low_price,
      colorForKillzone(killzone.session),
      killzone.mitigated ? 0.035 : 0.075,
      killzone.mitigated ? 0.18 : 0.42
    );
  }

  for (const poi of visiblePois) {
    if (chartLastCandleTime === null) continue;
    if (poi.is_killzone) continue;

    if (poi.type === "EQ_HIGH" || poi.type === "EQ_LOW") {
      const levelPrice = Number(poi.high_price);
      const color = poi.type === "EQ_HIGH" ? "#f04d60" : "#26c6a3";
      drawPoiLine(
        context,
        poi.start_time,
        poi.end_time,
        levelPrice,
        color
      );
      continue;
    }

    if (poi.type === "SUPPLY" || poi.type === "DEMAND") {
      const isSupply = poi.type === "SUPPLY";
      const color = isSupply ? "#f04d60" : "#26c6a3";
      const mitigated = isMitigated(poi);
      drawPoiRectangle(
        context,
        poi.start_time,
        poi.end_time,
        poi.high_price,
        poi.low_price,
        color,
        mitigated ? 0.035 : 0.12,
        mitigated ? 0.18 : 0.72
      );
      continue;
    }

    if (poi.is_level) {
      const x = timeCoordinate(poi.end_time);
      const y = candleSeries.priceToCoordinate(poi.high_price);
      if (x === null || y === null || x < 5 || x > width - 5 || y < 12 || y > height - 12) {
        continue;
      }

      drawPoiArrow(context, x, y, poi.liquidity_side === "SSL");
      continue;
    }

    // OBs originate at their first rally candle; gaps become actionable when
    // their confirmation candle closes. Keep either rectangle short.
    const zoneStartTime = poi.type === "OB" ? poi.start_time : poi.end_time;
    const candleSeconds = TIMEFRAME_SECONDS[poi.timeframe] ?? 180;
    const zoneEndTime = Math.min(
      zoneStartTime + candleSeconds * POI_ZONE_CANDLE_COUNT,
      chartLastCandleTime
    );
    const mitigated = isMitigated(poi);
    drawPoiRectangle(
      context,
      zoneStartTime,
      zoneEndTime,
      poi.high_price,
      poi.low_price,
      colorForPoi(poi),
      mitigated ? 0.035 : 0.12,
      mitigated ? 0.18 : 0.62
    );
  }

  context.setLineDash([2, 1]);
  context.lineWidth = 1.5;
  context.globalAlpha = 0.92;

  for (const cisd of visibleCisds) {
    const startX = chart.timeScale().timeToCoordinate(cisd.start_time);
    const endX = chart.timeScale().timeToCoordinate(cisd.time);
    const y = candleSeries.priceToCoordinate(cisd.level_price);
    if (startX === null || endX === null || y === null) continue;
    if (
      startX < 0 || startX > width ||
      endX < 0 || endX > width ||
      y < 0 || y > height
    ) continue;

    const bullish = cisd.direction === "BULLISH";
    const color = bullish ? "#26c6a3" : "#f04d60";
    context.strokeStyle = color;
    context.beginPath();
    context.moveTo(startX, y);
    context.lineTo(endX, y);
    context.stroke();
  }

  context.globalAlpha = 1;
  context.setLineDash([]);
}


function drawPoiRectangle(
  context,
  startTime,
  endTime,
  highPrice,
  lowPrice,
  color,
  fillAlpha,
  borderAlpha
) {
  if (
    chartLastCandleTime === null ||
    chartCandleTimes.length === 0 ||
    endTime <= chartCandleTimes[0] ||
    startTime >= chartLastCandleTime
  ) {
    return;
  }

  const clippedStart = Math.max(startTime, chartCandleTimes[0]);
  const clippedEnd = Math.min(endTime, chartLastCandleTime);
  const startX = timeCoordinate(clippedStart);
  const endX = timeCoordinate(clippedEnd);
  if (startX === null || endX === null) return;

  const left = Math.max(0, Math.min(startX, endX));
  const right = Math.min(chartContainer.clientWidth, Math.max(startX, endX));
  if (right <= left) return;

  const highY = candleSeries.priceToCoordinate(highPrice);
  const lowY = candleSeries.priceToCoordinate(lowPrice);
  if (highY === null || lowY === null) return;

  // Clip to the plot viewport so a zone remains visible when only part of its
  // price range is currently in view.
  const top = Math.max(0, Math.min(highY, lowY));
  const bottom = Math.min(
    chartContainer.clientHeight,
    Math.max(highY, lowY)
  );
  if (bottom <= top) return;

  context.save();
  context.globalAlpha = fillAlpha;
  context.fillStyle = color;
  context.fillRect(left, top, right - left, bottom - top);
  context.globalAlpha = borderAlpha;
  context.strokeStyle = color;
  context.lineWidth = 1;
  context.setLineDash([]);
  context.strokeRect(left, top, right - left, bottom - top);
  context.restore();
}


function drawPoiLine(context, startTime, endTime, price, color) {
  if (
    chartLastCandleTime === null ||
    chartCandleTimes.length === 0 ||
    !Number.isFinite(startTime) ||
    !Number.isFinite(endTime) ||
    !Number.isFinite(price)
  ) {
    return;
  }

  const clippedStart = Math.max(startTime, chartCandleTimes[0]);
  const clippedEnd = Math.min(endTime, chartLastCandleTime);
  if (clippedEnd < clippedStart) return;

  const startX = timeCoordinate(clippedStart);
  const endX = timeCoordinate(clippedEnd);
  const y = candleSeries.priceToCoordinate(price);
  if (startX === null || endX === null || y === null) return;
  if (y < 0 || y > chartContainer.clientHeight) return;

  const left = Math.max(0, Math.min(startX, endX));
  const right = Math.min(
    chartContainer.clientWidth,
    Math.max(startX, endX)
  );
  if (right < left) return;

  context.save();
  context.globalAlpha = 0.92;
  context.strokeStyle = color;
  context.lineWidth = 1.5;
  context.setLineDash([]);
  context.beginPath();
  context.moveTo(left, y);
  context.lineTo(right, y);
  context.stroke();
  context.restore();
}


function drawPoiArrow(context, x, y, isLow) {
  const color = isLow ? "#26c6a3" : "#f04d60";
  const direction = isLow ? -1 : 1;

  context.save();
  context.strokeStyle = color;
  context.fillStyle = color;
  context.globalAlpha = 0.96;
  context.lineWidth = 1.5;
  context.setLineDash([]);

  context.beginPath();
  context.moveTo(x, y - direction * 11);
  context.lineTo(x, y - direction * 4);
  context.stroke();

  context.beginPath();
  context.moveTo(x, y);
  context.lineTo(x - 4, y - direction * 5);
  context.lineTo(x + 4, y - direction * 5);
  context.closePath();
  context.fill();
  context.restore();
}


function isMitigated(poi) {
  return String(poi.mitigation_status ?? "").toUpperCase() === "MITIGATED";
}


function colorForPoi(poi) {
  if (poi.trend === "BULLISH") return "#26c6a3";
  if (poi.trend === "BEARISH") return "#f04d60";
  return "#94a3b8";
}


function colorForKillzone(session) {
  const colors = {
    ASIA: "#8b9bb4",
    LONDON: "#67a9d8",
    NY_AM: "#9b8bd2",
    LDN_CLOSE: "#c69a67"
  };
  return colors[session] ?? "#8b9bb4";
}


async function loadVisualization() {
  if (!candleSeries) {
    statusElement.textContent = "The chart is unavailable because its library did not load.";
    return;
  }

  const includeCisds = document.querySelector("#include-cisds")
    .getAttribute("aria-pressed") === "true";
  const chartTimeframe = selectedTimeframe();
  const poiTimeframes = [...new Set(
    selectedValues("poi-timeframe").map((value) =>
      value === "CHART" ? chartTimeframe : value
    )
  )];
  const poiTypes = selectedValues("poi-type");
  const includePois = poiTypes.length > 0;
  if (includePois && !poiTimeframes.length) {
    statusElement.textContent = "Select at least one POI timeframe.";
    return;
  }
  const params = new URLSearchParams({
    symbol: selectedSymbol(),
    timeframe: chartTimeframe,
    start_date: document.querySelector("#viz-start-date").value,
    include_cisds: String(includeCisds),
    include_pois: String(includePois)
  });
  for (const timeframe of poiTimeframes) {
    params.append("poi_timeframes", timeframe);
  }
  for (const type of expandPoiTypes(poiTypes)) {
    params.append("poi_types", type);
  }

  statusElement.textContent = includeCisds || includePois
    ? "Loading candles and selected overlays..."
    : "Loading candles...";
  summaryElement.textContent = "";

  try {
    const result = await window.AlgoApi.getJson(`${API_BASE_URL}/api/visualization?${params}`);

    const symbol = selectedSymbol();
    const timeframe = selectedTimeframe();
    const seriesKey = `${symbol}:${timeframe}`;
    const previousRange = loadedSeriesKey === seriesKey
      ? chart.timeScale().getVisibleRange()
      : null;

    const priceFormat = getForexPriceFormat(symbol);
    activePricePrecision = priceFormat.precision;
    candleSeries.applyOptions({ priceFormat });
    const candles = Array.isArray(result.candles) ? result.candles : [];
    const cisds = includeCisds && Array.isArray(result.cisds)
      ? result.cisds
      : [];
    const pois = includePois && Array.isArray(result.pois)
      ? result.pois
      : [];
    const killzones = includePois && Array.isArray(result.killzones)
      ? result.killzones
      : [];
    candleSeries.setData(candles);
    const firstCandleTime = candles[0]?.time;
    const lastCandleTime = candles.at(-1)?.time;
    if (firstCandleTime === undefined || lastCandleTime === undefined) {
      visibleCisds = [];
      visiblePois = [];
      visibleKillzones = [];
      chartCandleTimes = [];
      chartLastCandleTime = null;
      scheduleOverlayRender();
      loadedSeriesKey = seriesKey;
      statusElement.textContent = "No candles found in this date range.";
      return;
    }

    visibleCisds = cisds
      .filter((cisd) =>
        Number.isFinite(cisd.start_time) &&
        Number.isFinite(cisd.time) &&
        Number.isFinite(cisd.level_price) &&
        (cisd.direction === "BULLISH" || cisd.direction === "BEARISH") &&
        cisd.time > cisd.start_time
      )
      .map((cisd) => ({
        ...cisd,
        start_time: Math.max(cisd.start_time, firstCandleTime),
        time: Math.min(cisd.time, lastCandleTime)
      }))
      .filter((cisd) => cisd.time > cisd.start_time);

    chartCandleTimes = candles.map((candle) => candle.time);
    chartLastCandleTime = lastCandleTime;
    const drawablePois = pois.filter((poi) => !poi.is_killzone);
    visiblePois = [...drawablePois]
      .sort((left, right) => right.end_time - left.end_time)
      .slice(0, MAX_POIS_TO_DRAW);
    visibleKillzones = [...killzones]
      .sort((left, right) => right.end_time - left.end_time)
      .slice(0, MAX_POIS_TO_DRAW);
    setChartWindow(candles, previousRange);
    scheduleOverlayRender();
    loadedSeriesKey = seriesKey;

    statusElement.textContent =
      `Loaded ${candles.length} candles, ${cisds.length} CISDs, ` +
      `${pois.length} POIs.`;
    if (!includeCisds && !includePois) {
      summaryElement.textContent =
        "Overlays are off. Enable CISDs or POIs to display stored data.";
    } else if (!includePois) {
      summaryElement.textContent = "CISD levels are enabled; POI overlays are off.";
    } else if (visiblePois.length < drawablePois.length) {
      summaryElement.textContent =
        `Showing the ${visiblePois.length} newest non-killzone POIs. Narrow the date range or POI filters to inspect others.`;
    } else {
      summaryElement.textContent =
        "EQ levels span their touch times; supply and demand zones span their full life. Swing highs and lows use arrows.";
    }
  } catch (error) {
    statusElement.textContent = error instanceof Error
      ? error.message
      : String(error);
  }
}


function getForexPriceFormat(symbol) {
  const precision = symbol.endsWith("JPY") ? 3 : 5;
  return {
    type: "price",
    precision,
    minMove: 10 ** -precision
  };
}


function startVisualizationPage() {
  if (!initializeChart()) return;

  document.querySelectorAll(".viz-symbol-card").forEach((button) => {
    button.addEventListener("click", () => {
      setExclusiveSelection(
        document.querySelector("#viz-symbols"),
        ".viz-symbol-card",
        button
      );
    });
  });

  timeframeContainer.querySelectorAll(".viz-timeframe-card").forEach((button) => {
    button.addEventListener("click", () => {
      setExclusiveSelection(timeframeContainer, ".viz-timeframe-card", button);
    });
  });

  document.querySelector("#include-cisds").addEventListener("click", (event) => {
    const button = event.currentTarget;
    setPressed(button, button.getAttribute("aria-pressed") !== "true");
  });

  document.querySelectorAll(".viz-filter-card").forEach((button) => {
    button.addEventListener("click", () => {
      setPressed(button, button.getAttribute("aria-pressed") !== "true");
    });
  });

  document.querySelector("#select-all-poi-types").addEventListener("click", () => {
    poiTypeContainer.querySelectorAll(".viz-filter-card")
      .forEach((button) => setPressed(button, true));
  });

  document.querySelector("#clear-poi-types").addEventListener("click", () => {
    poiTypeContainer.querySelectorAll(".viz-filter-card")
      .forEach((button) => setPressed(button, false));
  });

  document.querySelector("#load-visualization")
    .addEventListener("click", loadVisualization);

  void loadVisualization();
}


function setChartWindow(candles, previousRange) {
  if (!candles.length) return;

  const firstTime = candles[0].time;
  const lastTime = candles.at(-1).time;

  if (previousRange) {
    const from = Math.max(previousRange.from, firstTime);
    const to = Math.min(previousRange.to, lastTime);
    if (from < to) {
      chart.timeScale().setVisibleRange({ from, to });
      return;
    }
  }

  const lastIndex = candles.length - 1;
  chart.timeScale().setVisibleLogicalRange({
    from: Math.max(0, lastIndex - INITIAL_VISIBLE_CANDLES + 1),
    to: lastIndex
  });
}


if (document.readyState === "complete") {
  startVisualizationPage();
} else {
  window.addEventListener("load", startVisualizationPage, { once: true });
}
