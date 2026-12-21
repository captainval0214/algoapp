(() => {
  const SVG_NS = "http://www.w3.org/2000/svg";

  function svgElement(name, attributes = {}) {
    const element = document.createElementNS(SVG_NS, name);
    for (const [key, value] of Object.entries(attributes)) {
      element.setAttribute(key, String(value));
    }
    return element;
  }

  function appendText(svg, x, y, value, className = "relationship-svg-label") {
    const text = svgElement("text", { x, y, class: className });
    text.textContent = value;
    svg.append(text);
    return text;
  }

  function trendColor(trend) {
    if (trend === "BULLISH") return "#59d6b3";
    if (trend === "BEARISH") return "#f07d91";
    return "#8d9bb0";
  }

  function createSmtVisual({
    leftSymbol,
    rightSymbol,
    leftTrend,
    rightTrend,
    high = null,
    low = null,
  }) {
    const leftName = leftSymbol || "LEFT";
    const rightName = rightSymbol || "RIGHT";
    const highSymbol = high?.diverging_symbol || high?.divergingSymbol || null;
    const lowSymbol = low?.diverging_symbol || low?.divergingSymbol || null;
    const hasHigh = Boolean(high && highSymbol);
    const hasLow = Boolean(low && lowSymbol);
    const outcome = [
      hasLow ? `${lowSymbol} swept low` : null,
      hasHigh ? `${highSymbol} swept high` : null,
    ].filter(Boolean).join(" · ");

    const wrapper = document.createElement("div");
    wrapper.className = "relationship-mini-visual smt-visual smt-combined-visual";

    const heading = document.createElement("div");
    heading.className = "relationship-mini-heading";
    const title = document.createElement("strong");
    title.textContent = "SMT SWEEP MAP";
    const subtitle = document.createElement("span");
    subtitle.textContent = outcome || "Divergent high / low sweep";
    heading.append(title, subtitle);

    const svg = svgElement("svg", {
      viewBox: "0 0 640 250",
      class: "relationship-mini-svg relationship-smt-map",
      role: "img",
      "aria-label": `${leftName} and ${rightName} SMT sweep comparison. ${outcome || ""}`,
    });
    svg.append(svgElement("rect", {
      x: 1, y: 1, width: 638, height: 248, rx: 11,
      class: "relationship-svg-backdrop",
    }));
    svg.append(svgElement("line", {
      x1: 320, x2: 320, y1: 14, y2: 236,
      class: "relationship-smt-divider",
    }));

    const sides = [
      { symbol: leftName, trend: leftTrend, start: 12 },
      { symbol: rightName, trend: rightTrend, start: 328 },
    ];
    const highY = 83;
    const lowY = 167;

    for (const side of sides) {
      const end = side.start + 300;
      const center = side.start + 150;
      const highTaken = hasHigh && side.symbol === highSymbol;
      const lowTaken = hasLow && side.symbol === lowSymbol;
      const highCloseKnown = highTaken && typeof high.close_through === "boolean";
      const lowCloseKnown = lowTaken && typeof low.close_through === "boolean";
      const highCloseThrough = highCloseKnown && high.close_through;
      const lowCloseThrough = lowCloseKnown && low.close_through;

      appendText(svg, center, 24, side.symbol, "relationship-smt-symbol");
      appendText(
        svg,
        center,
        42,
        side.trend === "BULLISH" ? "BULLISH" : side.trend === "BEARISH" ? "BEARISH" : "NEUTRAL",
        `relationship-smt-trend trend-${String(side.trend || "none").toLowerCase()}`,
      );

      if (hasHigh) {
        const highStatus = highTaken
          ? `HIGH SWEPT · ${highCloseThrough ? "CLOSE > PREV HIGH" : highCloseKnown ? "CLOSE ≤ PREV HIGH" : "CLOSE UNKNOWN"}`
          : "HIGH HELD · NO SWEEP";
        appendText(
          svg,
          center,
          62,
          highStatus,
          `relationship-smt-outcome${highTaken ? " is-swept" : ""}`,
        );
        svg.append(svgElement("line", {
          x1: side.start + 12, x2: end - 12, y1: highY, y2: highY,
          class: "relationship-svg-threshold relationship-threshold-high",
        }));
        appendText(
          svg,
          side.start + 16,
          highY - 5,
          "PREVIOUS HIGH",
          "relationship-smt-level",
        );
      }
      if (hasLow) {
        svg.append(svgElement("line", {
          x1: side.start + 12, x2: end - 12, y1: lowY, y2: lowY,
          class: "relationship-svg-threshold relationship-threshold-low",
        }));
        appendText(
          svg,
          side.start + 16,
          lowY + 13,
          "PREVIOUS LOW",
          "relationship-smt-level relationship-smt-level-low",
        );
        const lowStatus = lowTaken
          ? `LOW SWEPT · ${lowCloseThrough ? "CLOSE < PREV LOW" : lowCloseKnown ? "CLOSE ≥ PREV LOW" : "CLOSE UNKNOWN"}`
          : "LOW HELD · NO SWEEP";
        appendText(
          svg,
          center,
          194,
          lowStatus,
          `relationship-smt-outcome relationship-smt-outcome-low${lowTaken ? " is-swept" : ""}`,
        );
      }

      const previousX = side.start + 104;
      const currentX = side.start + 204;
      const previousTop = hasHigh ? highY : 91;
      const previousBottom = hasLow ? lowY : 159;
      const previousBodyTop = 113;
      const previousBodyBottom = 137;

      svg.append(svgElement("line", {
        x1: previousX, x2: previousX, y1: previousTop, y2: previousBottom,
        class: "relationship-candle-wick is-previous",
      }));
      svg.append(svgElement("rect", {
        x: previousX - 9,
        y: previousBodyTop,
        width: 18,
        height: previousBodyBottom - previousBodyTop,
        rx: 2, class: "relationship-candle-body is-previous",
      }));

      const candleColor = trendColor(side.trend);
      let closePoint = null;
      if (highTaken && lowTaken && highCloseKnown && lowCloseKnown) {
        if (highCloseThrough && lowCloseThrough) {
          closePoint = { label: "CLOSE FLAGS CONFLICT", y: (highY + lowY) / 2 };
        } else if (highCloseThrough) {
          closePoint = { label: "CLOSE > PREV HIGH", y: highY - 10 };
        } else if (lowCloseThrough) {
          closePoint = { label: "CLOSE < PREV LOW", y: lowY + 10 };
        } else {
          closePoint = { label: "CLOSE INSIDE RANGE", y: (highY + lowY) / 2 };
        }
      } else if (highTaken && highCloseKnown) {
        closePoint = highCloseThrough
          ? { label: "CLOSE > PREV HIGH", y: highY - 10 }
          : { label: "CLOSE ≤ PREV HIGH", y: highY + 14 };
      } else if (lowTaken && lowCloseKnown) {
        closePoint = lowCloseThrough
          ? { label: "CLOSE < PREV LOW", y: lowY + 10 }
          : { label: "CLOSE ≥ PREV LOW", y: lowY - 14 };
      }

      // The close endpoint belongs to the candle body; the wick extends from it
      // to the swept extreme, so the diagram reads like a candle rather than a marker overlay.
      const closeY = closePoint?.y ?? 124;
      const bullish = side.trend === "BULLISH";
      const openY = closeY + (bullish ? 18 : -18);
      const wickTop = Math.min(
        highTaken ? highY - 17 : (hasHigh ? highY + 6 : 91),
        openY,
        closeY,
      );
      const wickBottom = Math.max(
        lowTaken ? lowY + 18 : (hasLow ? lowY - 6 : 159),
        openY,
        closeY,
      );
      const bodyTop = Math.min(openY, closeY);
      const bodyBottom = Math.max(openY, closeY);
      svg.append(svgElement("line", {
        x1: currentX, x2: currentX, y1: wickTop, y2: wickBottom,
        class: "relationship-candle-wick relationship-current-wick",
        stroke: candleColor,
      }));
      // Highlight only the wick segment that crosses the previous-candle level.
      if (highTaken) {
        svg.append(svgElement("line", {
          x1: currentX, x2: currentX, y1: highY, y2: wickTop,
          class: "relationship-sweep-extension is-high-sweep",
        }));
      }
      if (lowTaken) {
        svg.append(svgElement("line", {
          x1: currentX, x2: currentX, y1: lowY, y2: wickBottom,
          class: "relationship-sweep-extension is-low-sweep",
        }));
      }
      svg.append(svgElement("rect", {
        x: currentX - 10, y: bodyTop, width: 20, height: bodyBottom - bodyTop,
        rx: 2, class: "relationship-candle-body relationship-current-body",
        fill: candleColor,
      }));

      // The close marker sits on the candle body endpoint and states its level relation.
      if (closePoint) {
        svg.append(svgElement("line", {
          x1: currentX - 12, x2: currentX + 12, y1: closeY, y2: closeY,
          class: "relationship-close-marker",
        }));
        appendText(
          svg,
          currentX + 17,
          closeY + 3,
          closePoint.label,
          "relationship-close-label",
        );
      }

      appendText(svg, previousX, 228, "PREVIOUS", "relationship-svg-small-label");
      appendText(svg, currentX, 228, "CURRENT", "relationship-svg-symbol-label");
    }

    const caption = document.createElement("small");
    caption.className = "relationship-mini-caption";
    const closeNotes = [];
    if (hasHigh) closeNotes.push(`high close-through ${typeof high.close_through === "boolean" ? high.close_through ? "yes" : "no" : "unknown"}`);
    if (hasLow) closeNotes.push(`low close-through ${typeof low.close_through === "boolean" ? low.close_through ? "yes" : "no" : "unknown"}`);
    caption.textContent = `Schematic, not to price scale · the highlighted wick crosses the prior level; the candle body ends at the close marker, with its relation to that level labeled. ${closeNotes.join(" · ") || "Sweep directions shown."}`;
    wrapper.append(heading, svg, caption);
    return wrapper;
  }

  function createPspVisual({ leftSymbol, rightSymbol, leftTrend, rightTrend }) {
    const wrapper = document.createElement("div");
    wrapper.className = "relationship-mini-visual psp-visual";

    const heading = document.createElement("div");
    heading.className = "relationship-mini-heading";
    const title = document.createElement("strong");
    title.textContent = "PSP";
    const subtitle = document.createElement("span");
    subtitle.textContent = "Opposing candle trends";
    heading.append(title, subtitle);

    const svg = svgElement("svg", {
      viewBox: "0 0 240 82",
      class: "relationship-mini-svg psp-mini-svg",
      role: "img",
      "aria-label": `PSP schematic: ${leftSymbol} ${leftTrend}, ${rightSymbol} ${rightTrend}`,
    });
    svg.append(svgElement("rect", { x: 1, y: 1, width: 238, height: 80, rx: 8, class: "relationship-svg-backdrop" }));
    svg.append(svgElement("line", { x1: 18, x2: 222, y1: 54, y2: 54, class: "relationship-svg-gridline" }));

    const sides = [
      { x: 78, symbol: leftSymbol || "LEFT", trend: leftTrend },
      { x: 162, symbol: rightSymbol || "RIGHT", trend: rightTrend },
    ];
    for (const side of sides) {
      const bullish = side.trend === "BULLISH";
      const color = trendColor(side.trend);
      const top = bullish ? 30 : 35;
      const bottom = bullish ? 49 : 54;
      svg.append(svgElement("line", { x1: side.x, x2: side.x, y1: top - 11, y2: bottom + 10, stroke: color, class: "relationship-candle-wick" }));
      svg.append(svgElement("rect", { x: side.x - 7, y: top, width: 14, height: bottom - top, rx: 1, fill: color, class: "relationship-candle-body" }));
      appendText(svg, side.x, 72, side.symbol, "relationship-svg-symbol-label");
      appendText(svg, side.x, 17, side.trend === "BULLISH" ? "↗" : side.trend === "BEARISH" ? "↘" : "→", "relationship-svg-arrow");
    }

    const caption = document.createElement("small");
    caption.className = "relationship-mini-caption";
    caption.textContent = "Schematic candle directions · not to price scale.";
    wrapper.append(heading, svg, caption);
    return wrapper;
  }

  window.RelationshipVisuals = Object.freeze({ createSmtVisual, createPspVisual });
})();
