# Trading 212 DEMO setup

## Configure credentials in Streamlit

Do not commit credentials to GitHub and do not paste them into chat.

For a hosted Streamlit Community Cloud app:

1. Open the SAFETRADE app in Streamlit Community Cloud.
2. Open the app menu and choose **Settings**.
3. Open **Secrets**.
4. Add the two top-level TOML entries below, replacing the placeholders with the API key and API secret created for the Trading 212 **DEMO** environment.
5. Save the secrets and reboot/redeploy the app if Streamlit requests it.

```toml
TRADING212_DEMO_API_KEY = "YOUR_DEMO_API_KEY"
TRADING212_DEMO_API_SECRET = "YOUR_DEMO_API_SECRET"
```

For local development, put the same entries in `.streamlit/secrets.toml`. That file is ignored by Git via `.gitignore`; never remove that ignore rule or commit the file.

Use credentials generated for the DEMO environment only. The client is pinned to `https://demo.trading212.com/api/v0` and exposes GET operations only.

## Run verification

1. Open SAFETRADE and find **Trading 212 DEMO diagnostics**.
2. Press **Run Trading 212 DEMO diagnostics**. The check is manual; it does not run on page load.
3. Review the result:
   - account schema fields must validate against the existing strict account normalizer;
   - the four configured watchlist instruments must resolve uniquely by exact ISIN, instrument type and trading currency;
   - positions must have the required nested instrument and wallet-impact fields;
   - pending orders and cash held in Pies require manual review;
   - paper-vs-DEMO reconciliation is read-only and will report differences between two separate ledgers.

The panel shows the resolved broker ticker for each configured watchlist symbol so the account-specific identifiers can be checked. It does not display account balances, position quantities or raw API payloads. It never copies DEMO values into PaperBroker, changes paper state, or places/amends/cancels orders.

HTTP 429 and transport failures are not automatically retried. Resolve the API issue and manually run diagnostics again.

A clean schema check is not approval for live trading. The current app remains paper-only.

The dashboard build is also syntax-checked in the DEMO adapter CI workflow.
