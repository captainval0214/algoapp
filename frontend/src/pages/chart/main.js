import * as LightweightCharts from "lightweight-charts";

const API_BASE_URL = window.ALGO_API_BASE_URL;
const INITIAL_VISIBLE_CANDLES = 200;
const DEFAULT_PRICE_PRECISION = 5;

const statusElement = document.querySelector("#status");
const chartContainer = document.querySelector("#chart");
const symbolSelect = document.querySelector("#chart-symbol");
const timeframeSelect = document.querySelector("#chart-timeframe");
const startDateInput = document.querySelector("#start-date");
const loadChartButton = document.querySelector("#load-chart");

const newYorkTimeFormatter = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  month: "short",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23"
});

const chartLibrary = LightweightCharts;

let chart = null;
let candleSeries = null;
let loadedSeriesKey = null;
let activePricePrecision = DEFAULT_PRICE_PRECISION;

function setStatus(message) {
  statusElement.textContent = message;
}

function formatNewYorkTime(time) {
  return newYorkTimeFormatter.format(new Date(Number(time) * 1000));
}

function formatPrice(price) {
  return Number.isFinite(price)
    ? price.toFixed(activePricePrecision)
    : String(price);
}

function getForexPriceFormat(symbol) {
  const precision = symbol.endsWith("JPY") ? 3 : 5;

  return {
    type: "price",
    precision,
    minMove: 10 ** -precision
  };
}

function initializeChart() {
  if (!chartLibrary) {
    setStatus("The chart library did not load. Check your internet connection and refresh.");
    return false;
  }

  chart = chartLibrary.createChart(chartContainer, {
    autoSize: true,
    layout: {
      background: { type: "solid", color: "#040914" },
      textColor: "#c8d7eb"
    },
    grid: {
      vertLines: { color: "#111e33" },
      horzLines: { color: "#111e33" }
    },
    rightPriceScale: {
      borderColor: "#1a2a43",
      minimumWidth: 90,
      scaleMargins: { top: 0.06, bottom: 0.06 },
      entireTextOnly: true,
      ticksVisible: true,
      mode: chartLibrary.PriceScaleMode.Normal
    },
    timeScale: {
      timeVisible: true,
      tickMarkFormatter: formatNewYorkTime
    },
    localization: {
      timeFormatter: formatNewYorkTime,
      priceFormatter: formatPrice
    }
  });

  const priceFormat = getForexPriceFormat(symbolSelect.value);
  activePricePrecision = priceFormat.precision;

  candleSeries = chart.addSeries(chartLibrary.CandlestickSeries, {
    upColor: "#16b98b",
    downColor: "#e84c6a",
    wickUpColor: "#16b98b",
    wickDownColor: "#e84c6a",
    borderVisible: false,
    priceFormat
  });

  return true;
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

async function loadChart() {
  if (!candleSeries) {
    setStatus("Chart is unavailable because the chart library did not load.");
    return;
  }

  const symbol = symbolSelect.value;
  const timeframe = timeframeSelect.value;
  const priceFormat = getForexPriceFormat(symbol);
  const seriesKey = `${symbol}:${timeframe}`;
  const params = new URLSearchParams({ symbol, timeframe });
  const startDate = startDateInput.value;

  activePricePrecision = priceFormat.precision;
  candleSeries.applyOptions({ priceFormat });

  // Keep start_date absent when the optional input is empty.
  if (startDate) {
    params.set("start_date", startDate);
  }

  setStatus("Loading candles...");
  loadChartButton.disabled = true;

  try {
    const result = await window.AlgoApi.getJson(`${API_BASE_URL}/api/chart?${params}`);

    const candles = Array.isArray(result.candles) ? result.candles : [];
    const previousRange = loadedSeriesKey === seriesKey
      ? chart.timeScale().getVisibleRange()
      : null;

    candleSeries.setData(candles);
    setChartWindow(candles, previousRange);
    loadedSeriesKey = seriesKey;

    setStatus(`Loaded ${candles.length} candles.`);
  } catch (error) {
    setStatus(error instanceof Error ? error.message : String(error));
  } finally {
    loadChartButton.disabled = false;
  }
}

function startChartPage() {
  if (!initializeChart()) return;

  loadChartButton.addEventListener("click", loadChart);
  void loadChart();
}

// Wait for deferred scripts, including Lightweight Charts, to finish loading.
if (document.readyState === "complete") {
  startChartPage();
} else {
  window.addEventListener("load", startChartPage, { once: true });
}
