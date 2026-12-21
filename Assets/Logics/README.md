# Portfolio logic boundary

`AppPublic` and the web API serve prepared market data and saved analysis records. They do not run private strategy scans or train models. Public-facing copies in this directory keep their class and method interfaces, with explanatory docstrings and `pass` bodies for proprietary calculations.

The full implementations remain in the private `Assets/Modules` and `App` service path. They contain the market interpretation rules, event confirmation and mitigation criteria, and model training details that form the proprietary strategy. These methods are intentionally not published so reviewers can inspect the application, data handling, API, and visible outputs without receiving the strategy implementation.

Candle cluster training is performed by the private backend. The public API only reports prepared results when available.
