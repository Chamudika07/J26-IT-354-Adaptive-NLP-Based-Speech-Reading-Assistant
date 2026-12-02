# Component 4: authenticated local AI reports

## Endpoint and evidence

`POST /api/v1/learner-modelling/learners/{learner_id}/ai-report`
uses the same bounded `start_at_utc`, `end_at_utc` and optional `session_limit`
query parameters as learner progress. No client-supplied metrics, prompts or role
policies are accepted as evidence. The existing authenticated principal, self-learner
authorization and learning-support consent checker run before provider access.
The repository's current learner projection supplies the deterministic evidence.

The response `GeneratedLearnerReport` contains the learner ID, reporting projection,
generation timestamp, provider/model, approved statement catalogue, evidence fingerprint
and validated narrative. The existing factual validator rejects altered, omitted,
duplicated or invented statements. The model can arrange approved statements, not
produce unrestricted prose. No recommendation or learner setting is changed.

Consent, authorization and evidence are checked again after generation. Changed
facts return 409; withdrawn/absent consent returns 403; provider/configuration or
validation failures return a sanitized 503. Successful responses are `no-store`.
No report records or other database writes are introduced.

## Development-only provider

The shared bounded transport is in `ollama_transport.py`; the synthetic CLI retains
its original fixture and enable flags in `ollama_report_smoke.py`. The HTTP route
never imports the smoke harness or substitutes its fixture. The local request is
`POST http://127.0.0.1:11434/api/chat` using `qwen3:4b` by default.
Only loopback addresses and the existing approved local Qwen3 4B tags are accepted.
HTTPX remains an existing development dependency and is imported lazily for this
explicitly development-only feature; missing transport support fails unavailable.

In the backend terminal, enable only when authorized:

```powershell
$env:APP_ENV = 'development'
$env:READBUDDY_LOCAL_REPORTS_ENABLED = '1'
$env:OLLAMA_REPORT_BASE_URL = 'http://127.0.0.1:11434'
$env:OLLAMA_REPORT_MODEL = 'qwen3:4b'
```

Existing database, signing-key, HTTPS and authentication configuration is unchanged.
The API deadline is capped at 30 seconds; the shared transport can honor a shorter
`OLLAMA_REPORT_TIMEOUT_SECONDS`. The mobile deadline is 45 seconds. There is no
automatic provider retry or cloud fallback. Authentication refresh still uses the
existing authenticated client workflow.

## UI and PDF

Generate AI Report is hidden by default in Learner Live Mode. To expose it,
set the dedicated flag in the Expo terminal before starting the development build:

```powershell
$env:EXPO_PUBLIC_COMPONENT4_LIVE_AI_ENABLED = '1'
```

The action requires both `__DEV__` and the exact flag value `1`. Production
builds always hide it. The fixed-fixture synthetic AI demo uses a separate flag.
**Enabling the UI does not bypass authentication, learner authorization, consent,
or the backend's development-only generation restrictions.** Without an approved
consent evaluator, the visible action still receives `403 consent_required`.

Loading, cancellation, validation errors, consent denial and provider unavailability
are explicit. Account, learner or reporting-period changes invalidate current state.
Only a successful validated result enables the generated-report PDF action.
It exports the same report state, including identical statements and supporting
measurements, without invoking the model again. Browser export uses the dedicated
Print / Save as PDF window; iOS/Android use Expo Print and native sharing.
The existing synthetic saved snapshot stays in Demo Mode and is not a live fallback.
For multi-context evidence, the compact PDF table identifies Context 1; all contexts'
complete source statements remain in the report body.

## Current blocker and verification

The shared production consent evaluator is still deny-by-default. Login does not
make report generation succeed: an actual request currently returns consent_required
before Ollama. Component 4 does not create consent events or authorize synthetic
exceptions. PP1 synthetic saved-session storage is not substituted for authorized
production reading-session history. Production consent withdrawal/transaction locking
and owner-approved shared integration remain dependencies; the post-generation
recheck does not claim to solve team-wide atomic consent semantics.

Automated API tests use synthetic repository/identity boundaries and HTTPX MockTransport.
Mobile tests mock HTTP/model results and native sharing. No real model inference,
real learner data or PostgreSQL writes are required for those tests.
After approved consent integration, use an authorized fictional learner with stored
reading evidence, Generate AI Report, inspect statements, then export that exact report.
Verify browser Save as PDF, iPhone Save to Files, cancellation, changed reporting
periods, unavailable Ollama and revoked consent. Until then the expected manual result
is 403 consent_required, with no model request and no generated PDF enabled.
A displayed or previously exported report cannot be revoked from a user's saved files;
generated text is held in component memory only, not persisted automatically.
