# SAFETRADE independent AWS backup and recovery

This integration is paper-state backup only. It does not connect to a broker, submit orders, change strategy/risk configuration, or enable live trading.

## Current target

- S3 bucket: `safetrade-ai-independent-backups`
- Region: `eu-north-1` (Europe/Stockholm; this is the region shown in the AWS console screenshots)
- Default retention: 30 days, Governance mode
- Versioning and Object Lock must both be enabled
- Public access block: all four controls enabled
- Default encryption: SSE-S3 (AES-256)
- Signing: AWS KMS asymmetric RSA-3072 SIGN_VERIFY key; private key material remains in KMS

The bucket was created successfully in the console, but CloudShell later returned `NoSuchBucket`. The CloudShell screenshot showed caller account `930307946704` and an `AccountFullAccessRole` assumed role. That is not enough to prove the console bucket belongs to that account. A bucket ARN such as `arn:aws:s3:::bucket-name` does not include its owning account ID.

## Diagnose the console / CloudShell mismatch (read-only)

In the same AWS console session where the bucket is visible, open CloudShell in `eu-north-1` and run:

```bash
aws sts get-caller-identity
aws s3api list-buckets --query 'Buckets[].Name' --output table
aws s3api get-bucket-location --bucket safetrade-ai-independent-backups --region eu-north-1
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
export SAFETRADE_S3_BUCKET=safetrade-ai-independent-backups
export SAFETRADE_AWS_REGION=eu-north-1
export SAFETRADE_AWS_ACCOUNT_ID=<verified-12-digit-account-id>
python scripts/aws_backup.py preflight
```

Only after preflight identifies the correct account and bucket:

```bash
python scripts/aws_backup.py configure
python scripts/aws_backup.py verify
```

The configure command is idempotent for the selected baseline and applies:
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
