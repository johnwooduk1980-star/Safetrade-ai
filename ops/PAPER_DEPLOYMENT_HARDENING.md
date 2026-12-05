# SAFETRADE hosted paper deployment hardening

## Current status

An existing Streamlit Community Cloud app was previously deployed at https://safetrade-ai-nz7squiegg5cn35gumjg9u.streamlit.app using this repository's main branch and app.py entrypoint. The repository main branch is currently unprotected. The app URL could not be inspected through the available browser access, and no Streamlit Cloud settings, logs, secrets, sharing controls or account console are connected for this audit. Therefore the deployment's visibility, current deployed commit, configured Python version, secret store, and logs remain unverified.

This repository is a local, manually triggered Streamlit research dashboard. Yahoo Finance's exchange coverage table lists LSE .L quotes as 20-minute delayed; availability varies by market and instrument. The current daily-OHLC yfinance integration has no live bid/ask feed or quote-level freshness guarantee. Yahoo states that Finance data is informational, not intended for trading/investing, and must not be redistributed. See https://help.yahoo.com/kb/finance/article-exchanges-data-delays-sln2310.html. The existing Streamlit Community Cloud deployment is known, but its app settings, persistent storage, DNS/TLS, secrets, uptime monitor, alert destination and backup target have not been independently verified. This document is a deployment gate, not evidence that hosting is complete.

Do not deploy the protected paper account or copy its state into CI. All drills must use a disposable fixture account in a temporary directory.

## Required host controls before first deployment

- Use a dedicated, non-root service identity and a private application endpoint protected by strong authentication and TLS.
- Restrict inbound network access; do not expose an unauthenticated Streamlit port to the public internet.
- For the existing Streamlit Community Cloud deployment, do not assume local files persist: Streamlit explicitly says Community Cloud does not guarantee persistence of local file storage and may delete it. The app currently stores account state in a local paper_state.json file. Do not rely on this file as the durable £50 account record. Before any hosted use of account state, migrate to a durable external database/storage service with transactional compare-and-swap semantics, encryption, access controls and a tested backup process. A persistent volume on another host is acceptable only after its locking, atomic replacement and fsync behaviour are verified.
- Create the state directory with owner-only permissions (directory 0700, state and backup files 0600 on POSIX). Confirm ownership and permissions after every deploy and restart.
- Store secrets only in the host's secret manager. No Trading 212 credentials are required or permitted for this paper-only phase. Keep .env, paper_state.json, lock files, backups and logs out of source control and public artifacts.
- Pin the deployed source to an immutable commit. Deploy only from the reviewed paper-only branch after CI and a human release review. Do not deploy from a moving branch name.
- Configure resource limits, automatic restart, dependency update review, host patching, audit logging and a documented rollback procedure.

## Backup and restore drill

1. Use a synthetic fixture state in an isolated temporary directory; never select the real account file for a test.
2. Create an encrypted, access-controlled backup on a separate storage target. Include timestamp, source commit, state revision, SHA-256 checksum and backup result.
3. Verify the checksum before restore. Restore to a new, isolated path first; never overwrite the active state during a drill.
4. Load the restored copy through the revisioned state store, verify its revision envelope, cash, positions, trade ledger and derived equity, and compare them with the fixture manifest.
5. Record restore duration, operator, result and any discrepancies. Test both recovery from a corrupt backup and recovery from the previous known-good backup.
6. Set a retention policy and test deletion of expired backups. Keep backups encrypted and access logged.

The V51 CI backup test is a local temporary-file round trip only. It does not prove cloud backup durability, encryption, retention, cross-region recovery or host restore capability.

## Monitoring and alerting

The application is button-triggered, not an always-on scanner. Do not describe it as continuous trading or assume that a healthy web process means data is fresh.

For Streamlit Community Cloud specifically, use the app's Manage app / Cloud logs and settings pages. Community Cloud hibernates apps after 12 hours without traffic, so availability checks must distinguish hibernation from a failure. Its local filesystem is not a durable monitoring or account-storage layer.

Monitor at minimum:
- process/HTTP health and restart count;
- last successful user-triggered scan timestamp and scan duration;
- market-data source availability, last completed exchange candle and stale-session rejection count;
- FX observation timestamp, age and rejected conversion count;
- broker cash versus persisted cash, account revision and failed/uncertain commit count;
- risk-lock activation, negative-cash rejection, unexpected position changes and failed restore checks;
- disk space, backup age/checksum, host CPU/memory and authentication anomalies.

Alert on missing/stale market data, FX older than the configured tolerance, any unknown commit outcome, cash/ledger mismatch, backup failure, repeated restarts, storage exhaustion and unexpected authentication activity. Route alerts to a monitored destination with an owner and escalation path. Do not log credentials or full secrets.

## Operational runbook

- Uncertain commit: stop scans; do not retry; reload the latest durable revision; reconcile cash, positions, trades and processed-candle markers; record the incident.
- Stale or invalid prices/FX: fail closed; do not estimate or silently carry forward a stale rate; wait for a new valid completed session.
- State corruption: stop the app; preserve a read-only copy for investigation; restore a verified backup to a separate path; reconcile the revision and ledger before any controlled cutover.
- Security incident: revoke affected credentials at the host (none should be broker credentials in this phase), isolate the service, preserve audit evidence and rotate secrets.
- Rollback: return to the last reviewed immutable application commit; never roll state backward without a separately approved recovery plan.

## Release gate

Hosted account-state use is not approved until the existing Streamlit Community Cloud storage limitation is addressed, a durable external store is selected and tested, and the actual app settings/logs are inspected. Hosting is not approved until a named provider and deployment target are selected, the controls above are implemented on that host, a real host backup/restore drill is witnessed, monitoring alerts are demonstrated, and branch rules/dependency alerts are independently verified. Keep SAFETRADE paper-only.


## Existing Streamlit Community Cloud operator checks

Open the known app URL and, while signed into the owning Streamlit account, use Manage app to inspect Cloud logs and Settings. Confirm:
- Sharing is private or otherwise deliberately restricted to the intended audience.
- No Trading 212 keys or other broker secrets are present in Streamlit Secrets. This paper-only phase needs no broker credentials.
- The app is configured to run app.py from the intended repository and branch. The previously recorded deployment used main; V51 is not deployed.
- The Python version and installed dependency versions are recorded.
- The actual app URL responds and its Cloud logs show a clean startup and no unexpected exceptions.
- Any state storage is external and durable. Streamlit Community Cloud does not guarantee persistence of local files, so the current local JSON account file must not be treated as durable.
- A separate external backup and restore process is demonstrated before using the hosted instance as an account ledger.

Streamlit's documentation: app settings and access controls https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/app-settings ; app logs and hibernation https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app ; secrets https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management ; local file persistence warning https://docs.streamlit.io/develop/concepts/connections/connecting-to-data .
