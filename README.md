# Market Analysis Terminal

A portfolio demo of a multi-page foreign-exchange analytics workspace. The browser interface talks to a Python API that reads bundled market snapshots and selected precomputed analysis from local SQLite databases.

## Live demo

[Open the live Market Analysis Terminal](https://algoapp-portfolio.onrender.com/dashboard.html)

## Screenshots

<p align="center">
  <img src="screenshots/dashboard.png" alt="Dashboard overview with historical data coverage" width="48%">
  <img src="screenshots/chart.png" alt="EURUSD candlestick chart" width="48%">
</p>
<p align="center">
  <img src="screenshots/visualization.png" alt="Market visualization with timeframe and POI controls" width="48%">
  <img src="screenshots/calendar.png" alt="Economic calendar in New York time" width="48%">
</p>

## What the demo includes

- **Dashboard:** summary cards and coverage for the bundled sample period.
- **Market chart:** candle history and interactive chart views for the public display timeframes.
- **Candle analysis:** inspect candle-level observations and price-action patterns.
- **Candle geometry:** explore saved candle-shape profiles and model centers. Model training is not exposed by the public app.
- **Price-action views:** interactions, relationships, closures, points of interest, and POI mitigations.
- **Economic calendar:** locally stored events displayed in New York time.
- **Trade explorer:** explains that trade records require the complete application and its resource-specific signature.

## Data and provenance

The bundled market snapshots were collected from IC Markets through MetaTrader 5 and stored locally in SQLite. The portfolio dashboard highlights data from the last two weeks of November 2026. The calendar snapshot is also stored locally.

These are saved demonstration snapshots. The public app reads the bundled data; it does not need a running MetaTrader terminal to display the portfolio views.

## Architecture

- `frontend/` contains the multi-page HTML, CSS, and JavaScript interface.
- `Assets/web_api/` contains the FastAPI controllers and application-facing services.
- `Assets/Logics/` contains the public-facing analysis helpers used by the API.
- `Assets/Data/DataBase/` contains the local SQLite snapshots and saved shape model.
- `app_public.py` assembles the public FastAPI application.
- `server.py` serves the API, and `run_web.py` starts the API and frontend development servers together.

## Run locally

From the project root, create and activate a virtual environment, then install the web dependencies:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-web.txt
```

Start both local servers:

```powershell
python run_web.py
```

Open the dashboard at `http://127.0.0.1:5500/dashboard.html`. The FastAPI service is at `http://127.0.0.1:8001`, with interactive API documentation at `http://127.0.0.1:8001/docs`.

Press `Ctrl+C` in the terminal to stop both servers.

## Deploy on Render

The root `render.yaml` defines a single Python web service. Render installs the API requirements, builds the Vite frontend into `frontend/dist`, and starts Uvicorn on Render's assigned port. FastAPI serves the built pages and API from the same origin.

To deploy, create a Blueprint in Render and connect this repository. Render reads the service configuration and database paths from `render.yaml`. The bundled SQLite snapshots provide the demo data; this setup does not create a separate database service or persistent disk.
## Privacy boundary

The proprietary strategy implementation and private calculation modules are intentionally excluded from this repository. This portfolio build exposes the frontend-facing API and selected saved demonstration outputs; it does not publish the private strategy engine or its training workflow.
