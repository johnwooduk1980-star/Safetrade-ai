# V51 market-data integrity gate

## Purpose

V51 introduces a fail-closed market-data boundary for the balanced-growth scanner. It is isolated on `v51-market-data-integrity`; it does not alter the existing `main` branch or deployed application.

## Required acceptance checks

- At least 250 completed daily OHLC candles before an EMA200 signal.
- Reject missing/non-numeric/non-finite/non-positive OHLC values. Do not drop or repair rows.
- Reject duplicate or non-ascending session dates.
- Reject impossible candle relationships: High must be at least Open, Close and Low; Low must be no greater than Open, Close and High.
- Validate every observed date and the latest completed candle against the instrument's exchange calendar (LSE for `.L` tickers, NASDAQ for MSFT/AAPL).
- Require a complete independent secondary close series. Maximum permitted close discrepancy is 0.25%; missing secondary data means DATA REJECTED.
- Require an FX close on the exact same session as the US instrument candle. No undated/latest-available FX fallback.
- Use one EMA convention for every instrument: `ewm(span=n, adjust=False, min_periods=n)`.
- Calculate RSI(14) and ATR(14) with Wilder smoothing, seeded by the first full-period arithmetic mean.
- Entry: EMA20 > EMA50 > EMA200, close > EMA200, and RSI 45–68.
- Exit: EMA20 < EMA50, or close < EMA50, or RSI < 40.
- Initial stop distance: 2.5 × ATR(14). Trailing stop distance: 3 × ATR(14).
- Missing or rejected data must be reported as DATA REJECTED, never converted to BUY or HOLD.

## Provider integration and current boundary

Yahoo Finance remains the primary history source. `independent_market_data.py` now contains a separate OHLC.io adapter that requests `total_return` daily bars, paginates to completion, maps VUSA.L/VUAG.L/MSFT/AAPL to exchange-qualified symbols, and reads its credential only from `OHLC_API_KEY`. The dashboard requests the second full OHLC history and the shared signal engine reconciles Open, High, Low and Close for every matching session, with a 0.25% per-field tolerance. A missing key, incomplete page, missing session or discrepancy returns DATA REJECTED. The dashboard therefore cannot issue a signal when the independent feed is unavailable.

OHLC.io documents UK listing coverage and 15 years of history on Pro; its current published price is $149/month and Pro is described as internal-use only. The free plan does not cover UK ETFs. Do not purchase or activate a plan without the user's approval. The application adapter is implemented, but actual 250+ candle reconciliation remains unverified until a valid Pro credential is configured in repository/hosted secrets.

USD-to-GBP conversion now requests the exact historical date from the independent Frankfurter/ECB reference-rate service. It never carries a prior day's rate forward; if no exact dated rate exists, conversion is rejected. LSE pence quotes are converted to pounds by dividing by 100; GBP quotes are unchanged. The ECB reference rate is not an executable FX quote and may be unavailable on some US trading sessions, which must remain an explicit rejection rather than a guessed rate.

## Daily-bar and valuation hardening

The exchange freshness check compares the observation timestamp with the exchange's scheduled market-close timestamp in UTC. A daily candle dated today is rejected while that exchange session is still open; the most recent fully closed session is the required final bar. Regression tests cover both before-close rejection and after-close acceptance.

Paper portfolio valuation now uses the same independent full-OHLC reconciliation as the scanner before marking any held position. The dashboard uses one `load_reconciled_prices` entry point for scanner signals, open-position marks, broker equity/risk checks and backtest history; direct single-provider price reads are not used by the dashboard. If either price source or the dated FX conversion is unavailable, valuation raises an error; the dashboard must not use an unverified mark to pass risk checks or enable a new scan. Backtests remain historical research only and now require cross-provider reconciliation for the full requested history.

## Transaction recovery and account-ledger consistency

Paper-account writes now use a separate `transaction_store.py` boundary:
- A cross-platform file lock serializes account reads, recovery and commits across Streamlit worker processes.
- A complete after-state is written to a write-ahead transaction journal before the account file is atomically replaced.
- The account file and journal are flushed to disk; directory metadata is flushed on POSIX after replacement.
- The account-file replacement is the commit point. On restart, recovery removes a journal if the account is already at its after-state, or discards an uncommitted intent if the account is still at its before-state.
- If persisted state matches neither side, or the journal checksum is invalid, loading fails closed and requires manual reconciliation. The system does not guess which ledger to keep.
- Buy, sell, risk-lock/day-rollover and trailing-stop/high-water changes are committed as complete snapshots. Cash, open positions and closed-trade history therefore move together.
- Broker sessions carry an expected state revision. A second stale session cannot overwrite a newer account transaction; it receives a concurrent-state error and must reload.
- Dashboard-only metadata saves verify the financial ledger has not changed and preserve the latest financial fields from disk.

The regression suite includes prepared-intent recovery, post-replacement recovery, unknown intermediate state, corrupt journal, stale concurrent broker sessions, buy/sell ledger reconciliation, durable trailing stops, and dashboard metadata writes that must not overwrite newer trades.

Fault-injection coverage now simulates process death at each durable commit boundary: after the journal is flushed, after the account replacement is flushed, and immediately before journal cleanup. Thirty repeated interrupted commits are recovered and checked against the exact before/after snapshot. A further nine subprocesses are terminated abruptly with `os._exit` at the journal-durable, state-durable and pre-cleanup boundaries, bypassing Python cleanup handlers; the parent process then performs recovery. A separate 100-commit sequence is then read from a fresh Python process. Eight concurrent worker processes race to commit from one revision; exactly one may commit and all stale revisions must be rejected. Fee tests reconcile entry gross, entry fee, exit gross, exit fee, net proceeds and realised P/L to the penny-level stored precision. Invalid negative cash and non-finite position values are rejected before commit. Clean account loads now validate the ledger even when no recovery journal exists, so a corrupted account cannot bypass checks merely because the last transaction completed. A 120-cycle dashboard/broker interleaving test persists scan metadata and financial changes independently, reloads after every cycle, and launches a fresh process every ten cycles. Legacy account defaults are persisted before a broker revision is established. Financial-ledger revision checks are deliberately separate from dashboard metadata revisions: a broker commit carries only the financial fields it owns forward, preserving newer scan/display metadata, while a concurrent financial change still rejects a stale broker session.

The latest completed hosted run for this expanded fault-injection set reported 54 passing tests, including the nine abrupt subprocess terminations, 120 dashboard/broker interleaving cycles, clean-load corruption rejection and broker/dashboard revision-interleaving regressions. Python compilation and `pip-audit` passed. The hosted live-provider step is conditional on `OHLC_API_KEY`; a successful workflow does not mean live market data was verified when that secret is absent.

This is application-level crash recovery for a single JSON account file. It is not a substitute for replicated storage, off-host backups, or a production database. Backups and restore drills remain separate release-readiness checks.

## Repository security checks

The GitHub branch metadata was inspected during the V51 audit. Both `main` and `v51-market-data-integrity` currently report `protected: false`, with required status checks disabled. The repository rulesets endpoint returned an empty list. This means passing CI is not currently enforced before changes can be pushed or merged. The connected GitHub capability available to this workflow can read these settings but cannot write branch-protection/ruleset settings, so this remains an administrator action.

Before release, configure branch rules for both `main` and the eventual release branch:
- Require pull requests before merging; prohibit direct pushes to `main`.
- Require the V51 market-data validation and CodeQL checks.
- Require branches to be up to date before merging.
- Require at least one independent approval where practical.
- Dismiss stale approvals after new commits and require conversation resolution.
- Restrict force pushes and branch deletion.
- Enable secret scanning and push protection where available.

V51 now includes weekly Dependabot updates for pip and GitHub Actions, a `pip-audit` CI step, and scheduled CodeQL Python analysis. These workflows are not a substitute for repository-enforced branch rules or GitHub secret-scanning settings.

## Tests

The independent adapter and reconciliation tests use mocked provider responses. They verify symbol mapping, secret handling, pagination, all-four-field OHLC reconciliation, missing-session rejection, exact-date FX rejection, and no-forward-fill historical FX behaviour. They do not establish live provider access or prove that current market prices reconcile.

After configuring `OHLC_API_KEY`, run `python scripts/live_data_audit.py` to retrieve both providers' live 2-year histories, reconcile every OHLC field, calculate the latest EMA20/50/200, Wilder RSI14 and Wilder ATR14 values, and audit dated FX coverage for every US trading session. The script is read-only and never modifies the paper account state.

Run locally:

```bash
python -m pip install -r requirements.txt
python -m compileall -q .
python -m unittest discover -s tests -v
```

GitHub Actions runs compile and the complete discovered unit-test suite on this branch. A green mocked adapter test does not establish that a second live data provider is available, that all four actual instruments reconcile, or that deployment has been approved.

## Safety boundary

This branch is research/validation work. It does not connect to Trading 212, place real orders, alter the existing paper account file, or deploy itself. Do not merge until the independent feed adapter, real-market-calendar coverage, dated FX integration, and dashboard-to-shared-engine tests have passed.


## Paper-account backup and restore verification

The transaction store now exposes a checksummed JSON snapshot operation. It first recovers any pending journal under the account lock, validates the financial ledger, and writes a versioned snapshot through the same fsync/atomic-replace primitive. Restore validates the format, ledger and SHA-256 state digest before committing through the write-ahead journal. It requires the caller to provide the expected current target revision, preventing a stale restore from overwriting a newer account.

Hosted regression coverage checks an exact snapshot round trip, tampered-backup rejection without target mutation, and stale-target rejection. These are local snapshot mechanics and application-level restore tests only. They do not constitute an off-host backup, cloud retention policy, credential isolation, independent storage, or a disaster-recovery drill. A real off-host backup destination and restore into a separately provisioned environment remain release blockers.


### Extended backup fault-injection coverage

The backup writer now exposes test-only fault-injection boundaries after the temporary snapshot has been fsynced and after the atomic replacement plus directory fsync. Regression tests terminate a child process at both boundaries: before replacement the previous backup remains byte-for-byte intact; after replacement the new backup must parse and pass its checksum. Additional tests reject malformed JSON, unsupported backup versions and invalid financial ledgers; repeat restore 25 times with a fresh expected revision each time; and race a backup process against a transaction process, verifying the backup represents one complete lock-serialized before/after revision.

These tests simulate process termination and concurrent application processes. They do not prove power-loss behavior, storage-controller cache guarantees, off-host replication or recovery from physical media loss.


Latest hosted verification for the extended backup fault-injection suite: 62 tests passed, including pre/post atomic-replacement process termination, malformed and unsupported backup rejection, invalid-ledger rejection, 25 repeated restore cycles, and simultaneous backup/transaction activity. The hosted dependency audit and CodeQL analysis also passed on the tested code revision. This is still not evidence of off-host disaster recovery or physical power-loss durability.


### Isolated-environment restore drill

The restore API accepts an optional fault-injection hook forwarded to the transactional commit boundary. This permits subprocess termination during a restore and verification that a fresh process recovers the separate target to either its exact pre-restore snapshot or the exact backed-up snapshot. V51 tests also create a distinct recovery-target directory and account file, restore a checksummed backup there, verify the original source account remains unchanged, and reject a tampered backup without changing either account.

These are isolated-directory and process-restart tests within the same test host. They are not proof of recovery onto a different physical machine, cloud account, storage provider, or off-site backup service. A provisioned independent host and separately controlled backup credentials remain required for the genuine disaster-recovery drill.


### Independent hosted-runner disaster-recovery exercise

The V51 workflow now has two dependent jobs on separate GitHub-hosted Ubuntu runners. Runner one creates a checksummed paper-account backup and manifest, then transfers them using a short-lived Actions artifact. Runner two starts from a fresh hosted environment, downloads the artifact, creates a distinct target account, restores the snapshot, and independently reconciles the restored state digest and recovery marker. It also checks that no transaction journal remains.

This demonstrates cross-runner transfer and restore through GitHub Actions artifact storage. It does not establish off-site retention, independent cloud-account credentials, long-term backup immutability, recovery from GitHub service unavailability, or recovery onto a separately administered customer-controlled host. The artifact is retained for one day for the drill only. Release remains NO-GO until the workflow passes and the broader off-site recovery requirements are independently met.


### Expanded cross-runner recovery fault injection (December 2026)

The hosted recovery workflow now creates a self-contained recovery kit alongside the paper-account snapshot. The kit includes the exact transaction-store implementation, restore drill utility, and a separately downloaded `filelock` wheel. The second hosted runner deliberately performs no repository checkout and installs the dependency from the artifact with package-index access disabled. This demonstrates that a previously created recovery bundle can be restored when the source repository cannot be checked out at restore time, provided the GitHub Actions workflow and artifact service remain available.

The manifest independently records SHA-256 hashes for the raw backup bytes, transaction-store module and restore utility. The restore runner verifies those hashes before parsing or applying the snapshot. GitHub's artifact upload/download action also reports and verifies the archive digest during transfer; this transport check is additional to the application-level manifest and state-envelope hashes.

The negative tests mutate backup bytes, remove the manifest and truncate the JSON backup. Each invalid package must be rejected before target mutation. A deliberately absent artifact download is also attempted in a separate job; the workflow passes that check only when the download action fails as expected. The valid backup path is separately tested with ten sequential restores into fresh target files and eight simultaneous restore contenders against one target revision. Exactly one concurrent contender may commit; the other seven must receive stale-revision rejection, and the final ledger must match the source snapshot.

The workflow's artifact upload step is fail-closed (`if-no-files-found: error`), and the restore job is gated on successful completion of the upload job. A locally truncated or incomplete artifact is rejected by the restore tests. The GitHub-hosted workflow cannot safely simulate a genuine mid-stream outage of GitHub's artifact blob service; such a test would require fault injection at the service/network boundary. A successful upload action and the artifact's reported archive digest are evidence of a completed transfer, not proof that every possible interrupted network transfer or service outage has been exercised.

**Repository outage boundary:** the self-contained kit removes the need to check out the source repository on runner two. It does not make the GitHub Actions workflow independently runnable if GitHub cannot serve the repository workflow definition, and it does not bypass GitHub artifact storage. If GitHub's artifact service is unavailable, the restore job cannot obtain the artifact. Real disaster recovery therefore still requires a separately administered backup destination outside the GitHub account/service boundary (for example, customer-controlled object storage in a separate cloud account), independent credentials, retention/immutability controls, and a restore procedure that can be launched without GitHub. No such external destination is configured or claimed here.

These tests use synthetic paper-account data only. They do not upload the user's real paper account, secrets, or trading credentials. The hosted artifact is retained for one day for this test. The V51 release gate remains NO-GO pending live market-data verification, enforced repository protection, and a genuinely independent off-service backup/restore path.


A separate deliberately truncated backup payload is also uploaded as its own test artifact and downloaded by another job. The receiving job confirms that the manifest is absent and the JSON payload is unparsable, so it cannot be mistaken for a valid backup. This tests delivery and rejection of an incomplete artifact payload. It does not simulate the GitHub upload service dropping a live connection mid-request; that service-level interruption remains outside the available fault-injection controls.


### Interrupted transfer and retry checks

The second-runner recovery kit now includes controlled transfer fault injection for both upload and download directions. Each simulated transfer writes half the payload to a staging filename, flushes it, then raises an injected interruption. The test asserts that no final backup filename is published and that the partial staging file is cleaned up. It then retries the full copy, verifies SHA-256 against the independently recorded backup digest, and repeats the same sequence for the download side. This validates the recovery tooling's atomic-publication pattern under an interrupted copy and a subsequent retry.

This does not inject a network fault into GitHub's artifact service itself. GitHub's upload/download actions remain responsible for their own transfer protocol and archive digest. A real GitHub artifact-service outage cannot be simulated from inside a hosted job that depends on that same service; an independently operated storage provider and credentials are still needed to test that failure domain.


### Offline dependency integrity check

The recovery-kit manifest now includes SHA-256 hashes for every bundled Python dependency wheel. Restore validation requires the wheel directory to contain exactly the manifest-listed wheel files, rejects missing or extra wheels, and verifies each wheel before restore. The workflow downloads the dependency wheel before creating the manifest, so the sealed file inventory includes the offline installation input as well as the recovery code and account snapshot.

This is an accidental-corruption and package-substitution check within the downloaded artifact. Because the manifest is stored beside the files it describes, it is not a cryptographic authenticity guarantee against an attacker able to replace the entire artifact. A detached signature or manifest anchored in a separately controlled account/key remains necessary for independent authenticity.


The restore workflow performs a standard-library-only preflight verification of the backup, recovery scripts and every dependency wheel before installing any bundled package. The restore program repeats the manifest checks after installation and before modifying the target. This prevents an unverified wheel from being executed merely to enable the later integrity check. The preflight still trusts the manifest delivered in the same artifact; detached signing and an independently anchored verification key remain necessary to establish authenticity across a hostile artifact-service boundary.


## Detached backup authenticity and external trust anchor

V51 now includes `scripts/backup_signature.py`, a verifier for detached Ed25519 signatures over the exact raw bytes of `manifest.json`. It uses the system OpenSSL executable and accepts the verification public-key path as a separate argument:

```bash
python scripts/backup_signature.py /path/to/recovery-artifact /secure/offline/backup-verify-public.pem
```

The signing authority must sign the manifest after the artifact has been assembled and before it is transferred to backup storage. For example, in a separately controlled signing environment, create an Ed25519 signature with `openssl pkeyutl -sign -inkey /secure/signing-private.pem -rawin -in manifest.json -out manifest.sig`. The private key must never be included in the repository, workflow logs, recovery artifact, or the same storage account as the backup. Restore operators must obtain the public key through an independently authenticated channel and verify the detached signature before trusting the manifest or installing any bundled code/dependency. A public key stored only beside the artifact is not a trust anchor.

Automated tests generate disposable keys solely to test valid-signature acceptance, manifest-tamper rejection, missing-signature rejection and missing-external-key rejection. Those ephemeral test keys do not authenticate production backups. The current hosted backup workflow does not yet receive a production signature or independently administered public key, so its existing SHA-256 checks remain corruption/transfer checks, not cryptographic provenance. Production detached-signature enforcement remains NO-GO until the signing key is provisioned and controlled outside the GitHub/recovery-storage trust boundary, and the verification key is supplied independently to the restore environment.

## Independent storage and GitHub-outage recovery boundary

The current cross-runner drill proves that a fresh GitHub-hosted runner can restore without checking out the repository, provided GitHub Actions can still serve the workflow and artifact. It does not prove recovery when GitHub Actions, GitHub artifact storage, the account, or its credentials are unavailable. No independent object-storage provider or credentials are configured in this project. Do not treat GitHub Actions artifacts as the independent backup copy.

The next production design requires a separately administered storage account/provider, separate credentials and access policy, encryption, object versioning/retention lock, lifecycle/retention policy, audit logs, and a restore operator able to retrieve the signed recovery kit without GitHub. The signing authority and verification-key distribution must not depend solely on that same storage account. A recovery drill must download from that external provider into a clean environment with network access to GitHub blocked, verify the detached signature before executing/installing any bundled content, restore the synthetic paper account, and reconcile its digest. Provider selection, account creation, credentials, retention settings and any paid service require explicit owner approval; none have been provisioned.

## Branch protection and independent repository verification status

The current integration can inspect repository rulesets (none were returned) but its attempt to read the main branch protection endpoint returned HTTP 403 `Resource not accessible by integration`. Earlier repository metadata recorded `protected: false` for main and V51. This integration cannot independently confirm current branch-protection settings or create/update them. An owner/admin must enable protection and provide an independently verifiable settings snapshot or grant a suitable read/write GitHub App permission. Required settings are listed in the repository security section above. Until verified, protection is unconfirmed and release remains NO-GO.

## Live market-data and FX reconciliation status

The read-only audit remains implemented in `scripts/live_data_audit.py`, but the latest hosted run reports `OHLC_API_KEY` is not configured and therefore did not query the secondary OHLC provider. No live reconciliation result may be inferred from mocked tests or a green CI job. The provider's paid tier/credential must be explicitly approved and configured before the 2-year OHLC and exact-session ECB FX audit can run. Missing exact-date FX remains a rejection, not a forward-filled value. No live orders are involved.


### Signed production restore gate (V51)

A separate production entry point, `scripts/production_restore.py`, now enforces detached Ed25519 authentication before it parses the artifact manifest or invokes the account restore operation. It requires four explicit inputs: the artifact directory, an externally provisioned verification public key, the target account path, and the expected current target-state digest. The restore command does not install or execute code bundled inside the artifact.

Example (only after a signing authority and independently distributed public key have been provisioned):

```bash
python scripts/production_restore.py /secure/recovery-artifact /secure/offline/backup-verify-public.pem /data/paper_state.json EXPECTED_CURRENT_STATE_SHA256
```

The signature covers the exact raw `manifest.json` bytes. Only after verification succeeds does the command run the existing manifest/file-inventory checks and call the transactional restore with the caller's expected target revision. Missing signatures, unavailable external keys, wrong keys and altered manifests fail before manifest parsing or target mutation; dedicated regression tests assert this ordering and no-mutation behaviour.

**Important separation:** the existing GitHub-hosted cross-runner drill still uses synthetic test artifacts and its in-artifact hash preflight; no production signing key or public-key secret is configured in that workflow. The new production restore command is not yet wired into that hosted drill because no independently controlled production verification key/signing service exists. Do not describe the current CI backup as cryptographically signed. Production restore remains NO-GO until key custody, signing, external storage and independently launched recovery are provisioned and tested.


### Portable signed recovery procedure (provider-neutral)

The recovery bundle now carries the transaction store, the cross-runner drill, the signature verifier and the production restore entry point. Its manifest records hashes for all four recovery components plus every offline dependency wheel. The manifest validator rejects missing, modified or additional wheel files and verifies the recovery-tool hashes. This makes the bundle portable to an independently provisioned recovery machine; it does not make a copy of the bundle or the verifier trustworthy by itself.

For a genuine GitHub-outage drill, the operator must first obtain the artifact from a separately administered storage provider using credentials that do not depend on GitHub. On the recovery machine, obtain the Ed25519 public key and a trusted copy of the restore program through separately authenticated channels. Verify the restore program's digest against an independently retained value before executing it. Install only the wheel from the bundle after its digest has been checked against the signed manifest, and only after the signature has been verified by the separately trusted verifier. Then run:

```bash
python /secure/recovery-tools/production_restore.py \
  /mnt/offline-backup/recovery-artifact \
  /secure/offline-trust/backup-verify-public.pem \
  /data/paper_state.json \
  EXPECTED_CURRENT_STATE_SHA256
```

The expected target digest must be obtained from a trusted current-state snapshot/operator record; do not substitute a guessed value or bypass the revision check. The restore command authenticates the exact raw manifest bytes before it parses the manifest, then checks backup, recovery-code and wheel hashes, and finally calls the transactional restore. A failed signature, missing external key, invalid manifest, incomplete bundle or stale target must stop recovery without overwriting the account.

**What is and is not connected:** the repository now contains a provider-neutral offline restore procedure and a portable signed restore command. No external storage provider, bucket, independent credentials, signing service, production public key, or off-GitHub recovery host has been provisioned. Therefore this is not yet a genuinely independent end-to-end recovery drill and no GitHub-outage recovery claim is made. The next integration step requires an owner-approved storage account/provider and independently controlled credentials; only then can an upload/download and restore test be run with GitHub access blocked. Do not put storage credentials or signing private keys in this repository, workflow logs or recovery artifact.
