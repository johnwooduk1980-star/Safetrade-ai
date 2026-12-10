# Trading 212 demo-only authentication design

Status: DESIGN / OFFLINE TESTS ONLY. No network client, credential retrieval, API request, order submission, dashboard change or deployment is included.

## Objective and boundary

Prepare a separate, read-only authentication boundary for a future Trading 212 demo connection. The current Streamlit PaperBroker remains independent. This component is not imported by the dashboard and has no order-placement capability.

Trading 212's published API currently documents two distinct origins:
- Demo: https://demo.trading212.com/api/v0
- Live: https://live.trading212.com/api/v0

The API is marked beta. The vendor documents HTTP Basic authentication using API key as username and API secret as password. The vendor's key-generation guidance allows selecting permissions and recommends IP restrictions; the secret is displayed only once. The exact read-only permission names and endpoint availability must be confirmed in the Trading 212 UI and current OpenAPI schema before credentials are created.

Sources checked 2026-12-07:
- https://docs.trading212.com/api/section/general-information
- https://docs.trading212.com/api/section/authentication
- https://helpcentre.trading212.com/hc/en-us/articles/14584770928157-Trading-212-API-key

## Non-negotiable controls

1. **Demo host is a constant.** The only accepted origin is https://demo.trading212.com; the API root is /api/v0. No host, base URL, scheme, port, proxy target or redirect override is accepted from UI, environment variables, config files or callers.
2. **Reject live and all other origins.** Exact hostname and HTTPS scheme checks are required. Reject user-info, non-default ports, fragments, query strings in base URLs, suffix lookalikes, IP literals and HTTP. Disable redirects in the eventual HTTP transport; any redirect is a hard failure and must not forward Authorization.
3. **Read-only key only.** User must create a separate demo API key with the minimum read-only account/portfolio/history permissions. Do not select order, trading, transaction-write or other mutation permissions. If Trading 212 does not expose a clearly read-only scope, stop and do not authenticate. The application cannot downgrade an over-privileged key after issuance.
4. **Private secret store only.** The future provider is injected by the hosting platform's secret manager. No .env, source code, GitHub repository variables, command-line args, Streamlit UI, browser state, logs, screenshots, chat or local plaintext config. Do not add credentials to GitHub Actions. Missing provider/secret fails closed. Do not request credentials in this conversation.
5. **No secret diagnostics.** Credentials and Authorization header must never appear in repr, exception text, structured logs, tracing, metrics, HTTP debug logs or test output. Log only fixed event codes and status classes. Never log request headers or complete request objects. Redaction is defence-in-depth, not permission to log secrets.
6. **No order capability.** The implemented offline allowlist contains exactly one path: `GET /api/v0/equity/account/summary`. No account-info, instrument, portfolio, position or history paths are enabled yet. Any additional path requires separate OpenAPI verification, code review and tests. No generic request method, caller-supplied path, POST/PUT/PATCH/DELETE, order endpoint, cancel endpoint or mutation scope.
7. **No orders during authentication.** Initial validation consists of local config/secret-presence checks followed, only after a separate explicit future approval, by a minimal read-only demo identity/account-summary GET. It must not fetch order endpoints as a side effect, place a test order, or use a live endpoint.
8. **Transport security.** HTTPS only, normal certificate and hostname verification, no verify=False, bounded connect/read timeouts, no automatic retry of authentication requests, no redirect following, no request/response body logging. Pinning is not introduced without an operational certificate-rotation plan.
9. **Permission and environment evidence.** Before any authenticated test, independently confirm the API key is visibly Demo, its permissions are read-only, and its IP restrictions are appropriately configured. Record non-sensitive evidence only; never capture or store the secret.
10. **Separate approval gate.** This design does not authorise authenticated access. The user must explicitly approve the first read-only demo request after offline boundary tests pass. Order permission and order lifecycle testing are a later, separate approval gate.

## Proposed first-authentication sequence

1. Start a separate isolated demo-only process; no Streamlit production import path.
2. Load exactly two named values from the private secret provider. Reject missing, empty, malformed or unexpected values without echoing them.
3. Construct the fixed demo origin internally. Validate it again immediately before transport creation.
4. Construct Basic authentication in memory for a single request. Never persist the encoded header.
5. Make one GET to the fixed account-summary endpoint only after explicit approval. Do not follow redirects. No retry on timeout or ambiguous transport result.
6. On 200, validate response shape and record only a redacted success event and non-sensitive account metadata. On 401/403, report generic authentication/permission failure. On 429, stop and respect documented rate-limit reset; do not retry automatically. On any other failure, stop closed.
7. Discard in-memory credential references as far as the runtime permits. Python cannot guarantee zeroisation of immutable strings; minimise lifetime and avoid copies.
8. Keep the adapter disabled after the check. No strategy scheduling or order functionality is exposed.

## Offline verification matrix

- Exact demo origin accepted; live origin, lookalike domains, HTTP, custom ports, credentials-in-URL, path/query/fragment overrides rejected.
- Only explicitly approved GET endpoint identifiers accepted; all mutation verbs and order/cancel paths rejected.
- No generic URL/path input reaches transport.
- Missing/empty/malformed secret values fail closed; provider failure is generic and secret-free.
- Credential and Basic header objects have redacted repr; exceptions and logs do not reveal test dummy values.
- Redirect response is rejected without forwarding Authorization.
- TLS verification remains enabled; insecure transport options cannot be selected.
- Timeout, 401, 403, 429 and malformed response all fail closed without retries.
- Test transport records zero calls during configuration/auth-object construction and zero non-GET calls under all tests.
- Static scan confirms no live host, order endpoint or broker-write verb in runtime module.

## Not yet implemented or verified

- No secret-manager integration is selected or connected.
- The current implementation is a boundary helper only: it has no HTTP transport, redirect/TLS enforcement, timeout handling, response validation or live secret-store adapter. Those controls are requirements for a future transport, not implemented controls.
- No credentials have been created, supplied or read.
- No Trading 212 request has been made.
- No authenticated demo response, permissions or hosting egress IP has been verified.
- The exact read-only permission labels and selected read-only endpoints require confirmation against the current vendor UI/OpenAPI schema.
- No order, live or production capability is included.

Until the separate read-only demo request is explicitly approved and verified, status remains PAPER / OFFLINE RESEARCH ONLY.
