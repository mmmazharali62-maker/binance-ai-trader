# Run the Binance Spot Trading Lab

This repository is source code, not a hosted website. To see the dashboard, it must be run locally or deployed to a Streamlit hosting service.

## Fastest option: Streamlit Community Cloud

1. Sign in at https://share.streamlit.io/ using the GitHub account that can access this repository.
2. Choose **Create app**.
3. Select repository `mmmazharali62-maker/binance-ai-trader`, branch `main`, and main file path `dashboard/app.py`.
4. Deploy. The app uses only public Binance market endpoints; no API key or secret is needed.
5. Open the generated app URL. In the dashboard, choose a pair and timeframe, then press **Fetch latest public market data**.

If the private repository is not listed, check Streamlit's GitHub app repository access. Do not make the repository public just to deploy it.

## Run locally (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run dashboard/app.py
```

## What is currently available

- Public Binance Spot candles and exchange filters.
- EMA/RSI display and a simplified historical backtest.
- A session-only simulated wallet with paper BUY/SELL and trade history.

## Important limits

- Paper wallet data is stored only in the current Streamlit session; it is not a durable database and can reset when the session restarts.
- The backtest is a simplified research model. It does not model spread, slippage, latency, partial fills, taxes, or all exchange constraints.
- This project does not connect to a Binance account and cannot place real orders or Spot Testnet orders.
- Do not enter API keys or secrets in the dashboard or commit them to GitHub.
