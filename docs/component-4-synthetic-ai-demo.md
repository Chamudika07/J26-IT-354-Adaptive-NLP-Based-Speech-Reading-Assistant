# Fixed-fixture local AI demonstration

This development-only resource uses the existing `report_synthetic.build_synthetic_projection()`
six-session January 2026 fictional fixture. It reads no PostgreSQL records and accepts
no learner IDs, query parameters, body, or caller measurements. It is independent of
the selected dashboard journey, saved PP1 sessions, and bundled saved AI snapshot.

## Existing backend terminal

Set these non-secret process variables before launching the existing trusted HTTPS
FastAPI application. Retain the current private database/JWT settings and startup
command; do not change .env files, database configuration or TLS validation.

```powershell
$env:APP_ENV = 'development'
$env:READBUDDY_SYNTHETIC_AI_REPORTS_ENABLED = '1'
$env:OLLAMA_REPORT_BASE_URL = 'http://127.0.0.1:11434'
$env:OLLAMA_REPORT_MODEL = 'qwen3:4b'
$env:OLLAMA_REPORT_TIMEOUT_SECONDS = '120'
# Expo Web only: match the actual browser origin, without a trailing slash.
$env:READBUDDY_SYNTHETIC_AI_WEB_ORIGIN = 'http://localhost:8081'
```

The effective application settings must also be development. The default timeout is
30 seconds; this synthetic workflow allows the existing setting up to 120 seconds.
Use the already installed, running local Ollama and Qwen3:4B. No model downloads,
service startup or genuine model generation occur in automated tests.

## Expo terminal

```powershell
$env:EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_ENABLED = '1'
# Use the current certificate-covered trusted laptop HTTPS address.
$env:EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_API_URL = 'https://172.20.10.3:8443/api/v1'
yarn --cwd apps/mobile start:go --clear
```

These public settings contain no secrets. Connected PP1 uses its existing HTTPS API
address when present; offline Demo Mode uses the configured address without login.
HTTP API URLs and certificate-validation overrides are not accepted. For Expo Web,
configure the exact browser origin on the backend. Only this fixed-fixture resource
allows that origin: no wildcard, credentials, or protected-route CORS changes.

## API and safeguards

`POST /api/v1/learner-modelling/demo/synthetic-ai-report`, with no input.

This explicitly opted-in development demonstration exposes a public fixed fictional
fixture, so it has no authentication or database dependencies. It does not authenticate
a learner or grant access to protected data. Both application settings and environment
must be development, and the backend flag must be `1`; otherwise it returns 404.
Foreign browser origins require the exact configured origin (otherwise 403).
One generation per backend process is allowed at a time (429 when busy).
Keep this CPU/GPU-consuming development resource on a trusted local network.

The response reuses the validated `synthetic-local-report-v1` display contract:
synthetic/validated markers, source, role, model, fresh generation timestamp, fixed
reporting period and approved statements, with no learner identity. The shared
transport makes one local `POST /api/chat` request to Ollama with structured JSON,
non-streaming Qwen3:4B generation. It rejects non-loopback destinations and arbitrary
models. The existing validator rejects added, changed, omitted or unsupported
statements. This is constrained generation of approved statements, not unrestricted
AI advice. Timeout, unavailable model, malformed output and validation failure return
sanitized 503. There is no fabricated fallback or report persistence. Successful
responses use `Cache-Control: no-store`.

## Manual real-generation verification

1. Run the existing trusted HTTPS backend with these flags and keep the already
   installed local Ollama available. Do not repeat database or account setup.
2. Open **Demo Mode → My Reading Report → Generate Synthetic AI Report**.
3. Verify loading followed by **Newly Generated Synthetic AI Report**, model name,
   new generation time, synthetic disclosure and fixed January period. Dashboard
   scenario selection does not change this fixture.
4. Verify the actual backend POST returns 200 and Ollama receives `/api/chat` locally.
   A stored snapshot alone is not proof of a new model invocation.
5. Export that response with **Print / Save Synthetic AI Report as PDF** on web,
   selecting **Save as PDF** in the browser dialog, or **Download Synthetic AI Report
   PDF** on native. Export uses the displayed validated response, without another AI call.
6. Open **Previously Saved AI Report** separately: it remains an earlier artifact.
   Errors and cancellation never select it automatically.
7. Verify the existing protected learner report still returns `403 consent_required`
   when shared consent evaluation is unavailable. This demonstration never changes it.

Browser popups must be allowed; native PDF sharing must be available. Cancellation
aborts the mobile request and ignores late output; an already submitted backend/Ollama
request may finish within its bounded timeout. Turning off the UI opt-in hides the
action; turning off the backend flag rejects requests. Remove flags and restart the
relevant development processes after the demonstration.
