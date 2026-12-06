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
