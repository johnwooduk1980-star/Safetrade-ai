# SAFETRADE backup security review — draft findings

**Status:** design review only. This document does not enable AWS, change the live Streamlit app, or modify paper-account data.

## Scope and evidence

Reviewed the draft branch `safetrade-s3-backup-recovery` at commit `f9185fd14a134df1c6e1e223c46a97ab790fb9af`, including `app.py`, `s3_backup.py`, `bot.py`, the backup tests, workflow and README. The backup feature remains opt-in and PR #7 remains draft.

## Findings

### 1. Backup integrity is not backup authenticity

The SHA-256 values and read-back checks detect accidental corruption and incomplete writes. They do not establish the identity of the writer: an actor able to replace both the state object and its manifest can generate a matching digest pair.

**Required design improvement:** authenticate the manifest independently of the S3 write identity. Preferred options are a detached digital signature produced by a separately controlled signing service/KMS asymmetric key, or an equivalent independently protected immutable audit record. Restore must verify the signature against a pinned public key before trusting the manifest's object key, size or digest. A checksum alone must never be described as protection against a malicious writer.

### 2. Streamlit secrets currently permit long-lived AWS access keys

The current `app.py` copies `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` and `AWS_SESSION_TOKEN` from Streamlit secrets into the process environment. The README documents the standard boto3 credential chain. This is operationally convenient but permits static credentials to be configured in the hosted app.

**Required design improvement:** prefer a narrow HTTPS backup broker authenticated with a revocable, app-specific token or short-lived workload credential. The broker should assume a dedicated role and keep AWS credentials out of Streamlit. Do not silently remove the existing credential path until the actual deployed configuration is confirmed and a migration is approved. No AWS credentials or bucket configuration have been verified in this review.

### 3. Backup and recovery privileges need separation

The current uploader uses `PutObject`, `HeadObject` and `GetObject` to verify the uploaded object and manifest. In IAM, `HeadObject` is generally authorised through `s3:GetObject`; it is not a separate S3 permission. The uploader therefore has read access as well as write access.

**Required design improvement:** separate backup creation, backup verification/signing, and recovery identities where practical. Scope every permission to the exact bucket and prefix. Do not grant `s3:DeleteObject`, bucket administration, or broad account permissions to the application. Recovery should be a separately authorised process. Consider S3 Versioning and, where retention requirements justify it, Object Lock; configure lifecycle expiry for incomplete/orphaned uploads. These are recommendations, not configured controls.

### 4. Repository branch protection is absent

The GitHub branch metadata returned `protected: false` for both `main` and `safetrade-s3-backup-recovery`; the `main` response also showed protection disabled and no required status checks. This is a verified configuration gap, not a permissions-related unknown.

**Required action:** enable repository rules for `main`: require pull requests, require the CI status check, require at least one approval if an independent reviewer is available, dismiss stale approvals after new commits, require conversation resolution, and block force pushes/deletions. Keep the feature branch draft until reviewed. These settings have not been changed.

### 5. Dependency audit is a point-in-time check

The current workflow runs `pip-audit -r requirements.txt` and passed at the reviewed commit. This does not establish continuous alerting or code scanning. Dependabot/code-scanning status remains unverified.

**Required action:** enable Dependabot security updates/alerts and CodeQL or equivalent scanning in repository settings, then verify their results. Keep the scheduled or PR CI dependency audit.

### 6. Commit authenticity

The latest reviewed branch commit reports GitHub verification as `unsigned`. This does not prove malicious activity, but signed commits improve provenance.

**Recommended action:** enable vigilant mode/verified signatures where practical and require signed commits through repository rules if the user's workflow supports it.

## Safe implementation sequence

1. Preserve the current live Streamlit app and paper-state file; do not reset, migrate or redeploy during this review.
2. Agree the backup broker trust model and signature verification format before changing credential handling.
3. Implement broker client and signature-verification code on a separate draft branch with mocked tests only.
4. Add tests for forged manifest, altered object key, altered size/digest, wrong signing key, expired/revoked app token, broker timeout, replayed request and restore cleanup.
5. Provision AWS resources only through an authorised AWS administrator: private bucket, block public access, versioning, encryption, TLS-only bucket policy, lifecycle/retention, narrowly scoped roles and audit logging.
6. Test a synthetic state file in an isolated test bucket; restore to a new temporary directory and compare the exact bytes and parsed state.
7. Obtain independent review and explicit user approval before any merge or deployment.

## Current verified state

- Draft PR #7 remains open, draft and unmerged.
- The reviewed CI push and pull-request runs both passed: dependency audit reported no known vulnerabilities, compilation passed, and 24 tests passed (push run #57 and pull-request run #58; both logs show `24 passed in` the pytest output).
- No live AWS bucket, IAM role, lifecycle rule, versioning setting, signed manifest, or real restore has been configured or verified.
- No real hosted paper-account export has been obtained.
- Risk settings remain 0.5% per trade, 1% daily loss limit, 20% maximum position allocation and 5% maximum drawdown.
- No changes in this review have been merged or deployed.
