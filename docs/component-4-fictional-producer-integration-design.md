# Component 4 fictional producer-to-receiver integration design

**PROPOSED FICTIONAL REHEARSAL — OWNER DECISIONS OPEN — LIVE INGESTION BLOCKED.**

Project J26-IT-354. This design joins existing test boundaries into a proposed
activity-host rehearsal and identifies the evidence still needed from producers.

## A. Purpose and boundaries

Use the existing [ReadingSessionIngest schema](../apps/backend/app/modules/learner_modelling/schemas.py)
and [SessionIngestReceipt contract](../apps/backend/app/modules/learner_modelling/api_contracts.py)
with fictional input. A test-only host can exercise the handoff by supplying
scripted measurements. The rehearsal carries no raw audio, transcripts, clinical
labels, client-calculated scores, consent assertions or unapproved learner data.
Use test identity, synthetic consent and an isolated test boundary for accepted
fictional requests. Exercise the default-denial path separately. The production
checker still fails closed with `403 consent_required`. See the
[current API contract](component-4-backend-api-contracts.md#component-3-finalized-session-handoff)
and [consent boundary](component-4-backend-api-contracts.md#consent-remains-blocked).

The checked-in [Speech module](../apps/backend/app/modules/speech/router.py),
[Documents module](../apps/backend/app/modules/documents/router.py) and
[Simplification module](../apps/backend/app/modules/simplification/router.py)
have placeholder routers. The [reading results screen](../apps/mobile/src/features/learnerModelling/screens/ReadingSessionTestScreen.tsx)
uses prepared or manually-entered fictional measurements. The
[existing handoff](component-4-integration-handoff.md#exact-arrival-path-and-current-gap)
describes the intended arrival path. No running producer or approved measurement
policy is established by this design.

## B. Proposed responsibilities

| Owner | Responsibility in the rehearsal | Unapproved decision |
| --- | --- | --- |
| Reading activity host | Bind the selected learner to one activity, preserve the logical session ID, record observed context, and join the completion outcome and timestamps with Speech measures. | **OPEN** · Who issues and freezes the ID, which events begin and end the activity, and what is eligible for submission after interruption? |
| Component 3 · Speech | Supply fictional signals for attempted and correctly read counts and any measurements it owns, tied to the same session and displayed text. | **OPEN** · Word alignment, uncertainty, event definitions and the division of timing responsibilities with the activity owner. |
| Component 1 · Documents | Provide the fictional source identity, reading span, revision and language for a trace. | **OPEN** · The stable identifier and revision contract, including how the producer verifies the source. |
| Component 2 · Simplification | Provide a fictional transformation and variant reference. The activity host identifies what it actually displayed, including fallback to the original. | **OPEN** · How configuration, output revision and display evidence are linked. |
| Component 4 · Receiver | Validate the request, check the actor's learner scope and consent, compute metrics, resolve idempotency, and issue the existing minimal receipt. | **OPEN** · Correction handling and how future provenance or delivered support could be linked to a session. Current wire behavior is already defined. |

The [measurement dictionary](component-4-finalized-telemetry-measurement-dictionary.md#c-field-by-field-measurement-dictionary)
defines the current wire contract. Document identity, displayed revision and
language are separate concepts. Observed `support_mode` is session context.
Verified delivery requires separate evidence that the requested support actually
took effect. Passage revision, displayed variant and delivery attestation belong
in the fictional trace and have no field in the current request. See the
[provenance boundaries](component-4-finalized-telemetry-measurement-dictionary.md#e-passage-and-support-provenance).

## C. Proposed fictional lifecycle

1. **Select a learner.** Use a test-authorized learner and a learner-role
   connection. Bind the selected learner to the activity and check the binding
   again before exposing a submission. The [account host](../apps/mobile/src/features/learnerModelling/components/Component4AccountBoundary.tsx)
   already supplies a connection for reports and currently supplies no pending
   session.
2. **Begin the activity.** In the rehearsal, the fictional host assigns one
   logical `client_session_id` to the attempt. ID ownership and the point at which
   it becomes immutable remain **OPEN** for a real producer.
3. **Record passage context.** Tie the source document and displayed variant to the
   same activity trace where available. Send `document_id` only when a document
   identity is known. Record passage revision, language, displayed variant and
   any fallback alongside the trace, outside the request.
4. **Prepare fictional measurements.** Use the [shared finalized-session fixture](../apps/backend/tests/fixtures/component4/finalized_session_v1.json)
   as the completed reference. Use scripted Speech inputs for the rehearsal.
   Keep unmeasured optional values absent or null, and use zero only when the
   fictional observation records none.
5. **Finalize or interrupt.** Join the measurements, lifecycle outcome and
   observed context for the same learner and logical session. For an interrupted
   rehearsal, supply all required measurements or hold the candidate. This
   illustrates the receiver boundary while producer eligibility and handling of
   late measurements remain **OPEN**.
6. **Validate before exposing a submission.** Check the field allowlist,
   learner binding, required evidence, aware timestamps, and count and duration
   bounds. Hold a candidate that lacks required evidence. Supply observed enum
   values explicitly instead of relying on server defaults.
7. **Use the existing mobile handoff.** Supply the validated fixture-shaped
   object as `DashboardModeBoundary.pendingSession` in a test-only host.
   In Live Mode with a learner connection, the [dashboard boundary](../apps/mobile/src/features/learnerModelling/components/DashboardModeBoundary.tsx)
   submits only on explicit action. The [client](../apps/mobile/src/features/learnerModelling/data/component4Client.ts)
   verifies learner role, learner ID and payload, then checks the minimal receipt
   and matching `client_session_id`.
8. **Apply the server boundary.** `POST /api/v1/learner-modelling/reading-sessions`
   validates the payload, authorizes the learner-scoped action, and checks
   `learning_support` consent before an existing-session lookup or write.
   The [router](../apps/backend/app/modules/learner_modelling/router.py) and
   [receiver service](../apps/backend/app/modules/learner_modelling/service.py)
   retain these checks in all modes.
9. **Handle the result.** A new write returns `201` and `created: true`. An
   identical authorized retry returns `200`, the same stored `id` and
   `client_session_id`, and `created: false`. Changed canonical data for the
   same learner and logical session returns `409 digest_conflict`, an error
   response with no success receipt. Use the exact frozen payload and UUID after
   an uncertain acknowledgement. The receiver compares omitted and null optional
   fields equivalently and distinguishes numeric zero. Corrections are **OPEN**.
10. **Refresh after acceptance.** A valid, in-scope `201` or `200` receipt
    triggers one automatic refresh for the same learner and selected period
    length, with rolling bounds recalculated at refresh. A rejected POST,
    malformed or mismatched receipt, or cancelled submission supplies no
    acknowledgement or submission-triggered refresh. The initial progress load
    and explicit refresh remain separate actions.

Use the existing nine required fields `learner_id`, `client_session_id`,
`session_start_time`, `session_end_time`, `words_attempted`, `words_correct`,
`target_word_count`, `active_duration_ms` and `total_duration_ms`. The
optional nullable fields are `document_id`, `hesitation_count`, `pause_count`,
`total_pause_duration_ms` and `replay_count`.

| Explicit context field | Accepted values |
| --- | --- |
| `task_type` | `independent_reading`, `assisted_read_aloud`, `guided_echo_reading` |
| `difficulty_tier` | `early`, `intermediate`, `advanced` |
| `support_mode` | `baseline_fixed`, `adaptive`, `manual_override` |
| `completion_status` | `completed`, `abandoned`, `interrupted` |

## D. Scenario matrix

All successful cases below assume test-only identity and consent. The shared
fixture is referenced once. Variants are proposed test inputs described as changes
to that reference, with a different logical UUID for an independent scenario.

| Scenario | Fictional input or action | Expected current behavior | Existing coverage | Missing evidence and owner decision |
| --- | --- | --- | --- | --- |
| Completed session | Submit the shared completed fixture for the test-authorized learner. Query a window containing the session. | `201` with a minimal receipt. Progress shows one session, 90% accuracy, 25 attempted WPM and unavailable hesitation evidence. | HTTP POST-to-progress regression. Mobile success and refresh are exercised with mocked transport. | **OPEN · Activity and Speech.** Supply a trace from start through finalization and mapping. |
| Interrupted session | Use `completion_status=interrupted` and valid required measurements from a fictional partial activity. | The receiver accepts the enum and follows normal validation, authorization, consent and idempotency rules. Required fields still apply. | Schema contract preserves interrupted and abandoned values. The integrated service test ingests both with fictional data. | **OPEN · Activity and Speech.** Define interrupt events, valid partial measurements and submission eligibility. |
| Required measurement unavailable | A candidate lacks `words_attempted` or `active_duration_ms`. | Proposed host holds the candidate. A direct request missing the field is invalid and receives `422`. The client schema check prevents sending it when used. | Contract tests reject missing required fields. Existing mobile validation rejects invalid payloads before transport. | **OPEN · Activity and Speech.** Agree whether the activity defers finalization or discards the candidate and how it surfaces the reason. |
| Optional measurement omitted | Use the fixture's missing `hesitation_count`, `pause_count` and `total_pause_duration_ms`. | Missing nullable values are preserved. Progress has no numeric hesitation observation. Omission and null compare equivalently for retries. | Shared fixture client test, HTTP receiver and POST-to-progress regression. | **OPEN · Speech and activity.** Define which producers could attest each measurement or declare it unavailable. |
| Measured zero | Use `replay_count=0` as in the fixture, or supply `hesitation_count=0` on a valid independent candidate. | Zero is accepted as recorded evidence. With positive attempted words, zero hesitations yield a rate of zero. Replay count is stored and excluded from the current progress projection. | Shared fixture mobile and HTTP checks preserve zero replay. A separate HTTP test verifies zero hesitation and its computed rate. | **OPEN · Speech and activity.** Show that the instrument observed the interval and counted no events. |
| Exact retry | Retry the frozen payload under the existing `client_session_id` with the same learner after acceptance or an uncertain acknowledgement. | With valid scope and consent, `200` returns the original IDs and `created: false`. No duplicate insert or progress count. | HTTP and PostgreSQL receiver tests cover idempotency. The fictional HTTP regression checks progress after retry. | **OPEN · Activity and Component 4.** Show that the host preserves the identity and frozen evidence after a lost acknowledgement. |
| Conflicting retry | Change `words_correct` within valid bounds after acceptance and reuse the same logical session and learner. | With valid scope and consent, `409 digest_conflict`. The original session remains and no success refresh follows the error. | HTTP and PostgreSQL receiver conflict tests. Client error classification is covered separately. | **OPEN · Activity, Speech and Component 4.** Agree how a correction can refer to the original without replacing evidence or making a duplicate session. |
| Wrong learner | Submit a payload whose learner differs from the active connection, or test a direct request by an actor without the learner-level grant. | The mobile client refuses the mismatch before transport. The direct API request by an unrelated actor returns `404` before lookup or write. | Mobile client and backend HTTP denial tests. | **OPEN · Activity and Auth/Learners.** Demonstrate that an account or learner switch cannot submit a stale candidate and agree the authorized submitter. |
| Missing or withdrawn consent | Use the default checker, or have a test evaluator deny when the same session is retried after synthetic acceptance. | `403 consent_required` occurs before lookup or write. A denied POST produces no valid receipt. The production checker does not currently evaluate withdrawal records. | HTTP default-denial coverage. A service-flow test simulates withdrawal and verifies denial before even an exact retry lookup. The current screen denial test exercises a progress GET. | **OPEN · Shared consent/Auth/Learners.** Define actual eligibility and withdrawal ordering. A mocked screen-level POST denial remains untested. |
| Offline or late result | Withhold a required result, lose transport before an acknowledgement, or deliver changed Speech evidence after the original receipt. | No accepted receipt means no submission-triggered refresh. An eventual exact retry or changed-payload conflict follows existing semantics if scope and consent still permit it. No offline queue, late-finalization rule or correction path is established. | Client cancellation/transport handling and receiver retry/conflict logic are covered separately. No producer recovery trace. | **OPEN · Activity, Speech and governance.** Decide cutoff, offline handling, retention of pending data and correction policy. |
| Support mode without verified delivery | Supply observed `support_mode=adaptive` while delivery is unavailable or unknown in the fictional trace. | The receiver records the mode as context. The receipt confirms session acceptance and has no delivery or assignment claim. | Contract and projection tests preserve observed mode and separate contexts. | **OPEN · Activity, Simplification and Component 4.** Define evidence of actual application, fallback and unknown delivery. |

## E. Test boundary map

| Boundary | Status and evidence | Limit |
| --- | --- | --- |
| Unit and contract | Existing [telemetry contract tests](../apps/backend/tests/unit/test_learner_telemetry_contract_integration.py) and [schema tests](../apps/backend/tests/unit/test_learner_reading_session_schemas.py) cover supported contexts, bounds, missingness and digest behavior. The [integrated service tests](../apps/backend/tests/unit/test_learner_integrated_reading_flow.py) use an in-memory substitute for history and storage. | Inputs start at the Component 4 boundary. |
| Mocked mobile transport | Existing [client](../apps/mobile/src/features/learnerModelling/__tests__/liveBackend.test.ts) and [screen tests](../apps/mobile/src/features/learnerModelling/__tests__/liveScreens.test.tsx) exercise fixture serialization, receipt validation and refresh after acceptance. | No HTTP server, real reading lifecycle or producer is involved. |
| Fictional POST-to-progress | Existing [HTTP regression](../apps/backend/tests/unit/test_learner_http_api.py) uses FastAPI, real ingest and projection code, synthetic identity and consent, and a history stub fed by the accepted insert. | No PostgreSQL transactions or producer measurements are exercised. |
| PostgreSQL receiver integration | Existing [receiver integration tests](../apps/backend/tests/integration/test_learner_reading_session_ingestion.py) exercise persistence, rollback, deny-by-default consent, exact retry, conflicts and concurrent inserts in a disposable database. Successful cases use test consent. | These are receiver tests. They establish no live consent decision or producer evidence. |
| Fictional activity-host integration | Future. A test-only host would drive the lifecycle with scripted evidence, map it to the current wire contract, and exercise the mobile handoff and FastAPI receiver in an isolated test. | Establishes the fictional host-to-receiver path. Speech and content behavior are still scripted. |
| Actual producer-to-receiver | Future. Run the implemented reading activity and upstream components with fictional input and an approved, versioned measurement and provenance contract. | Establishes technical compatibility under test conditions. |
| Authorized live processing | Future. Requires real learner authorization, approved consent and withdrawal handling, and governance controls. | A passing fictional or technical test supplies no permission to process child data. |

## F. Smallest next test improvement

Add one future screen regression to
`apps/mobile/src/features/learnerModelling/__tests__/liveScreens.test.tsx`.
Use the shared fixture as `pendingSession`. Let the initial progress GET succeed
with a matching mocked period. Then return `403 consent_required` on the
explicit session POST. Assert exactly one initial GET and one POST, the existing
consent error, no success acknowledgement, and no fictional fallback. The total
request count should remain two after the denial resolves, proving the POST
failure did not trigger another GET.

This covers the screen's submission error branch. The existing consent-denial
screen test denies the initial progress GET, and the existing submission screen
test covers the success-triggered refresh. Keep the existing client and backend
tests for receipt shape, exact retries and idempotency. The proposed regression
uses mocked transport and establishes no producer behavior, real consent
evaluation or withdrawal ordering.

## G. Owner handoff checklist

Use the [cross-component approval checklist](component-4-cross-component-approval-checklist.md#c-decisions-by-owner)
to record ownership and link reviewed evidence.

| Owner | Evidence to request | Status |
| --- | --- | --- |
| Speech | Versioned counting, correctness and event definitions, with fictional examples for unmeasured, measured-zero and uncertain observations. | OPEN |
| Reading activity | A trace binding learner, logical UUID, task context, clocks and completion status. Show interruption and a lost acknowledgement. | OPEN |
| Documents | An agreed source identifier, reading span, revision and language with a fictional trace. | OPEN |
| Simplification | Trace requested configuration and generated variant through actual display, including fallback. | OPEN |
| Component 4 | Agree how corrections are represented and what a receiver test must assert without adding fields to the current wire contract. | OPEN |
| Shared consent/Auth/Learners | Approve producer or learner identity, learner-scoped actions, the public consent evaluator and ordering for withdrawal, receipt lookup and ingestion. | OPEN |
| Governance and research use | Approve purpose, data minimization, consent and assent materials, retention, deletion and export. Agree what evidence can support later study use. | OPEN |

## H. Readiness criteria

| Before | Required evidence |
| --- | --- |
| Fictional end-to-end host integration | A reviewable scripted lifecycle trace, fixture-compatible payload, test-only learner scope, test consent for acceptance and separate default-denial case. Verify explicit submission, accepted receipt, one-session progress, unchanged progress on exact retry and no submission-triggered refresh on rejection. |
| Real producer integration | The actual activity and component implementations can reproduce an agreed trace with fictional input. Owners have agreed measurement definitions, identity and finalization, displayed variant evidence and handling of partial or late results. The mapped payload passes the existing receiver contract with receipt and error behavior intact. |
| Live learner-data processing | Approved submitter and actor-to-learner mapping, an integrated public `learning_support` evaluator, and tests for current consent, withdrawal and failure ordering. Governance has signed off permitted data, retention, deletion and export. Until then the live gate remains fail-closed. |
| Fixed-vs-Adaptive evaluation | Supervisor, specialist and governance approvals for allocation, comparable tasks, independent outcomes, missingness and analysis. Record study assignment separately from observed support mode and from verified delivered exposure. Use setting-specific delivery evidence and retain unknown or partial delivery as such. A session receipt or this rehearsal cannot establish adaptive-support effectiveness. See the [draft evaluation protocol](component-4-fixed-vs-adaptive-evaluation-protocol.md#e-assignment-and-exposure-evidence). |
