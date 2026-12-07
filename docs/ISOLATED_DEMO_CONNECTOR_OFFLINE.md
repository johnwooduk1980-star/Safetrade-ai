# Isolated Trading 212 demo connector — Render deployment design

Status: CONCRETE TRANSPORT AND SECRET-PROVIDER CODE PREPARED / OFFLINE TESTS PASS. No service, IP set, secret value, broker request or deployment has been created.

## Selected host

**Render background worker in a dedicated workspace environment.** Use a dedicated outbound IP set in the same region as the worker. Render documents that dedicated IPs require a Pro workspace or higher plus an additional monthly fee; each IP set contains three IPv4 addresses and is region-scoped. Obtain the actual IP set from the Render dashboard after purchase/creation and verify it from the running worker before configuring Trading 212 IP restrictions.

The worker must remain separate from the existing Streamlit Community Cloud dashboard. Do not put broker credentials into Streamlit or GitHub Actions.

## Private secret storage

Use Render's service-level Environment Variables as the private secret store for this isolated worker. Render documents that service environment variables are intended for sensitive credentials and are configured in the service dashboard rather than committed in source. Configure exactly:
- `TRADING212_DEMO_API_KEY`
- `TRADING212_DEMO_API_SECRET`

Do not populate either value until the Trading 212 demo key has been separately created with verified read-only permissions. No values belong in a Blueprint, repository, CI secret, log, local file, browser or chat. The code provider reads only those two exact names and fails closed if missing.

## Real HTTP transport

`RequestsDemoTransport` is now the concrete Python HTTP transport. It:
- uses a private `requests.Session` with ambient proxy/netrc environment configuration disabled;
- accepts only the exact HTTPS demo account-summary URL;
- rejects live host, HTTP, lookalike host, query/fragment and alternate paths;
- requires the exact bounded connect/read timeout;
- requires certificate and hostname verification (`verify=True`);
- disables redirects;
- has no retry adapter configured;
- exposes no generic HTTP method and closes the response after parsing.

The client only accepts HTTP 200 and a JSON object. All other status codes, including redirects, 401/403, 429 and server failures, fail closed. It makes one attempt and never retries an uncertain result.

## Important limits

- Unit tests use fake sessions and dummy credentials; they do not contact Trading 212.
- Code flags and unit tests cannot prove Render's real egress address, provider secret access controls, DNS/TLS behaviour or the vendor's current key scopes.
- Render dedicated IP sets contain multiple addresses; Trading 212's exact IP allowlist requirements must be confirmed before activation.
- Host deployment, billing, environment secret entry and network verification require explicit owner action and approval. No paid resource has been created.
- A separate independent reviewer should review the transport and host controls before any authenticated request.

## Independent second-pass review\n\nReviewed the implementation separately from the initial implementation pass. The fixed URL/path, HTTPS-only transport, TLS verification, redirects disabled, bounded timeout, disabled ambient proxy/netrc configuration, exact secret-name allowlist, generic exception handling, single-attempt behaviour and response closure are covered by code inspection and offline tests. No actual DNS, TLS handshake, Render egress, secret-dashboard ACL or Trading 212 permission verification was possible because nothing has been deployed or authenticated. A separate human reviewer is still required before the first broker request.\n\nLatest offline workflow: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47831406032 (all steps passed).\n\n## Required deployment checklist

1. Approve the Render Pro workspace and dedicated IP recurring costs.
2. Create a separate worker service in the selected region; do not modify the Streamlit app.
3. Create the dedicated outbound IP set and record the provider-issued addresses.
4. Verify the actual worker egress addresses using a non-secret IP-check request; compare every address with the assigned set.
5. Configure the two secret names in Render's service Environment page only after the key permissions are verified.
6. Confirm worker logs and observability never include request headers, response bodies or secret values.
7. Confirm the Trading 212 demo key is read-only and restricted to the verified egress IP set.
8. Complete independent review and obtain separate explicit approval before the single account-summary GET.

Until all gates are satisfied, no worker is deployed and no authenticated broker request is made.
