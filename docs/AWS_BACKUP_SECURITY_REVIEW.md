# SAFETRADE backup security review — draft findings

**Status:** design review only. This document does not enable AWS, change the live Streamlit app, or modify paper-account data.

## Scope and current evidence

Reviewed PR #7 on `safetrade-s3-backup-recovery` at verified branch head `2a111f3e8ecb07e04d103b2a63bf155c86858a32` (6 December 2026). PR #7 remains open, draft and unmerged.

The latest completed push workflow #74 and pull-request workflow #75 both ran on this head. Each actual Ubuntu job log shows dependency installation and Python compilation succeeded, `pip-audit -r requirements.txt` reported `No known vulnerabilities found`, and pytest reported **33 passed**. These are 33 tests executed twice, not 66 unique tests.

- [Push workflow #74](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47667961991)
- [Pull-request workflow #75](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47667968332)

## Findings

### 1. Checksum integrity is not authenticity

SHA-256 checksums and S3 read-back checks detect accidental corruption and incomplete writes. They do not establish writer identity: an actor able to replace both state object and manifest can create a matching digest pair.

A separate `signed_manifest.py` module now defines a fail-closed verifier boundary and tests mocked verification behaviour. It pins the accepted envelope fields and algorithm, checks the exact manifest-byte digest, rejects unknown key IDs, malformed signatures and verifier failures, and parses the manifest only after verification.

**Critical limitation:** this verifier is not yet called by `s3_backup.restore_to_isolated_directory`. The existing restore path still authenticates only through checksums and manifest consistency. Therefore backup authenticity is **not enforced during restore**, and the current feature must not be described as production-secure or production-ready.

Required next change: integrate mandatory signature verification before trusting any manifest field or object key. No unsigned fallback. The trusted public-key set must be provisioned independently of the uploader. Use mocked keys and fake verifier tests until an independently protected signing service/KMS exists. Test coordinated object+manifest substitution, wrong/revoked key, key rotation, signature failure, replay and cleanup.

### 2. Streamlit credential compatibility and broker migration

The current application supports AWS access-key values supplied through Streamlit secrets and boto3's credential chain. This is a compatibility constraint, not evidence that credentials are configured safely.

Preferred future architecture: a narrow HTTPS backup broker authenticated by a revocable app-specific token or short-lived workload credential. The broker holds AWS credentials and assumes a dedicated role. Do not silently remove the existing Streamlit secret path: retain and document compatibility until the deployed configuration is confirmed and a migration is explicitly approved. No AWS credentials or account access are available in this review.

### 3. Least privilege and S3 controls

The uploader currently uses `PutObject`, `HeadObject` and `GetObject` for read-back verification. S3 generally authorises `HeadObject` through `s3:GetObject`; it is not a separate IAM permission. The uploader therefore needs read access as well as write access under the current design.

Required design:
- Separate backup/uploader, signing and recovery identities.
- Scope permissions to the exact bucket and prefix.
- No application `s3:DeleteObject`, bucket administration or broad account permissions.
- Recovery is separately authorised and writes only into a new isolated destination.
- Private bucket with all public-access blocks enabled.
- TLS-only bucket policy and server-side encryption.
- S3 Versioning; assess Object Lock retention/legal-hold suitability against recovery and deletion requirements.
- Lifecycle expiry for orphaned/incomplete uploads, with retention tested against recovery objectives.
- CloudTrail data events or equivalent audit records for object access and recovery.

These are recommendations only. No bucket, IAM policy, KMS key, versioning, Object Lock, lifecycle rule, public-access block, TLS policy or audit logging has been configured or verified.

### 4. Repository protection

The previous GitHub branch API check on 6 December 2026 reported:
- `main`: `protected: false`, protection disabled, required status checks enforcement off.
- `safetrade-s3-backup-recovery`: `protected: false`, protection disabled, required status checks enforcement off.

A fresh branch-protection read in this monitoring cycle returned HTTP 403 (administration permission unavailable), so the above remains the last verified state, not a newly confirmed current read. Treat it as an unresolved repository configuration blocker. No settings have been changed. Recommended main-branch rules: require pull requests and successful CI checks, independent approval where available, dismiss stale approvals after new commits, resolve conversations, and block force pushes/deletions. Keep PR #7 draft pending security integration and independent review.

### 5. Dependency and code scanning

The two latest PR CI jobs each passed a point-in-time `pip-audit` run with no known vulnerabilities. This does not prove continuous Dependabot alerting or CodeQL/code scanning is enabled. Their repository settings and alert inventories remain unverified.

### 6. Commit provenance

The current branch head is reported by GitHub as unsigned. This is not evidence of malicious activity, but signed commits and verified provenance are recommended where the user's workflow supports them.

## Safe implementation sequence

1. Preserve the live Streamlit application and protected paper-state file.
2. Integrate mandatory signature verification into the isolated restore path, with no unsigned fallback.
3. Add adversarial tests for coordinated manifest/object substitution, unknown/revoked keys, key rotation, replay, partial upload, read-back failure and cleanup.
4. Keep the signer/verifier boundary mocked until a separately administered KMS/signing service exists.
5. Document and test a credential-broker migration while retaining current Streamlit secret compatibility.
6. Have an authorised AWS administrator provision and independently review the private bucket, versioning, encryption, TLS-only policy, retention/lifecycle, narrowly scoped identities and audit logging.
7. Test only synthetic state in an isolated test bucket; restore into a new temporary directory and compare exact bytes and parsed state.
8. Obtain independent review and explicit approval before any merge, AWS deployment or production account export.

## Current verified state

- PR #7 is open, draft, unmerged and undeployed.
- Latest verified branch head: `2a111f3e8ecb07e04d103b2a63bf155c86858a32`.
- Latest push #74 and pull-request #75: each 33 tests passed; dependency audit and compilation passed.
- The revisioned state-store workflow file is not present at this PR branch ref (GitHub contents API returned 404); no fresh three-platform matrix is evidenced by these backup runs. The previously reported 99-test matrix is historical only.
- Mocked signature-verifier boundary exists and is tested, but is not integrated into S3 restore.
- Main and feature branch protection are disabled.
- Dependabot/CodeQL status is not verified.
- No AWS resources, credentials, signing service or real restore have been configured or verified.
- No live Community Cloud paper-account export has been obtained.
- Approved risk settings remain 0.5% per trade, 1% daily loss limit, 20% maximum position allocation and 5% maximum drawdown.
- No merge, deployment, production-state access or modification has occurred.

## 7 December 2026 implementation update

The previous sections above describe the earlier unsigned restore design and are retained as historical review notes. The current PR head now integrates real P-256 ECDSA/SHA-256 verification into restore_to_isolated_directory.

Current implementation:
- Signature verification is mandatory before manifest JSON is parsed or any manifest-supplied field is trusted.
- The exact manifest bytes are bound by a SHA-256 digest inside a detached signature envelope.
- The accepted algorithm is fixed to ECDSA/SHA-256 on P-256; algorithm downgrades are rejected.
- Trusted public keys are passed to restore from an independent caller-controlled mapping. Unknown or revoked key IDs fail closed.
- The data object, manifest and detached signature are uploaded and read back independently. The signature object is the final commit marker.
- Restore validates the object key, manifest binding, digest and byte size before creating a new destination. It refuses an existing destination and removes a newly created destination if the final local write fails.
- The backup writer refuses to upload an unsigned backup.

The signing callback is an adapter boundary only. No independent signing service or KMS exists in this environment. The Streamlit save path does not currently pass a signing callback, so remote backup fails closed while the local save remains successful and reports the backup failure separately. This is intentional; do not configure a bucket and infer that remote backup is working.

The current test changes add genuine cryptographic signing with temporary P-256 keys and coordinated object/manifest substitution tests. No real key, AWS credential, AWS resource or paper-account data is used.

The revisioned JSON store research module and its multiprocessing/crash test suite have also been restored to this PR branch. A three-platform GitHub Actions matrix is now present. On commit 907199539b96b78cd81f198e7513634d6080f7ff, both push and pull-request matrix workflows completed successfully on Ubuntu, Windows and macOS; each platform ran 26 revisioned-store tests and 21 ECDSA/restore tests. The subsequent commit adds two more adversarial restore tests and the dependency floor update; its fresh matrix and backup CI are still in progress.

Remaining security work:
- Provision the trusted public-key set independently of the uploader and document key rotation/revocation.
- Add replay policy or explicitly document accepted historical-backup replay semantics.
- Move signature-object write authority to the signing service or otherwise prevent the uploader from replacing signature records; ECDSA prevents forgery, but separate storage authority improves tamper resistance and auditability.
- Integrate an independently protected signing broker/KMS before enabling remote backups from Streamlit.
- Complete the full current-head CI, including pip-audit and the added partial-upload/restore-cleanup tests.

No AWS resources have been configured or verified. No production deployment, merge, live state access or paper-account export has occurred.

## Fresh CI evidence — 7 December 2026, 04:19 UTC

Current tested code head before this documentation-only update: 02c534f7d02b54cde87176d2d3318f5ae0e1bc31.

The restored revisioned JSON state-store matrix has now completed successfully on all three platforms in both push and pull-request workflows:
- Push run 47748358216: Ubuntu, Windows and macOS all completed successfully.
- Pull-request run 47748366588: Ubuntu, Windows and macOS all completed successfully.
- Each platform log reports 26 revisioned-store tests and 23 genuine ECDSA/isolated-restore tests passed. These are 49 tests per platform, not 147 unique tests.
- The full S3 backup workflow passed on push run 47748358250 and pull-request run 47748366586. Each actual job log reports pip-audit clean, Python compilation successful and 53 pytest tests passed.

The first dependency audit after adding cryptography found seven advisories in cryptography 46.0.7. The dependency floor was raised to cryptography >=51,<52. The subsequent current-head audit reports no known vulnerabilities. Do not describe the earlier failed runs as successful; they exposed the version constraint issue and were superseded by the successful runs above.

The full S3 suite now includes two tests proving local paper-state save remains successful when the independent signing service is unavailable, while remote backup fails closed without contacting S3. This protects local persistence until a separately administered signer exists.

Repository branch-list reads currently report both main and safetrade-s3-backup-recovery as protected=false. The detailed branch-protection endpoint returns HTTP 403 because this GitHub integration lacks administration permission. No protection settings have been changed; an authorised repository administrator must configure them.

## Dashboard reconciliation and final matrix update — 7 December 2026

Current tested code head: 06fafc4052aba97aebf048376785a32bfd652b11.

The revisioned JSON store workflow now also runs the shared daily-bar dashboard execution service against the real PaperBroker class. Both push run 47748705141 and pull-request run 47748712171 completed successfully. Each run completed Ubuntu, Windows and macOS jobs; every platform log reports:
- 26 revisioned JSON store tests passed;
- 23 ECDSA and isolated restore tests passed;
- 9 dashboard-to-PaperBroker integration tests passed, with 4 subtests passed.

The full S3 backup integration workflow also completed successfully on push run 47748705156 and pull-request run 47748712113. Both actual logs report pip-audit clean, Python compilation successful, and 62 tests passed with 4 subtests. The tests include fail-closed local save behaviour when the independent signer is unavailable, partial signature upload, coordinated data/manifest replacement, and restore destination cleanup.

Dashboard integration coverage now verifies buy and sell cash/fee/trade-history reconciliation, risk-lock rejection, duplicate-candle idempotency, overnight gap fills, intraday stop fills, prior-close strategy-exit precedence, same-session entry/stop behaviour, and invalid/missing OHLC rejection. This is a research test harness around the current PaperBroker and shared execution function; it does not change the Streamlit app's production execution path.

Branch protection remains unresolved. The GitHub branch-list API currently reports main and safetrade-s3-backup-recovery as protected=false. The detailed branch-protection endpoint returns HTTP 403, and this integration has no branch-protection write action. An authorised repository administrator must configure the rules. No settings were changed.
