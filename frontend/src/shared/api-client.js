(() => {
  function describeDetail(detail) {
    if (typeof detail === "string" && detail.trim()) return detail;
    if (Array.isArray(detail)) {
      return detail.map((item) => item?.msg || item?.message || JSON.stringify(item)).join("; ");
    }
    return "";
  }

  async function getJson(url, options = {}) {
    let response;
    try {
      response = await fetch(url, { cache: "no-store", ...options });
    } catch (error) {
      if (error?.name === "AbortError") throw error;
      throw new Error("Cannot reach the AlgoTrader API. Check that the backend is running and the API base URL is correct.");
    }

    let payload;
    try {
      payload = await response.json();
    } catch {
      if (!response.ok) {
        throw new Error(`API request failed (${response.status}). Check the backend log for details.`);
      }
      throw new Error("The API returned an invalid response. Refresh the page or check the backend log.");
    }

    if (!response.ok) {
      const detail = describeDetail(payload?.detail);
      if (response.status >= 500) {
        throw new Error(detail || `The API encountered a server error (${response.status}). Check the backend log.`);
      }
      throw new Error(detail || `API request failed (${response.status}).`);
    }
    return payload;
  }

  window.AlgoApi = Object.freeze({ getJson });
})();
