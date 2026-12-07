# Isolated Trading 212 demo connector — offline implementation

Status: OFFLINE TEST HARNESS ONLY. No concrete HTTP client, credentials, broker request, deployment, dashboard integration or order capability is included.

## Separation

- The Streamlit Community Cloud paper dashboard remains unchanged.
- The connector is a separate Python module and is not imported by the dashboard.
- Its only public operation is `fetch_account_summary()`.
- The only URL is assembled internally from the fixed demo origin and the single allowlisted path: `GET /api/v0/equity/account/summary`.
- There is no generic request method, caller-supplied URL, method, path, order method or cancel method.

## Transport contract

A future hosting adapter must provide the injected `DemoTransport.get` interface and must:
- use HTTPS with certificate and hostname verification enabled;
- use the bounded connect/read timeout supplied by the client;
- disable redirect following and reject all 3xx responses;
- make no automatic retries, particularly after timeouts or ambiguous outcomes;
- never log headers, request objects, response bodies or exception text that may contain secrets;
- enforce outbound network policy so the only destination is `demo.trading212.com:443`.

The current module passes `verify_tls=True`, `allow_redirects=False` and a bounded timeout to the injected transport. This is a contract, not proof that a real transport or hosting platform enforces it. No real transport is supplied.

## Static-egress hosting requirement

The existing Streamlit Community Cloud dashboard is not used as the credential-bearing connector host. A separate service must be selected only if it can provide:
1. a dedicated, stable outbound IPv4 address (or documented stable egress range);
2. outbound allowlisting to the Trading 212 demo host over TLS;
3. private secret storage and restricted operator access;
4. isolated logs with secret redaction;
5. a deployment process independent of the paper dashboard.

The provider is intentionally not selected in this offline change. The actual egress IP must be verified from the deployed service and remain stable before it is entered in Trading 212's trusted-IP list. Do not use an arbitrary IP, a phone/home IP, a developer workstation IP, or an unrestricted key as a workaround.

## Secret boundary

The client loads only `TRADING212_DEMO_API_KEY` and `TRADING212_DEMO_API_SECRET` from an injected provider at call time. No provider implementation is included. Tests use dummy strings held only in memory. Credentials are not committed, deployed, logged or requested in chat.

## Offline tests

The tests use fake providers, fake responses and an in-memory fake transport. They verify:
- construction causes zero secret reads and zero transport calls;
- exactly one fixed GET is attempted when the operation is explicitly invoked;
- TLS verification is requested, redirects are disabled and timeout is bounded;
- redirects, 401, 403, 429, 5xx and malformed response bodies fail closed;
- provider and transport exceptions are replaced with generic secret-free errors;
- no retry occurs after an ambiguous transport failure;
- no generic URL/method/path or order/cancel operation is exposed.

Passing these tests proves the wrapper's behaviour with the fake transport only. It does not prove real TLS, DNS, firewall, static egress, secret-manager or Trading 212 behaviour.

## Gate before any authenticated request

1. Independently choose and configure a static-egress host.
2. Verify its actual outbound IP from the isolated service.
3. Implement and separately review a concrete HTTP transport that honours the contract above.
4. Connect a private secret store without exposing values to GitHub, Streamlit, logs, browser or chat.
5. Confirm a newly created Trading 212 key is in Practice/Demo mode and has only the minimum verified read-only permission(s), with the service IP restricted.
6. Run all offline tests and an independent code review.
7. Obtain a separate explicit user approval for exactly one read-only account-summary GET.

No key is to be created and no authenticated request is authorised by this document.
