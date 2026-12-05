#!/usr/bin/env bash
# SAFETRADE AWS bootstrap for the confirmed paper-backup bucket.
# Default mode is read-only. Pass --apply to set S3 controls and create/reuse
# the asymmetric KMS signing key. No broker or trading APIs are used.
set -Eeuo pipefail

BUCKET="${SAFETRADE_S3_BUCKET:-safetrade-ai-independant-backups}"
REGION="${SAFETRADE_AWS_REGION:-eu-north-1}"
EXPECTED_ACCOUNT="${SAFETRADE_AWS_ACCOUNT_ID:-930307946704}"
ALIAS="alias/safetrade-backup-signing"
APPLY=0
[[ "${1:-}" == "--apply" ]] && APPLY=1
[[ $# -le 1 ]] || { echo "Usage: $0 [--apply]" >&2; exit 2; }

command -v aws >/dev/null || { echo "AWS CLI is required" >&2; exit 2; }
ACCOUNT="$(aws sts get-caller-identity --query Account --output text --region "$REGION")"
CALLER="$(aws sts get-caller-identity --query Arn --output text --region "$REGION")"
[[ "$ACCOUNT" == "$EXPECTED_ACCOUNT" ]] || {
  echo "STOP: expected account $EXPECTED_ACCOUNT, got $ACCOUNT ($CALLER)" >&2; exit 10;
}
echo "Account: $ACCOUNT"
echo "Caller: $CALLER"
echo "Bucket: $BUCKET"
echo "Region: $REGION"

aws s3api head-bucket --bucket "$BUCKET" --expected-bucket-owner "$ACCOUNT" --region "$REGION"
LOCATION="$(aws s3api get-bucket-location --bucket "$BUCKET" --query LocationConstraint --output text --region "$REGION")"
[[ "$LOCATION" == "None" ]] && LOCATION="us-east-1"
[[ "$LOCATION" == "$REGION" ]] || { echo "STOP: bucket region is $LOCATION, expected $REGION" >&2; exit 11; }

VERSIONING="$(aws s3api get-bucket-versioning --bucket "$BUCKET" --query Status --output text --region "$REGION")"
LOCK="$(aws s3api get-object-lock-configuration --bucket "$BUCKET" --query ObjectLockConfiguration.ObjectLockEnabled --output text --region "$REGION")"
[[ "$VERSIONING" == "Enabled" && "$LOCK" == "Enabled" ]] || {
  echo "STOP: versioning/Object Lock must already be enabled (versioning=$VERSIONING, lock=$LOCK)" >&2; exit 12;
}

echo "Current encryption:"
aws s3api get-bucket-encryption --bucket "$BUCKET" --output json --region "$REGION"
echo "Current Public Access Block:"
aws s3api get-public-access-block --bucket "$BUCKET" --output json --region "$REGION"
echo "Current Object Lock:"
aws s3api get-object-lock-configuration --bucket "$BUCKET" --output json --region "$REGION"

if [[ "$APPLY" -eq 0 ]]; then
  echo "READ-ONLY CHECK COMPLETE. No AWS resources changed."
  echo "Review the output, then rerun with --apply to enforce all four public-block controls,"
  echo "SSE-S3 AES256, 30-day Governance default retention, and create/reuse the KMS signing key."
  exit 0
fi

echo "Applying S3 Public Access Block (all four controls=true)..."
aws s3api put-public-access-block --bucket "$BUCKET" --region "$REGION" \
  --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true

echo "Applying SSE-S3 default encryption..."
aws s3api put-bucket-encryption --bucket "$BUCKET" --region "$REGION" \
  --server-side-encryption-configuration \
  '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'

echo "Applying 30-day Governance Object Lock default retention..."
aws s3api put-object-lock-configuration --bucket "$BUCKET" --region "$REGION" \
  --object-lock-configuration \
  '{"ObjectLockEnabled":"Enabled","Rule":{"DefaultRetention":{"Mode":"GOVERNANCE","Days":30}}}'

KEY_ARN="$(aws kms list-aliases --region "$REGION" --query "Aliases[?AliasName=='$ALIAS'].TargetKeyId | [0]" --output text)"
if [[ -z "$KEY_ARN" || "$KEY_ARN" == "None" ]]; then
  echo "Creating RSA-3072 SIGN_VERIFY KMS key..."
  KEY_ID="$(aws kms create-key --region "$REGION" \
    --description "SAFETRADE paper backup manifest signing" \
    --key-usage SIGN_VERIFY --customer-master-key-spec RSA_3072 \
    --origin AWS_KMS --query KeyMetadata.KeyId --output text)"
  aws kms create-alias --region "$REGION" --alias-name "$ALIAS" --target-key-id "$KEY_ID"
  KEY_ARN="$(aws kms describe-key --region "$REGION" --key-id "$KEY_ID" --query KeyMetadata.Arn --output text)"
else
  KEY_ARN="$(aws kms describe-key --region "$REGION" --key-id "$KEY_ARN" --query KeyMetadata.Arn --output text)"
  KEY_USAGE="$(aws kms describe-key --region "$REGION" --key-id "$KEY_ARN" --query KeyMetadata.KeyUsage --output text)"
  KEY_SPEC="$(aws kms describe-key --region "$REGION" --key-id "$KEY_ARN" --query KeyMetadata.CustomerMasterKeySpec --output text)"
  [[ "$KEY_USAGE" == "SIGN_VERIFY" && "$KEY_SPEC" == "RSA_3072" ]] || {
    echo "STOP: existing alias points to an incompatible KMS key ($KEY_USAGE/$KEY_SPEC)" >&2; exit 13;
  }
fi

echo "Verifying final S3 settings..."
aws s3api get-public-access-block --bucket "$BUCKET" --region "$REGION" --output json
aws s3api get-bucket-encryption --bucket "$BUCKET" --region "$REGION" --output json
aws s3api get-object-lock-configuration --bucket "$BUCKET" --region "$REGION" --output json
aws s3api get-bucket-versioning --bucket "$BUCKET" --region "$REGION" --output json
aws kms describe-key --region "$REGION" --key-id "$KEY_ARN" --output json
echo
echo "BOOTSTRAP COMPLETE"
echo "SAFETRADE_KMS_KEY_ID=$KEY_ARN"
echo "No IAM runtime/recovery roles were created: the actual SAFETRADE hosting platform and independent recovery host must be identified first."
echo "No backup or restore was attempted: this CloudShell session has not been shown to contain the production paper_state.json."
