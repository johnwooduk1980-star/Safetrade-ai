# SAFETRADE independent AWS backup and recovery

This integration is paper-state backup only. It does not connect to a broker, submit orders, change strategy/risk configuration, or enable live trading.

## Current target

- S3 bucket: `safetrade-ai-independant-backups` (confirmed visible in account `930307946704` from CloudShell on 2026-12-05). The spelling is **independant** (not independent).
- Region: `eu-north-1` (Europe/Stockholm; this is the region shown in the AWS console screenshots)
- Target default retention: 30 days, Governance mode (not yet configured; console currently shows Default retention Disabled)
- Versioning and Object Lock are both enabled in the console; verify via CLI before applying retention
- Public access block: **not yet verified**; the supplied screenshots do not show this setting
- Default encryption: SSE-S3 (Amazon S3 managed keys); confirm the exact CLI response before relying on the setting
- Signing: AWS KMS asymmetric RSA-3072 SIGN_VERIFY key; private key material remains in KMS

CloudShell `get-caller-identity` confirmed account `930307946704` under `AccountFullAccessRole`. `list-buckets` returned `safetrade-ai-independant-backups`, and `list-objects-v2` against that exact name succeeded with an empty result (bucket currently contains no listed objects). The console screenshots showed region `eu-north-1`, Versioning Enabled, Object Lock Enabled, Object Lock default retention Disabled, and default encryption set to SSE-S3. They did not show the Public Access Block controls. The earlier `NoSuchBucket` results came from using the different spelling `independent` rather than the actual `independant`.

## Read-only S3 endpoint diagnostic

The CLI also provides a `diagnose` command. It reports the active account, caller ARN, S3 client region and endpoint URL, whether the bucket appears in `ListBuckets`, and the individual outcomes/error codes for location, HEAD, versioning, Object Lock, public-access-block and encryption calls. It never writes to AWS.

Run it from the same CloudShell session where the mismatch was observed:

```bash
export SAFETRADE_S3_BUCKET=safetrade-ai-independant-backups
export SAFETRADE_AWS_REGION=eu-north-1
python scripts/aws_backup.py diagnose
```

The command is designed to distinguish a bucket-list visibility result from per-bucket API failures and to expose a configured custom S3 endpoint. It does not attempt to repair or configure the bucket.

## Diagnose the console / CloudShell mismatch (read-only)

In the same AWS console session where the bucket is visible, open CloudShell in `eu-north-1` and run:

```bash
aws sts get-caller-identity
aws s3api list-buckets --query 'Buckets[].Name' --output table
aws s3api get-bucket-location --bucket safetrade-ai-independant-backups --region eu-north-1
```

Expected:
- The account ID from `get-caller-identity` is the account that owns the bucket.
- The bucket name appears in `list-buckets`.
- `get-bucket-location` returns `eu-north-1`.

If the bucket is absent, stop. Do not run the configuration or upload commands. Recheck the AWS account/project switcher and CloudShell identity; do not guess at account IDs or create a second bucket. The Python preflight also fails closed if the expected account is set and differs, or if the bucket is not visible.

## Configure bucket controls

Install boto3 in the environment where the script will run:

```bash
python -m pip install 'boto3>=1.34,<2'
export SAFETRADE_S3_BUCKET=<exact-bucket-name-from-console>
export SAFETRADE_AWS_REGION=eu-north-1
export SAFETRADE_AWS_ACCOUNT_ID=<verified-12-digit-account-id>
python scripts/aws_backup.py preflight
```

Only after preflight identifies the correct account and bucket, and after reviewing the proposed changes:

```bash
python scripts/aws_backup.py configure
python scripts/aws_backup.py verify
```

The configure command is intended to apply the selected baseline. It is a write operation and must only be run after explicit operator approval. It applies:
- S3 Versioning = Enabled
- Object Lock default retention = Governance, 30 days
- Default encryption = SSE-S3 AES-256
- BlockPublicAcls, IgnorePublicAcls, BlockPublicPolicy, RestrictPublicBuckets = true

Object Lock is already enabled at bucket creation. The script refuses to configure a bucket where Object Lock is absent or the region differs.

## Create the external signing key (manual, only after account identity is confirmed)

The signing key is deliberately not created by CI and no key is stored in GitHub. In CloudShell, after confirming the intended account, run:

```bash
aws kms create-key \
  --description "SAFETRADE paper backup manifest signing" \
  --key-usage SIGN_VERIFY \
  --customer-master-key-spec RSA_3072 \
  --origin AWS_KMS \
  --region eu-north-1
```

Copy the returned KeyMetadata.KeyId or KeyMetadata.Arn locally, then create an alias:

```bash
aws kms create-alias \
  --alias-name alias/safetrade-backup-signing \
  --target-key-id <returned-key-id> \
  --region eu-north-1
```

The key policy must grant only the designated backup identity `kms:Sign` and the recovery identity `kms:Verify` (and `kms:GetPublicKey` if exporting the public key for an offline trust store). Do not grant routine backup identities permission to schedule key deletion or change key policy. Keep the private key material inside KMS. Use separate backup and recovery roles where possible.

Export the key identifier as an environment variable for the script:

```bash
export SAFETRADE_KMS_KEY_ID=arn:aws:kms:eu-north-1:<account-id>:key/<key-id>
```

Do not put the key ID, credentials, or policy secrets into the repository. The key ID is not secret, but keep account-specific values in deployment configuration.

## Run a paper-state backup

The script reads the exact bytes of the existing `paper_state.json`, validates that the root is an object and that any revision envelope is well formed, then:
1. Computes SHA-256 over the exact state bytes.
2. Creates a canonical JSON manifest with account, bucket, region, key, size, hash, revision and paper-only marker.
3. Signs the manifest using KMS RSA-PSS SHA-256.
4. Uploads state, manifest and detached signature to a unique S3 prefix using SSE-S3.
5. Reads all three objects back, verifies the KMS signature and state hash.

Run:

```bash
python scripts/aws_backup.py backup --state-file paper_state.json
```

A successful output includes the manifest, signature and state object keys. Save the manifest key in the incident/recovery record outside GitHub.

## Restore procedure

Restore verifies the detached KMS signature before parsing the manifest or writing to the destination. It then checks bucket/region/schema identity, state size, SHA-256, and the revision envelope. Writes use a temporary file, fsync and atomic replace.

Restore refuses to overwrite an existing target unless the operator supplies its exact expected-before SHA-256:

```bash
sha256sum paper_state.json
python scripts/aws_backup.py restore \
  --manifest-key <manifest-object-key> \
  --target-file paper_state.restored.json
```

For an existing target, add `--expected-before-sha256 <current-target-sha256>`. Prefer restoring to a new path first, independently reviewing the result and comparing its hash with the signed manifest before any controlled cutover.

## GitHub-independent recovery

A genuine GitHub-blocked recovery drill is not complete until:
- the backup exists in S3 and has been read back successfully;
- recovery uses an independent host, not a GitHub Actions runner;
- the host has a separately provisioned AWS recovery identity;
- it can access the S3 objects and KMS Verify operation without GitHub;
- trusted recovery code and the KMS key identity/public trust material are obtained independently;
- the complete restored ledger is reconciled against the original trusted snapshot, including cash, positions, trades, risk state, revision and exact file digest.

The repository tests use fake S3/KMS clients. They prove application logic only; they do not prove that the real AWS account, IAM policy, KMS key, bucket retention or network-isolated recovery works.

## Release gate

**NO-GO** until the actual account identity is matched, bucket controls verify, KMS key and least-privilege roles are configured, at least one real signed backup is read back, and an independent GitHub-blocked restore passes full ledger reconciliation. No CI workflow in this change accesses AWS credentials or changes AWS resources.

## Least-privilege IAM permissions

Do not use the account-wide `AccountFullAccessRole` for routine backup automation. Create a dedicated runtime role on the host that stores `paper_state.json`. Scope its S3 permissions to this bucket and its object prefix. A separate recovery role should have read-only S3 access and KMS Verify access.

The configuration operator needs the following bucket-level actions on the bucket ARN:
- `s3:GetBucketLocation`
- `s3:ListBucket`
- `s3:GetObjectLockConfiguration`
- `s3:GetBucketVersioning`
- `s3:GetEncryptionConfiguration`
- `s3:GetBucketPublicAccessBlock`
- `s3:PutBucketVersioning`
- `s3:PutBucketObjectLockConfiguration`
- `s3:PutEncryptionConfiguration`
- `s3:PutBucketPublicAccessBlock`

The backup role needs `s3:PutObject`, `s3:GetObject` and `s3:GetObjectVersion` on `arn:aws:s3:::<exact-bucket-name-from-console>/paper-state/*`, plus `s3:GetBucketLocation` and `s3:ListBucket` on the bucket ARN. It needs `kms:Sign` on the one signing-key ARN. The recovery role needs `s3:GetObject` on the same prefix and `kms:Verify` on that key. Do not grant either runtime role `s3:DeleteObject`, `s3:BypassGovernanceRetention`, `kms:ScheduleKeyDeletion` or `kms:PutKeyPolicy`.

The preflight currently calls `ListBuckets` to make account mismatch diagnostics explicit. If the production role must not have account-wide `s3:ListAllMyBuckets`, run preflight as an operator first and use a restricted preflight variant after the bucket is bound to a dedicated role.

## Daily automation on the SAFETRADE host

The state file lives beside `bot.py` as `paper_state.json`. The backup command is designed to run from that same persistent host using its attached IAM role (instance/task role or the host's supported workload identity), not long-lived access keys.

Example daily cron entry at 03:15 UTC:

```cron
15 3 * * * cd /opt/safetrade-ai && SAFETRADE_S3_BUCKET=<exact-bucket-name-from-console> SAFETRADE_AWS_REGION=eu-north-1 SAFETRADE_AWS_ACCOUNT_ID=<verified-account-id> SAFETRADE_KMS_KEY_ID=<kms-key-arn> /usr/bin/python3 scripts/aws_backup.py backup --state-file paper_state.json >> /var/log/safetrade-s3-backup.log 2>&1
```

This is an example for a Linux host with persistent disk and an attached IAM role. It is not installed by this repository change. Do not use this cron example on a host that does not retain the actual paper-state file between restarts. Configure monitoring/alerting for non-zero exit codes and missed backups before calling the schedule operational.

### systemd timer alternative

For a Linux SAFETRADE host managed by systemd, create a service and timer. Replace the account and key identifiers only after the AWS identity preflight has passed. The host must use an attached IAM role or another approved short-lived credential provider.

`/etc/systemd/system/safetrade-backup.service`:

```ini
[Unit]
Description=SAFETRADE paper-state signed S3 backup
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
User=safetrade
Group=safetrade
WorkingDirectory=/opt/safetrade-ai
Environment=SAFETRADE_S3_BUCKET=<exact-bucket-name-from-console>
Environment=SAFETRADE_AWS_REGION=eu-north-1
Environment=SAFETRADE_AWS_ACCOUNT_ID=<verified-account-id>
Environment=SAFETRADE_KMS_KEY_ID=<kms-key-arn>
ExecStart=/usr/bin/python3 /opt/safetrade-ai/scripts/aws_backup.py backup --state-file /opt/safetrade-ai/paper_state.json
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/opt/safetrade-ai
```

`/etc/systemd/system/safetrade-backup.timer`:

```ini
[Unit]
Description=Daily SAFETRADE paper-state backup timer

[Timer]
OnCalendar=*-*-* 03:15:00 UTC
Persistent=true
RandomizedDelaySec=5m
Unit=safetrade-backup.service

[Install]
WantedBy=timers.target
```

Enable only after AWS credentials, permissions, bucket verification and a successful manual backup:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now safetrade-backup.timer
systemctl list-timers safetrade-backup.timer
systemctl status safetrade-backup.service
journalctl -u safetrade-backup.service --since today
```

This systemd unit is a deployment example, not an installed service. Configure alerting on failed service runs and stale backup age; a timer without monitoring is not an operational backup control.

**Important bucket-name safeguard:** the repository does not know the bucket name from your AWS screenshot or account. The name shown in examples is a placeholder only. Set `SAFETRADE_S3_BUCKET` to the exact name you confirm in the AWS console. The CLI exits before making AWS calls if that variable is empty.


## GitHub OIDC read-only preflight (no static AWS keys)

The repository includes:
- `infra/aws/github-oidc-trust-policy.template.json`
- `infra/aws/github-oidc-preflight-policy.template.json`
- `.github/workflows/aws-readonly-preflight.yml`

This is a **manual, read-only preflight only**. It does not upload, delete, configure, or restore S3 objects. It does not enable live trading.

### One-time AWS administrator setup

1. In the AWS account that owns the intended backup bucket, create the IAM OIDC identity provider for `https://token.actions.githubusercontent.com` with audience `sts.amazonaws.com`, if it does not already exist.
2. Replace `<AWS_ACCOUNT_ID>` in the trust-policy template with the verified 12-digit account ID. Create an IAM role (for example, `SafetradeGitHubReadOnlyPreflight`) using that trust policy.
3. Replace `<EXACT_BUCKET_NAME>` in the permission-policy template with the confirmed bucket name. Attach the resulting policy to that role. Do not add write, delete, KMS-sign, or KMS-decrypt permissions to this preflight role.
4. In GitHub repository Settings → Secrets and variables → Actions → Variables, add:
   - `SAFETRADE_AWS_PREFLIGHT_ROLE_ARN`: the new role ARN
   - `SAFETRADE_AWS_REGION`: the confirmed bucket region
   - `SAFETRADE_AWS_ACCOUNT_ID`: the verified account ID
   - `SAFETRADE_S3_BUCKET`: the exact bucket name
5. Run Actions → **AWS read-only identity and backup preflight** → Run workflow on branch `v62-aws-independent-backup`.

The trust policy is deliberately restricted to this repository and this branch. If the branch name changes, update the trust policy deliberately. The workflow fails closed if account ID or bucket variables are missing or the caller account differs.

### Scope and limitations

- GitHub OIDC avoids long-lived AWS access keys in GitHub.
- This role only checks caller identity and bucket visibility/configuration. It cannot perform backups or restores.
- A separate runtime identity on the actual SAFETRADE host is still the preferred mechanism for scheduled state backups. Do not use a GitHub runner as a substitute for access to the host's persistent paper-state file.
- Do not grant this role broad administrator permissions, `s3:PutObject`, `s3:DeleteObject`, KMS signing, or KMS decryption.
- No AWS account resources are created by committing these templates. The one-time identity-provider and role setup must be performed by an authorised AWS administrator.


## Confirmed CloudShell findings (2026-12-05)

- Caller account: `930307946704`.
- Caller role: `arn:aws:sts::930307946704:assumed-role/AccountFullAccessRole/...`.
- `aws s3api list-buckets --query 'Buckets[].Name' --output json` returned `safetrade-ai-independant-backups`.
- `aws s3api list-objects-v2 --bucket safetrade-ai-independant-backups --max-items 1` succeeded and returned an empty result (`KeyCount` omitted by the displayed response; no object keys were listed).
- Console screenshots showed bucket region `eu-north-1`, Versioning Enabled, Object Lock Enabled, Default retention Disabled, and SSE-S3 default encryption.
- Public Access Block settings are not visible in the supplied screenshots and remain unverified.
- No bucket configuration or object upload has yet been performed. Next steps are read-only verification of location, encryption and public access block, followed by explicit approval before applying any configuration changes.
