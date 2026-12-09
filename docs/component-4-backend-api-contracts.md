# Component 4 authenticated API contracts - Step 295

This document supersedes earlier handoff statements that the Component 4 router
is empty. No models, migrations, shared registration or mobile providers changed.
The existing `/api/v1/learner-modelling` registration now exposes:

| Method and relative path | Contract and existing policy |
| --- | --- |
| GET `/learners/{learner_id}/progress` | `LearnerProgressProjection`; educational-summary action with exact self access path |
| GET `/learners/{learner_id}/guardian-summary` | `GuardianSummaryProjection`; guardian-summary action with existing guardian relationship |
| GET `/learners/{learner_id}/educator-analytics` | `EducatorAnalyticsProjection`; educational-summary action with existing educator relationship |
| POST `/reading-sessions` | `ReadingSessionIngest`; protected-write authentication, learning-interaction authorization, consent, calculations and idempotency |

## Request, response and transaction behavior

Reporting requires timezone-aware `start_at_utc` and `end_at_utc` query parameters
and uses the existing half-open `[start, end)` convention. Maximum window is 90 days;
`session_limit` is 1-1,000 (default 1,000). Overflow refuses partial analytics. Dates
normalize to UTC. Clients cannot choose a grant, consent decision or projector.
Projection units remain `proportion`, `words_per_minute`, and
`hesitations_per_attempted_word`; mobile adapters must format percentages/per-100
rates without duplicating analytical rules. Empty evidence remains empty.

Ingestion returns only `{id, client_session_id, created}`: 201 for a new record,
200 for an identical retry and 409 for a conflicting retry. The HTTP layer validates
the receipt before committing the shared request session. Failures roll back when
that session closes. Internal digests, experimental engagement and unrestricted ORM
objects are excluded. Use the role-specific reporting routes to read analytics.
Successful responses and shared security/database/validation errors use no-store.
OpenAPI exposes separate response schemas and Bearer security for all four routes.

## Component 3 finalized-session handoff

Component 3 (speech and reading measurement) is the intended upstream producer
for finalized reading measurements. The session owner must join those measurements
with the actual reading context before submission. Component 4 validates the
request and calculates analytics. The producer and its measurement mappings have
yet to be verified. See the [handoff and open decisions](component-4-integration-handoff.md#exact-arrival-path-and-current-gap).

Send JSON to `POST /api/v1/learner-modelling/reading-sessions` using the existing
`ReadingSessionIngest` schema:

| Fields | Existing receiving contract |
| --- | --- |
| `learner_id`, `client_session_id` | Required UUIDs for the authorized learner and the logical finalized session. |
| `session_start_time`, `session_end_time` | Required timezone-aware timestamps. End must be at or after start. The backend normalizes equivalent instants to UTC for hashing. |
| `words_attempted`, `words_correct`, `target_word_count` | Required nonnegative integer counts. Correct cannot exceed attempted. The target count is separate from both observed counts. |
| `active_duration_ms`, `total_duration_ms` | Required nonnegative integer milliseconds. Active cannot exceed total. |
| `task_type` | `independent_reading`, `assisted_read_aloud`, or `guided_echo_reading`. |
| `difficulty_tier` | `early`, `intermediate`, or `advanced`. |
| `support_mode` | `baseline_fixed`, `adaptive`, or `manual_override`. Send the observed mode. |
| `completion_status` | `completed`, `abandoned`, or `interrupted`. Send the finalized state. |
| `document_id` | Optional existing document UUID or null. |
| `hesitation_count`, `total_pause_duration_ms`, `pause_count`, `replay_count` | Optional nonnegative integers. Omit or send null when unmeasured. Send zero only when measured and none were observed. Total pause duration cannot exceed total duration. |

Send all four context and completion fields explicitly even though the receiving
schema has defaults. Integer measurements are bounded by the existing PostgreSQL
integer range. If a required measurement is unavailable, defer submission pending
the agreed finalization policy. The payload accepts neither raw audio or transcript
fields nor client-calculated metrics or consent assertions.

Component 4 calculates accuracy as correct words divided by attempted words,
rounded to four decimal places. Zero attempts leave accuracy unavailable.
Reading speed is **attempted** words divided by active minutes
(`active_duration_ms / 60000`), rounded to two decimal places. Active time below
1,000 ms leaves speed unavailable. With sufficient active time and zero attempts,
speed is zero. The receipt does not include these metrics.

Reuse `client_session_id` for retries of the same finalized payload for the same
learner. The backend compares its canonical digest, so equivalent UTC instants
and omitted versus null optional values compare identically. A new session
returns `201` with `{id, client_session_id, created: true}`. An exact retry returns
`200` with the same IDs and `created: false`. Changed data under the same learner
and session UUID returns `409 digest_conflict`. Corrections need an agreed
workflow. Issuing a new UUID for a correction could double-count the session.

An active authenticated principal needs the existing
`PERFORM_LEARNING_INTERACTION` grant for the requested learner and active
`learning_support` consent. Authorization and consent checks precede even an
exact retry lookup. Expect `401` for missing or invalid authentication, `404`
for an unavailable learner or a missing learner-level grant, `403 consent_required`
for missing or unverified consent, `422` for invalid input or measurements exceeding
storage precision, and sanitized `503` for evaluator or database failure. Treat a
response as successful only when it includes a valid receipt.

The [fictional fixture](../apps/backend/tests/fixtures/component4/finalized_session_v1.json)
uses test UUIDs and invented measurements. It contains a measured zero for
replay and omits unmeasured hesitation and pause values. The fixture contains no
authorization material. The [mobile client tests](../apps/mobile/src/features/learnerModelling/__tests__/liveBackend.test.ts)
and [screen tests](../apps/mobile/src/features/learnerModelling/__tests__/liveScreens.test.tsx)
import this JSON directly and send it through mocked transport. The
[FastAPI receiver tests](../apps/backend/tests/unit/test_learner_http_api.py)
load the same fixture, validate it against `ReadingSessionIngest` and bind its
learner ID to a synthetic authorized learner for the success path.

## Consent remains blocked

`get_learning_support_consent_checker` installs the existing deny-by-default
checker. An authenticated and learner-authorized request still receives 403
`consent_required` before history retrieval or ingestion until an approved public
evaluator exists. No environment flag or client field grants consent. Successful
HTTP tests override this dependency with **synthetic test consent only**.
Unexpected evaluator failures return sanitized 503.

Authorization uses the public Learners service and its existing relationship
records. Global role selection alone is not a learner grant. Unrelated/missing
relationships and mismatched role access paths return 404. Missing/invalid/expired
authentication returns 401. Invalid inputs return sanitized 422; database or
invalid historical evidence failures return sanitized 503.

Remaining team decisions: public active `learning_support` consent evaluation,
withdrawal/transaction locking semantics and confirmation of role-specific
disclosure policies. Do not query Consent tables to invent an evaluator. Shared
Auth/session and Learners relationship implementations are reused without edits.

## Exact remaining mobile integration work

- The mobile live provider and client accept a host-supplied authenticated
  connection for role-specific projections. The mocked screen tests verify that
  consent denial does not show fictional evidence. Live access still requires an
  approved consent evaluator and a host-supplied authorized learner ID.
- Reading Results scenarios are not authoritative Speech telemetry. Finalize the
  upstream measurement mapping to `ReadingSessionIngest` before real submissions.
  Do not submit prepared scenarios as actual learner records. With the clock held
  fixed, the mocked screen test verifies that a valid receipt triggers a fresh GET
  for the same learner and reporting bounds. The app recalculates the rolling bounds
  at refresh. A real Component 3 producer wired to mobile ingestion remains missing.
- Identity/profile and accessibility preferences already have shared
  `/api/v1/learners` APIs. Do not duplicate their writes in Component 4 or confuse
  temporary demo identity with verified learner identity.
- Authoritative support-settings and recommendation routes remain unregistered:
  settings access/lock ownership and context-selection policy need approval.
  Accessibility preferences are not authoritative adaptive support settings.
  Feedback has no approved persisted session association/API.
- AI generation, class reports and PDFs are not new endpoints here. The independent
  Qwen3 snapshot, native PDF export and offline builders remain unchanged. A live
  AI endpoint needs consent, approved role evidence/provider policy and the existing
  factual validator. Deterministic analytics are not newly AI-generated reports.

## Verification scope

The shared fixture verifies compatibility at two test boundaries. Mobile Jest
exercises serialized requests, receipt validation and refresh using mocked HTTP.
The FastAPI receiver exercises real Component 4 services, analytics and role
projectors with mocked storage and test-only identity and consent overrides. It
checks the new, exact-retry and changed-retry cases at the receiver boundary.
These checks do not exercise PostgreSQL transactions, a real session producer or
an approved live consent decision. The shared consent checker still fails closed.
