(() => {
  const SYMBOLS = ["EURUSD", "GBPUSD", "USDJPY", "GBPJPY"];
  const TIMEFRAMES = ["M15", "M30", "H1", "H4", "D1", "W1"];
  const ACCENTS = ["blue", "mint", "violet", "amber"];
  const status = document.querySelector("#trades-status");
  const refresh = document.querySelector("#refresh-trades");
  const unavailable = "Trade records are available in the complete application only.";

  function makeFilter(container, group, value, accent, label = value, selected = false) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "filter-chip";
    button.dataset.group = group;
    button.dataset.value = value;
    button.dataset.accent = accent;
    button.setAttribute("aria-pressed", String(selected));
    button.textContent = label;
    button.disabled = true;
    button.title = unavailable;
    container.append(button);
  }

  function buildFilters() {
    const symbols = document.querySelector("#trade-symbol-filters");
    const timeframes = document.querySelector("#trade-timeframe-filters");
    makeFilter(symbols, "symbol", "ALL", "blue", "All", true);
    SYMBOLS.forEach((symbol, index) => makeFilter(symbols, "symbol", symbol, ACCENTS[index % ACCENTS.length]));
    makeFilter(timeframes, "timeframe", "ALL", "cyan", "All", true);
    TIMEFRAMES.forEach((timeframe) => makeFilter(timeframes, "timeframe", timeframe, "cyan"));
    const groups = [
      ["#trade-status-filters", "status", "mint", [["ALL", "All"], ["open", "Open"], ["pending", "Pending"], ["win", "Win"], ["loss", "Loss"], ["be", "Break even"], ["unfilled", "Unfilled"]]],
      ["#trade-direction-filters", "direction", "violet", [["ALL", "All"], ["bullish", "Bullish"], ["bearish", "Bearish"]]],
      ["#trade-period-filters", "period", "amber", [["ALL", "All time"], ["1", "24 hours"], ["7", "7 days"], ["30", "30 days"]]],
      ["#trade-target-filters", "target", "blue", [["ALL", "All"]]]
    ];
    groups.forEach(([selector, group, accent, options]) => {
      const container = document.querySelector(selector);
      options.forEach(([value, label], index) => makeFilter(container, group, value, accent, label, index === 0));
    });
  }

  function showUnavailable() {
    status.textContent = "Complete app access required";
    status.dataset.state = "idle";
    refresh.disabled = true;
    document.querySelectorAll(".trade-type-tab").forEach((tab) => { tab.disabled = true; });
    document.querySelector("#trade-limit-note").textContent = "Trade data is omitted from this portfolio build.";
    document.querySelector("#candle-trade-count").textContent = "Complete app";
    document.querySelector("#cisd-trade-count").textContent = "Complete app";
    const message = "Trade records require the complete application and its resource-specific signature.";
    ["#candle-trade-list", "#cisd-trade-list"].forEach((selector) => {
      const item = document.createElement("p");
      item.className = "trade-empty";
      item.textContent = message;
      document.querySelector(selector).replaceChildren(item);
    });
  }

  buildFilters();
  showUnavailable();
})();
