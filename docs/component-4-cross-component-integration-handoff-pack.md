# Component 4 cross-component integration handoff pack

**PROPOSED FOR OWNER REVIEW — LIVE INGESTION BLOCKED.**

Project J26-IT-354. For each handoff in section H, return the artifact link,
version, confirming owner role, and acceptance-test evidence. Record decisions
in the [cross-component approval checklist](component-4-cross-component-approval-checklist.md#c-decisions-by-owner).

## A. Current verified capabilities

- **Receiver.** The existing `POST /api/v1/learner-modelling/reading-sessions`
  accepts [ReadingSessionIngest](../apps/backend/app/modules/learner_modelling/schemas.py).
  The [router](../apps/backend/app/modules/learner_modelling/router.py) and
  [service](../apps/backend/app/modules/learner_modelling/service.py) require an
  authenticated Bearer principal, check `PERFORM_LEARNING_INTERACTION` for the
  learner, then check `learning_support` before lookup or write. The registered
  consent checker fails closed with `403 consent_required`.
- **Receipt.** The [success response](../apps/backend/app/modules/learner_modelling/api_contracts.py)
  contains `id` (the stored session UUID), `client_session_id` and `created`.
  `201` creates a session. `200` returns the original IDs with `created: false`
  for an authorized identical retry. Changed canonical data for the same
  `(learner_id, client_session_id)` returns `409 digest_conflict`. Omitted and
  null optional values compare equivalently. Numeric zero remains distinct.
- **Mobile handoff.** [DashboardModeBoundary](../apps/mobile/src/features/learnerModelling/components/DashboardModeBoundary.tsx)
  accepts `pendingSession?: ReadingSessionInput`. The
  [client](../apps/mobile/src/features/learnerModelling/data/component4Client.ts)
  checks learner role, learner ID, payload and receipt. Submission is explicit,
  and a valid receipt triggers a progress reload for the selected period.
  The [account host](../apps/mobile/src/features/learnerModelling/components/Component4AccountBoundary.tsx)
  supplies an authenticated connection and currently supplies no finalized input.
- **Present evidence.** The [shared fictional fixture](../apps/backend/tests/fixtures/component4/finalized_session_v1.json)
  is reused by [mobile client tests](../apps/mobile/src/features/learnerModelling/__tests__/liveBackend.test.ts)
  and [screen tests](../apps/mobile/src/features/learnerModelling/__tests__/liveScreens.test.tsx)
  with mocked transport. These cover receipt validation, refresh on acceptance,
  and a consent-denied POST leaving the prior progress visible without a refresh
  or demo fallback. The [FastAPI regression](../apps/backend/tests/unit/test_learner_http_api.py)
  feeds the captured insert into progress history with mocked storage and
  test-only identity and consent. It verifies one session, 90% accuracy,
  25 attempted WPM, unavailable hesitation evidence, and one session after
  an exact retry. The [PostgreSQL receiver tests](../apps/backend/tests/integration/test_learner_reading_session_ingestion.py)
  separately cover persistence, rollback, default denial and retry races.
- **Integration boundary.** The registered routers for
  [Documents](../apps/backend/app/modules/documents/router.py),
  [Simplification](../apps/backend/app/modules/simplification/router.py) and
  [Speech](../apps/backend/app/modules/speech/router.py) expose no producer endpoints. The
  [reading activity preview](../apps/mobile/src/features/learnerModelling/screens/ReadingSessionTestScreen.tsx)
  uses fictional inputs. Existing receiver tests verify compatibility at those
  test boundaries. An actual producer-to-receiver run and live authorization
  need separate evidence.

**Current wire contract.** Required fields are `learner_id`, `client_session_id`,
`session_start_time`, `session_end_time`, `words_attempted`, `words_correct`,
`target_word_count`, `active_duration_ms` and `total_duration_ms`. Nullable
fields are `document_id`, `hesitation_count`, `pause_count`,
`total_pause_duration_ms` and `replay_count`. Supply the following context
explicitly in producer examples even though the receiver accepts defaults.

| Context field | Accepted values | Server default |
| --- | --- | --- |
| `task_type` | `independent_reading`, `assisted_read_aloud`, `guided_echo_reading` | `independent_reading` |
| `difficulty_tier` | `early`, `intermediate`, `advanced` | `intermediate` |
| `support_mode` | `baseline_fixed`, `adaptive`, `manual_override` | `adaptive` |
| `completion_status` | `completed`, `abandoned`, `interrupted` | `completed` |

The [API contract](component-4-backend-api-contracts.md#component-3-finalized-session-handoff)
records the validation bounds and errors. Keep raw audio, transcripts,
client-calculated metrics and consent assertions outside the payload.

## B. Component 3 Speech

Deliver a versioned measurement definition and a **producer-owned fictional
finalized example** tied to the same logical session and presented passage as the
activity trace. Include the observations that support attempted and correct word
counts. Align to the displayed span and show how repetitions, omissions,
self-corrections and uncertain recognition affect counting. Provide reference
counts for review. Component 4 calculates attempted WPM from active time and
accuracy from the two word counts.

**OPEN.** Agree the counting and alignment rules and which component can observe
each hesitation, pause and replay event. Provide a missing, a measured-zero and
a measured nonzero example where the instrument supports the event. Supply
unavailable optional measures as omitted or null. If a required measurement is
unavailable, the current contract has no missing value for it. Agree when the
producer holds the candidate. The [measurement dictionary](component-4-finalized-telemetry-measurement-dictionary.md#d-measurements-requiring-owner-decisions)
lists the decisions without assigning production conventions.

## C. Reading activity host

Deliver one fictional activity trace from learner selection to a validated
`pendingSession`. Bind learner, displayed passage, context and Speech output
to one `client_session_id`. State who issues and freezes that UUID and how
account or learner switches invalidate a stale candidate. Define start and end
as timezone-aware instants. Specify which intervals contribute to
`active_duration_ms` and `total_duration_ms`, including pauses, playback and
backgrounding.

**OPEN.** Define when completed, abandoned and interrupted attempts finalize,
what to do offline, and when late Speech evidence can still be joined. For lost
acknowledgements, retain the same logical UUID and frozen payload where the
approved policy permits a retry. Changed data will conflict. A correction
workflow and pending-data retention still need agreement. Demonstrate explicit
submission and receipt-based progress refresh using the
[fictional rehearsal design](component-4-fictional-producer-integration-design.md#c-proposed-fictional-lifecycle)
as the starting point.

## D. Component 1 Documents

Deliver a fictional source reference with document identity, exact assigned
passage span, immutable revision, language and the evidence used to determine
`target_word_count`. Have the activity confirm what it displayed. Include two
revisions of the same source in the example so the count and reading span can be
traced to the correct content.

**OPEN.** Agree the authoritative identity, target-word tokenization and
document-access validation. `document_id` is optional and the current
receiver validates its UUID shape. It has no fields for displayed span,
revision, language or count provenance. Carry those separately in the fictional
trace pending agreement. See the
[measurement dictionary's provenance section](component-4-finalized-telemetry-measurement-dictionary.md#e-passage-and-support-provenance).

## E. Component 2 Simplification

Deliver a fictional trace linking the source revision, requested configuration,
generated variant ID and revision, and the variant the activity actually
displayed. Include an original-text fallback, with the displayed revision and
target count tied to the fallback passage.

**OPEN.** Agree how the activity verifies display and records fallback or
unavailable simplification. The existing request has no variant ID, variant
revision, simplification configuration, fallback or delivery fields.
`document_id` and `support_mode` cannot establish delivery. Keep this evidence
in the fictional handoff trace under the current contract. See the
[applied-support handoff](component-4-applied-support-handoff.md#e-keep-each-state-distinct).

## F. Shared Auth, Learners and consent

Deliver a reviewed actor/action/learner-scope matrix for first submission,
exact retry, receipt disclosure and progress reads. Specify how a producer
would authenticate if it submits directly. The
[Learners authorization service](../apps/backend/app/modules/learners/service.py)
currently permits learner self and qualifying educator instructors to perform
learning interactions. The mobile submit client accepts learner role only.
Confirm the intended route and actor before wiring a producer.

Deliver an approved shared evaluator contract for `learning_support`. Identify
which notice version, guardian authority, consent and learner assent evidence
qualify and how the decision is refreshed. **OPEN.** Decide ordering when
withdrawal or learner-grant revocation races with lookup, retry, commit,
progress read or export. Exercise both agreed transaction orders. Assert that
missing, invalid or revoked authentication, wrong learner, denied or withdrawn
consent, and evaluator failure cannot disclose a stored receipt or write. A
still-authorized exact retry must reuse the original receipt. Keep the
[fail-closed dependency](component-4-backend-api-contracts.md#consent-remains-blocked)
in place until the evaluator and policy are approved and tested. Synthetic
consent belongs in isolated acceptance tests only.

## G. Data governance and study readiness

Deliver a purpose-specific collection allowlist, retention schedule, deletion and
withdrawal workflow, and export and research-reuse rules. Cover pseudonymization,
access to the re-identification mapping, backups and prior extracts. Identify
who signs off on each artifact. Use fictional records for verification while
these decisions remain **OPEN**.

For Fixed versus Adaptive evaluation, keep separate records for
**study assignment**, **advisory recommendation**, **configuration requested
by the activity**, and **actual support delivered**. A mode label, approved
configuration or ingestion receipt cannot verify exposure. For the next
session, request setting-level delivery evidence tied to time intervals, with
fallback, partial application and unknown delivery recorded explicitly. Agree
comparable tasks, independent outcomes, missing-data handling and analysis with
the supervisor and reading specialist. The
[draft evaluation protocol](component-4-fixed-vs-adaptive-evaluation-protocol.md#e-assignment-and-exposure-evidence)
and [applied-support test scenarios](component-4-applied-support-handoff.md#i-integration-test-scenarios-and-acceptance-criteria)
separate technical receipt validation from evidence of support exposure and
educational outcomes.

## H. Acceptance checklist

**AVAILABLE** identifies current receiver or test evidence. **PROPOSED**
identifies a planned artifact or rehearsal. **OPEN** identifies an unresolved
owner decision or missing evidence. None conveys approval for live processing.

| Owner role | Minimum evidence to hand over | Acceptance check | Blocker | Status |
| --- | --- | --- | --- | --- |
| Component 3 Speech lead | Versioned measurement rules and one owner-produced fictional finalized example with expected counts and event evidence. | Run the actual producer on fictional cases for repeats, omissions, uncertainty, and missing versus zero. Compare its mapped fields with the reviewed expectations. | Alignment, counting and event definitions need owner agreement. No producer endpoint is verified. | OPEN |
| Reading activity runtime owner | Finalization trace and a fictional host demonstration that passes the validated payload into `pendingSession`. | Cover completion and interruption, missing required evidence, a learner switch, lost acknowledgement with one stored session, and no progress refresh on denial. | No verified runtime host supplies finalized telemetry. Clocks, identity and late/offline handling are open. | PROPOSED |
| Component 1 Documents lead | Source identity and display trace for two fictional passage revisions with language, assigned span and reviewed target counts. | Change the revision and verify the displayed span and target count come from the same source revision. | Stable content identity, validation and revision evidence are open. | OPEN |
| Component 2 Simplification lead | Fictional input-to-display trace for a generated variant and for fallback to the original. | Verify the activity reports the revision it displayed and carries forward the matching target count in each case. | Variant identity and runtime display or fallback evidence are undefined. | OPEN |
| Component 4 receiver owner | Existing schema, fixture, receipt and boundary tests. Confirm a producer mapping against them. | Using fictional input, verify `201`, identical `200` with the same IDs, `409` on changed data, and one progress session after exact retry. | Receiver evidence exists. An actual producer run and a correction workflow are still outstanding. | AVAILABLE |
| Shared Auth, Learners and consent owners | Approved actor/scope matrix, evaluator contract and withdrawal and grant-revocation ordering. | Test valid acceptance and fail-closed denial, wrong learner, revoked grant, evaluator failure, and both agreed withdrawal race orderings. Verify denial precedes receipt lookup even on retry. | Stored consent evidence has no approved runtime eligibility evaluator wired to the receiver. | OPEN |
| Data governance owner with supervisor and reading specialist | Signed data lifecycle and research reuse decisions, and a separate study exposure and outcome plan. | Walk through fictional withdrawal, deletion and export. Distinguish assignment, requested settings and attested exposure for applied, partial and unknown delivery. | Governance and study approvals and delivery evidence are pending. | OPEN |

## I. Practical integration sequence

1. Agree producer measurements and activity lifecycle with Speech, the reading
   activity, Documents and Simplification owners.
2. Produce an owner-owned fictional example with a trace that explains the
   submitted values and their provenance. Review it against the existing schema.
3. Test the actual producer to the existing receiver with fictional data. Use
   isolated test consent for successful paths and exercise default denial
   separately. Confirm receipt, progress and exact-retry behavior.
4. Approve and test the shared consent policy, submitter scope and withdrawal
   ordering. Keep live ingestion fail-closed while approvals or tests are missing.
5. Verify next-session delivered support and exposure separately from the
   reading-session receipt.
6. Only then consider authorized learner processing and Fixed versus Adaptive
   evaluation, subject to separate governance and research approval.
