# SAFETRADE signed-backup design — draft

**Status:** architecture proposal only. No signer, KMS key, broker, AWS resource, credential, or production setting is created or enabled by this document.

## Security objective

A SHA-256 manifest detects accidental corruption, but it does not authenticate the backup writer. A principal able to replace both a state object and its manifest can calculate a matching digest. Restore must therefore fail closed unless the exact manifest bytes have a valid signature from a separately controlled signing identity.

## Trust boundaries

1. **Streamlit application / backup client:** may request a backup. It must not possess the signing private key or permission to sign arbitrary manifests.
2. **Backup storage identity:** may write state objects to one narrowly scoped prefix. It must not overwrite signatures, delete objects, administer the bucket, or use the signing key.
3. **Signing service:** independently validates the requested object identity and digest, then signs the exact manifest bytes. Its identity/key is separate from the Streamlit app and storage writer.
4. **Restore verifier:** has read-only access to backup objects and a pinned trusted public key. It verifies the signature before trusting any manifest-supplied object key, size, digest, timestamp, or format.
5. **Recovery operator:** separately authorises restore. Restore always targets a new isolated directory; never the live paper account path.

## Proposed signed record

Keep the current manifest fields and add a unique backup identifier and schema version. The detached signature record should contain only:
- envelope format/version;
- signature algorithm identifier;
- immutable key identifier;
- signature bytes (base64);
- digest of the exact signed manifest bytes.

The signature input must be domain-separated, for example the fixed UTF-8 prefix `SAFETRADE-BACKUP-MANIFEST-V1\0` followed by the exact manifest byte sequence. The signing service and verifier must use the same documented byte-level format. Do not parse and re-serialise JSON before signature verification.

The algorithm must be selected and pinned to an asymmetric signing key supported by the chosen KMS/service. Do not accept an algorithm supplied by an untrusted manifest. The verifier must reject unknown envelope versions, algorithms, key IDs, malformed signatures, and unexpected signature lengths.

## Required restore order

1. Validate caller-supplied bucket and object-key syntax; reject absolute paths, empty segments, dot segments, and mismatched manifest/signature key relationships before remote access.
2. Fetch the manifest bytes and detached signature envelope.
3. Validate the envelope's bounded size, version, pinned key ID, and fixed algorithm.
4. Verify the signature over the exact manifest bytes using a pinned public key. Any failure aborts restore.
5. Only after successful signature verification, parse the manifest and validate its schema, backup ID, object key, expected prefix, size, digest, and timestamp policy.
6. Fetch the named data object and verify exact byte length and SHA-256 against the authenticated manifest.
7. Parse the state as a JSON object and write it with exclusive creation into a new isolated directory.
8. On any failure, remove only the newly created isolated directory. Never write to or replace the live `paper_state.json`.

A matching SHA-256 value without a valid signature is not sufficient. Missing signature material must be a hard failure, not a compatibility fallback.

## Signing-service controls

- Authenticate the app with a revocable, app-specific token or short-lived identity; never accept long-lived AWS access keys from Streamlit as the preferred design.
- Permit signing only for an object that the service independently reads from the approved bucket/prefix and hashes itself. Do not blindly sign caller-provided digest or arbitrary bytes.
- Bind the signed manifest to bucket, exact object key, object version ID where available, byte size, digest, backup ID, creation time, and schema.
- Apply rate limits, request-size limits, replay/idempotency handling, audit logging, and explicit key-rotation procedures.
- Keep signing permissions separate from S3 write permissions. The app and storage writer must not be able to invoke unrestricted KMS signing.
- Do not grant delete, bucket-administration, or broad account permissions to the app.
- Store signatures in a location/prefix writable only by the signing service, or use an independently protected immutable audit record. A signature stored beside a manifest is not useful if the untrusted writer can also replace the signature.

## Adversarial test plan (mocked only)

Before implementing cloud integration, add unit tests proving that restore rejects:
- missing signature or signature object;
- altered manifest bytes after signing;
- a signature from the wrong public key;
- unknown key ID or algorithm downgrade;
- a forged manifest whose object key points outside the approved prefix;
- altered object key, version ID, size, digest, backup ID, or timestamp;
- altered data bytes even when the attacker also updates the unsigned S3 metadata;
- malformed/oversized signature envelopes and malformed manifest JSON;
- replayed or duplicated backup IDs where policy requires uniqueness;
- signer timeout, rate-limit response, and unavailable signing service;
- cleanup after each failed verification without touching pre-existing files or live state.

Tests must use fake keys and fake object storage. They must not contact AWS, use real credentials, or upload any user paper-account data.

## Rollout gates

1. Agree the trust model and key-management approach.
2. Implement a pure signer/verifier interface with fake implementations and adversarial tests on a separate draft branch.
3. Independently review the cryptographic format and key-rotation/revocation process.
4. Provision private test resources only through an authorised AWS administrator; verify bucket public-access block, TLS-only policy, versioning, encryption, retention/lifecycle, IAM separation, and audit logging.
5. Run synthetic-state backup and isolated restore in a test bucket; compare exact bytes and parsed values.
6. Obtain explicit approval before changing Streamlit secrets, deploying, merging, or touching the live paper account.

## Explicit non-goals

This proposal does not configure AWS, prove a backup exists, create a real backup, obtain the live paper-account export, enable continuous monitoring, or establish trading performance. SAFETRADE remains paper-only. Current approved risk settings remain unchanged.

## Implementation status — 7 December 2026

The repository now implements P-256 ECDSA/SHA-256 verification in the isolated restore path. Restore requires a caller-supplied independently trusted public-key mapping, verifies the detached signature over the exact manifest bytes before parsing them, rejects unknown keys and has no unsigned fallback. The backup writer requires an injected signer callback and self-verifies its response before uploading the data, manifest and detached signature object.

The current Streamlit save path does not have an independently protected signing broker/KMS and does not supply the signer callback. When remote backup is configured without that callback, the backup is refused while local state persistence remains successful. This fail-closed behaviour is deliberate.

Temporary P-256 keys and fake S3 are used only in tests. No private key, AWS credential or signing service is configured. The public-key trust set must be provisioned separately from the backup writer before any real restore can be authorised.

The detached signature object currently resides alongside the manifest in the same bucket prefix. The ECDSA signature prevents an uploader from forging a modified manifest, but the storage authority should be further separated so the uploader cannot replace signature records. Replay semantics also require an explicit policy.

A three-platform revisioned-state-store workflow has been restored to PR #7. Fresh results on commit 907199539b96b78cd81f198e7513634d6080f7ff passed on Ubuntu, Windows and macOS. The next revision adds partial-signature-upload and restore-cleanup tests; its CI is pending completion.

This is a research/draft implementation, not production backup readiness. No AWS resource, KMS key, IAM policy, production setting, deployment or live account file has been configured or changed.

## Fresh cross-platform verification — 7 December 2026

At tested code head 02c534f7d02b54cde87176d2d3318f5ae0e1bc31, both the push and pull-request revisioned-state-store workflows completed successfully on Ubuntu, Windows and macOS. Each platform log records 26 revisioned-store tests plus 23 ECDSA and isolated-restore tests passing. The separate full S3 push and pull-request workflows each passed 53 tests, passed Python compilation and reported no known vulnerabilities from pip-audit.

The dependency constraint is now cryptography >=51,<52 because the first audit found advisories in 46.0.7. The current successful audit is the evidence for the updated constraint.

The Streamlit app still has no independently protected signing broker/KMS configured. Local paper-state saves remain successful; remote backups intentionally fail closed until that signer is provisioned. No AWS resources or real signing keys have been created.

## Dashboard reconciliation and final matrix update — 7 December 2026

Current tested code head: 06fafc4052aba97aebf048376785a32bfd652b11.

The revisioned JSON store workflow now also runs the shared daily-bar dashboard execution service against the real PaperBroker class. Both push run 47748705141 and pull-request run 47748712171 completed successfully. Each run completed Ubuntu, Windows and macOS jobs; every platform log reports:
- 26 revisioned JSON store tests passed;
- 23 ECDSA and isolated restore tests passed;
- 9 dashboard-to-PaperBroker integration tests passed, with 4 subtests passed.

The full S3 backup integration workflow also completed successfully on push run 47748705156 and pull-request run 47748712113. Both actual logs report pip-audit clean, Python compilation successful, and 62 tests passed with 4 subtests. The tests include fail-closed local save behaviour when the independent signer is unavailable, partial signature upload, coordinated data/manifest replacement, and restore destination cleanup.

Dashboard integration coverage now verifies buy and sell cash/fee/trade-history reconciliation, risk-lock rejection, duplicate-candle idempotency, overnight gap fills, intraday stop fills, prior-close strategy-exit precedence, same-session entry/stop behaviour, and invalid/missing OHLC rejection. This is a research test harness around the current PaperBroker and shared execution function; it does not change the Streamlit app's production execution path.

Branch protection remains unresolved. The GitHub branch-list API currently reports main and safetrade-s3-backup-recovery as protected=false. The detailed branch-protection endpoint returns HTTP 403, and this integration has no branch-protection write action. An authorised repository administrator must configure the rules. No settings were changed.
