const app = document.querySelector("#app");
const sidebar = document.querySelector("#sidebar-root");

if (app && sidebar) {
  const page = document.body.dataset.page || "dashboard";
  const storageKey = "algo-trader-sidebar";

  const links = [
    { id: "dashboard", label: "Dashboard", icon: "▦", href: "/dashboard.html" },
    { id: "chart", label: "Chart", icon: "◫", href: "/chart.html" },
    { id: "calendar", label: "Economic Calendar", icon: "◷", href: "/calendar.html" },
    { id: "analysis", label: "Candle Analysis", icon: "⌖", href: "/candle-analysis.html" },
    { id: "visualization", label: "Visualize", icon: "⌁", href: "/visualization.html" },
    { id: "mitigations", label: "Mitigations", icon: "↘", href: "/mitigations.html" },
    { id: "interactions", label: "Interactions", icon: "⋈", href: "/interactions.html" },
    { id: "relationships", label: "Relationships", icon: "⇄", href: "/relationships.html" },
    { id: "shapes", label: "Candle Geometry", icon: "◈", href: "/shapes.html" },
    { id: "trades", label: "Trades", icon: "↗", href: "/trades.html" },
  ];

  const linkMarkup = links.map(({ id, label, icon, href }) => {
    const active = id === page;

    return `
      <a
        class="sidebar-link${active ? " active" : ""}"
        href="${href}"
        ${active ? 'aria-current="page"' : ""}
      >
        <span class="sidebar-icon" aria-hidden="true">${icon}</span>
        <span class="sidebar-link-label">${label}</span>
      </a>
    `;
  }).join("");

  sidebar.innerHTML = `
    <div class="sidebar-header">
      <a class="sidebar-brand" href="/dashboard.html" aria-label="Algo Trader dashboard">
        <span class="brand-mark">AT</span>
        <span class="sidebar-brand-label">Algo Trader</span>
      </a>

      <button
        id="sidebar-toggle"
        class="sidebar-toggle"
        type="button"
        aria-label="Collapse navigation"
        aria-expanded="true"
        title="Collapse navigation"
      >‹</button>
    </div>

    <nav class="sidebar-nav" aria-label="Main navigation">
      ${linkMarkup}
    </nav>

    <div class="sidebar-foot">
      <div class="sidebar-clock">
        <div class="sidebar-clock-label">NEW YORK</div>
        <div id="clock-ny" class="sidebar-clock-time">--:--:--</div>
      </div>

      <div class="sidebar-clock">
        <div class="sidebar-clock-label">LAGOS</div>
        <div id="clock-lagos" class="sidebar-clock-time">--:--:--</div>
      </div>

      <div class="sidebar-clock">
        <div class="sidebar-clock-label">IC MARKETS</div>
        <div id="clock-icm" class="sidebar-clock-time">--:--:--</div>
      </div>
    </div>
  `;

  const toggle = sidebar.querySelector("#sidebar-toggle");
  const narrowScreen = window.matchMedia("(max-width: 760px)");
  const savedState = localStorage.getItem(storageKey);

  if (savedState === "collapsed" || (savedState === null && narrowScreen.matches)) {
    app.classList.add("sidebar-collapsed");
  }

  function updateToggle() {
    const collapsed = app.classList.contains("sidebar-collapsed");

    toggle.setAttribute("aria-expanded", String(!collapsed));
    toggle.setAttribute(
      "aria-label",
      collapsed ? "Expand navigation" : "Collapse navigation"
    );
    toggle.title = collapsed ? "Expand navigation" : "Collapse navigation";
    toggle.textContent = collapsed ? "›" : "‹";

    if (narrowScreen.matches) {
      app.classList.toggle("sidebar-expanded", !collapsed);
    }
  }

  toggle.addEventListener("click", () => {
    app.classList.toggle("sidebar-collapsed");

    localStorage.setItem(
      storageKey,
      app.classList.contains("sidebar-collapsed") ? "collapsed" : "expanded"
    );

    updateToggle();
  });

  updateToggle();

  const pageTopbar = document.querySelector(".topbar");
  if (pageTopbar) {
    const ribbon = document.createElement("section");
    ribbon.className = "terminal-ribbon";
    ribbon.setAttribute("aria-label", "Market and data status");

    const left = document.createElement("div");
    left.className = "terminal-ribbon-group";
    const marketStatus = document.createElement("span");
    marketStatus.className = "terminal-indicator";
    marketStatus.id = "terminal-market-status";
    marketStatus.textContent = "Checking FX session";
    const source = document.createElement("span");
    source.className = "terminal-source";
    source.innerHTML = '<span class="terminal-ribbon-label">DATA SOURCE</span> &nbsp; <strong>IC MARKETS · LOCAL SNAPSHOT</strong>';
    const nyTime = document.createElement("span");
    nyTime.className = "terminal-ribbon-time";
    nyTime.id = "terminal-ny-time";
    left.append(marketStatus, source, nyTime);

    const commandButton = document.createElement("button");
    commandButton.className = "terminal-command-button";
    commandButton.type = "button";
    commandButton.setAttribute("aria-label", "Open quick navigation");
    commandButton.innerHTML = 'Quick open <span class="terminal-command-key">Ctrl K</span>';
    ribbon.append(left, commandButton);
    pageTopbar.insertAdjacentElement("afterend", ribbon);

    const overlay = document.createElement("div");
    overlay.className = "terminal-command-overlay";
    overlay.hidden = true;
    const dialog = document.createElement("section");
    dialog.className = "terminal-command-dialog";
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    dialog.setAttribute("aria-label", "Quick navigation");
    const heading = document.createElement("header");
    heading.className = "terminal-command-heading";
    const headingText = document.createElement("strong");
    headingText.textContent = "Navigate terminal";
    const headingHint = document.createElement("span");
    headingHint.textContent = "Search a workspace";
    heading.append(headingText, headingHint);

    const inputWrap = document.createElement("div");
    inputWrap.className = "terminal-command-input-wrap";
    const searchInput = document.createElement("input");
    searchInput.className = "terminal-command-input";
    searchInput.type = "search";
    searchInput.placeholder = "Search dashboard, chart, analysis…";
    searchInput.setAttribute("aria-label", "Filter terminal pages");
    inputWrap.append(searchInput);

    const results = document.createElement("nav");
    results.className = "terminal-command-list";
    results.setAttribute("aria-label", "Terminal pages");
    const foot = document.createElement("div");
    foot.className = "terminal-command-foot";
    foot.textContent = "Press Esc to close · Ctrl K to toggle";
    dialog.append(heading, inputWrap, results, foot);
    overlay.append(dialog);
    document.body.append(overlay);

    function renderQuickLinks(query = "") {
      const normalizedQuery = query.trim().toLocaleLowerCase();
      const matches = links.filter((item) =>
        (item.label + " " + item.id).toLocaleLowerCase().includes(normalizedQuery)
      );
      results.replaceChildren();
      if (!matches.length) {
        const empty = document.createElement("p");
        empty.className = "terminal-command-empty";
        empty.textContent = "No matching workspace.";
        results.append(empty);
        return;
      }
      matches.forEach((item) => {
        const anchor = document.createElement("a");
        anchor.className = "terminal-command-link";
        anchor.href = item.href;
        const name = document.createElement("span");
        name.textContent = item.label;
        const hint = document.createElement("small");
        hint.textContent = item.id === page ? "CURRENT VIEW" : "OPEN VIEW";
        anchor.append(name, hint);
        results.append(anchor);
      });
    }

    function closeQuickOpen() {
      overlay.hidden = true;
      commandButton.focus();
    }

    function openQuickOpen() {
      renderQuickLinks();
      overlay.hidden = false;
      searchInput.value = "";
      searchInput.focus();
    }

    commandButton.addEventListener("click", openQuickOpen);
    searchInput.addEventListener("input", () => renderQuickLinks(searchInput.value));
    overlay.addEventListener("click", (event) => {
      if (event.target === overlay) closeQuickOpen();
    });
    document.addEventListener("keydown", (event) => {
      const target = event.target;
      const typing = target instanceof HTMLElement &&
        (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName));
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        if (overlay.hidden) openQuickOpen();
        else closeQuickOpen();
      } else if (event.key === "Escape" && !overlay.hidden) {
        closeQuickOpen();
      } else if (event.key === "/" && !typing && overlay.hidden) {
        event.preventDefault();
        openQuickOpen();
      }
    });

    const marketClock = document.querySelector("#terminal-ny-time");
    const marketStatusElement = document.querySelector("#terminal-market-status");
    const marketClockFormatter = new Intl.DateTimeFormat("en-GB", {
      timeZone: "America/New_York",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hourCycle: "h23"
    });
    const marketPartsFormatter = new Intl.DateTimeFormat("en-US", {
      timeZone: "America/New_York",
      weekday: "short",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23"
    });

    function updateMarketStatus() {
      const parts = Object.fromEntries(
        marketPartsFormatter.formatToParts(new Date()).map(({ type, value }) => [type, value])
      );
      const day = parts.weekday;
      const minuteOfDay = Number(parts.hour) * 60 + Number(parts.minute);
      const marketOpen = day === "Sun"
        ? minuteOfDay >= 17 * 60
        : day === "Sat"
          ? false
          : day === "Fri"
            ? minuteOfDay < 17 * 60
            : true;
      marketStatusElement.dataset.market = marketOpen ? "open" : "closed";
      marketStatusElement.textContent = marketOpen ? "FX market open" : "FX market closed";
      marketClock.textContent = marketClockFormatter.format(new Date()) + " NY";
    }

    updateMarketStatus();
    window.setInterval(updateMarketStatus, 1000);
  }

  const clockFormat = {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23",
  };

  const clocks = {
    ny: {
      element: sidebar.querySelector("#clock-ny"),
      formatter: new Intl.DateTimeFormat("en-GB", {
        ...clockFormat,
        timeZone: "America/New_York",
      }),
    },
    lagos: {
      element: sidebar.querySelector("#clock-lagos"),
      formatter: new Intl.DateTimeFormat("en-GB", {
        ...clockFormat,
        timeZone: "Africa/Lagos",
      }),
    },
    icm: {
      element: sidebar.querySelector("#clock-icm"),
      formatter: new Intl.DateTimeFormat("en-GB", {
        ...clockFormat,
        timeZone: "UTC",
      }),
    },
  };

  const newYorkPartsFormatter = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23",
  });

  function getNewYorkWallTimeAsUtc(date) {
    const parts = Object.fromEntries(
      newYorkPartsFormatter
        .formatToParts(date)
        .map(({ type, value }) => [type, value])
    );

    return Date.UTC(
      Number(parts.year),
      Number(parts.month) - 1,
      Number(parts.day),
      Number(parts.hour),
      Number(parts.minute),
      Number(parts.second)
    );
  }

  function updateClocks() {
    const now = new Date();

    clocks.ny.element.textContent = clocks.ny.formatter.format(now);
    clocks.lagos.element.textContent = clocks.lagos.formatter.format(now);

    // IC Markets server time stays seven wall-clock hours ahead of New York:
    // GMT+2 vs. GMT-5 in winter, and GMT+3 vs. GMT-4 during US DST.
    const icMarketsWallTime = new Date(
      getNewYorkWallTimeAsUtc(now) + 7 * 60 * 60 * 1000
    );

    clocks.icm.element.textContent =
      clocks.icm.formatter.format(icMarketsWallTime);
  }

  updateClocks();
  window.setInterval(updateClocks, 1000);
}
