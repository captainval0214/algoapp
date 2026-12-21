(() => {
  const override = document.querySelector('meta[name="algo-api-base"]')?.content?.trim();
  const port = window.location.port;
  const hostname = window.location.hostname;
  const localHost = hostname === "127.0.0.1" || hostname === "localhost";
  let base;

  if (override) {
    base = override.replace(/\/+$/, "");
  } else if (localHost && port === "5173") {
    // Vite proxies /api to the local FastAPI process.
    base = "";
  } else if (localHost) {
    // A separate local frontend server uses FastAPI on port 8001.
    base = window.location.protocol + "//127.0.0.1:8001";
  } else {
    // Hosted app and FastAPI share one origin.
    base = window.location.origin;
  }

  window.ALGO_API_BASE_URL = base;
})();