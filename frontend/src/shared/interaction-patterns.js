(() => {
  const RELATION_CODES = new Set(["AB", "EQ", "BL"]);
  const LEGACY_DIRECTIONS = new Set(["BULLISH", "BEARISH", "NONE"]);

  const CORE_PATTERNS = {
    "BL-BL-BL-AB-BL-AB": {
      group: "CRT",
      key: "crt-bullish",
      label: "Bullish CRT",
      description: "Sweeps the previous low and closes back inside the previous range.",
    },
    "AB-AB-BL-AB-BL-AB": {
      group: "CRT",
      key: "crt-bearish",
      label: "Bearish CRT",
      description: "Sweeps the previous high and closes back inside the previous range.",
    },
    "AB-AB-AB-AB-BL-AB": {
      group: "CONTINUATION",
      key: "continuation-up",
      label: "Upside continuation",
      description: "Opens inside the previous range, takes the previous high, and closes above it.",
    },
    "BL-BL-BL-BL-BL-AB": {
      group: "CONTINUATION",
      key: "continuation-down",
      label: "Downside continuation",
      description: "Opens inside the previous range, takes the previous low, and closes below it.",
    },
    "BL-AB-BL-AB-BL-AB": {
      group: "NO_TRADE",
      key: "inside",
      label: "Inside candle · no trade",
      description: "The current candle stays inside the previous candle's range.",
    },
  };

  function canonicalizeId(interactionId) {
    const parts = String(interactionId).split("-");
    if (parts.length === 7 && LEGACY_DIRECTIONS.has(parts[6])) parts.pop();
    if (parts.length !== 6 || parts.some((part) => !RELATION_CODES.has(part))) {
      throw new Error(`Invalid six-field interaction ID: ${interactionId}`);
    }
    return parts.join("-");
  }

  function decodeId(interactionId) {
    const parts = canonicalizeId(interactionId).split("-");
    return {
      high_vs_previous_high: parts[0],
      low_vs_previous_low: parts[1],
      close_vs_previous_high: parts[2],
      close_vs_previous_low: parts[3],
      open_vs_previous_high: parts[4],
      open_vs_previous_low: parts[5],
    };
  }

  function pricePosition(vsPreviousHigh, vsPreviousLow) {
    return {
      "AB-AB": "above the previous high",
      "EQ-AB": "at the previous high",
      "BL-AB": "inside the previous range",
      "BL-EQ": "at the previous low",
      "BL-BL": "below the previous low",
    }[`${vsPreviousHigh}-${vsPreviousLow}`] ?? "within the previous range";
  }

  function closePhrase(position, wasSwept) {
    if (position === "above the previous high") return "closes above the previous high";
    if (position === "at the previous high") return "closes at the previous high";
    if (position === "at the previous low") return "closes at the previous low";
    if (position === "below the previous low") return "closes below the previous low";
    return wasSwept
      ? "closes back inside the previous range"
      : "closes inside the previous range";
  }

  function levelActions(interaction) {
    const highAction = {
      AB: "takes the previous high",
      EQ: "tests the previous high",
      BL: "stays below the previous high",
    }[interaction.high_vs_previous_high];
    const lowAction = {
      BL: "sweeps below the previous low",
      EQ: "tests the previous low",
      AB: "holds above the previous low",
    }[interaction.low_vs_previous_low];
    return { highAction, lowAction };
  }

  function describeOther(interaction) {
    const openPosition = pricePosition(
      interaction.open_vs_previous_high,
      interaction.open_vs_previous_low,
    );
    const closePosition = pricePosition(
      interaction.close_vs_previous_high,
      interaction.close_vs_previous_low,
    );
    const tookHigh = interaction.high_vs_previous_high === "AB";
    const tookLow = interaction.low_vs_previous_low === "BL";
    const { highAction, lowAction } = levelActions(interaction);
    const closeText = closePhrase(closePosition, tookHigh || tookLow);

    let label;
    if (tookHigh && tookLow) {
      label = `Two-sided sweep · ${closeText.replace("closes ", "close ")}`;
    } else if (tookHigh) {
      label = `High sweep · ${closeText.replace("closes ", "close ")}`;
    } else if (tookLow) {
      label = `Low sweep · ${closeText.replace("closes ", "close ")}`;
    } else if (
      interaction.high_vs_previous_high === "BL" &&
      interaction.low_vs_previous_low === "AB"
    ) {
      label = `Contained range · ${closeText.replace("closes ", "close ")}`;
    } else if (
      interaction.high_vs_previous_high === "EQ" ||
      interaction.low_vs_previous_low === "EQ"
    ) {
      label = `Previous-level test · ${closeText.replace("closes ", "close ")}`;
    } else {
      label = `Range transition · ${closeText.replace("closes ", "close ")}`;
    }

    return {
      group: "OTHER",
      key: "other",
      label,
      description: `Opens ${openPosition}; ${highAction} and ${lowAction}, then ${closeText}.`,
    };
  }

  function classify(interactionId) {
    const id = canonicalizeId(interactionId);
    const interaction = decodeId(id);
    return {
      ...interaction,
      id,
      ...(CORE_PATTERNS[id] ?? describeOther(interaction)),
    };
  }

  window.InteractionPatterns = Object.freeze({
    canonicalizeId,
    decodeId,
    classify,
  });
})();
