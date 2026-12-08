# SAFETRADE private paper-account export

## What this change does

The dashboard adds a read-only JSON download section. It exports the paper-account state already loaded by the current Streamlit session. It does not call `save_state`, run the market scanner, change positions, or modify the account.

The download is gated by a server-side Streamlit secret named `PAPER_EXPORT_PIN`. The secret is never rendered into the page or included in the repository. The app refuses to enable export unless the configured value is at least 20 characters long. PIN comparison uses `hmac.compare_digest`. Five failed attempts lock export for that browser session.

## Configure before enabling

1. In Streamlit Community Cloud, open the SAFETRADE app's **Manage app** menu.
2. Open **Settings** and then **Secrets**.
3. Add a top-level TOML string named `PAPER_EXPORT_PIN`, using a unique, high-entropy value of at least 20 characters. Prefer 32 or more randomly generated characters.
4. Save the secret. Do not put the PIN in GitHub, source code, screenshots, or ChatGPT messages.
5. Do not deploy this draft until the code has been reviewed and the secret has been configured.

Example TOML shape only (replace the placeholder locally; do not use the placeholder as a PIN):

```toml
PAPER_EXPORT_PIN = "REPLACE_WITH_A_UNIQUE_RANDOM_SECRET_OF_AT_LEAST_20_CHARACTERS"
```

## Security limits

This is a shared-secret gate for a read-only download, not individual user authentication. The failed-attempt counter is per Streamlit browser session and is not a global rate limiter. Anyone who obtains the PIN can download the account snapshot. Restrict who can access the PIN and rotate it if it may have been exposed.

The export is a JSON snapshot of the in-memory account state loaded by the app session. It is not proof of durable storage, not an S3 backup, and not evidence that an AWS restore works. After download, compare its cash, positions, trades and risk-state fields with the dashboard before treating it as the preserved account record.

## Deployment status

This feature is on a draft branch only. It has not been merged or deployed. No live dashboard or paper-account data was changed by this code edit.
