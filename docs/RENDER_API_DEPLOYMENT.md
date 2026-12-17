# Deploy the read-only API on Render

This API is a prototype market-data service only. It reads public Binance Spot trades and exposes cached prices. It cannot place orders; `orders_enabled` remains false.

## One-time deployment

1. Sign in to [Render](https://render.com/).
2. Choose **New → Blueprint** (or open the one-click deploy link in the repository README).
3. Connect the GitHub account that owns `mmmazharali62-maker/binance-ai-trader`.
4. Select this repository and approve the Blueprint named `binance-ai-trader-api`.
5. Keep the Free plan for initial testing and wait for the first deploy to finish.
6. Copy the service's public HTTPS URL, for example `https://YOUR-SERVICE.onrender.com`.
7. Open `api-config.js` in GitHub and replace the empty setting with:
   ```js
   window.TRADER_API_BASE_URL = "https://YOUR-SERVICE.onrender.com";
   ```
8. Commit the change. GitHub Pages will redeploy. Open the dashboard and check the **Backend API** card.

## Verify the API

Open these URLs after replacing the example hostname:

- `https://YOUR-SERVICE.onrender.com/health`
- `https://YOUR-SERVICE.onrender.com/market/live`

The health response must show `orders_enabled: false`. The live endpoint should eventually show a connected Binance stream and cached trades for the configured pairs.

## Free-plan limitations

Render Free web services spin down after 15 minutes without inbound traffic and can take about a minute to wake. They may also restart. The service has in-memory prices only, so the cache starts empty after a restart and fills again as Binance trades arrive. This is suitable for a learning/demo deployment, **not** a dependable always-on trading engine. A dashboard open in a browser polls the API, but it does not make this suitable for unattended automation. See [Render's free-service limits](https://render.com/docs/free).

## Safety

- No Binance API key or secret is required.
- This is public market-data access only.
- No order endpoint exists.
- Do not enable real-money trading based on this prototype.
