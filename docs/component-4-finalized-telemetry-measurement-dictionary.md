# Component 4 finalized reading telemetry handoff and measurement dictionary

**PROPOSED FOR OWNER REVIEW — MEASUREMENT DEFINITIONS OPEN — LIVE INGESTION BLOCKED.**

Project J26-IT-354. This document records the existing receiver contract and the
decisions needed to make an upstream producer compatible with it.

## A. Purpose and boundaries

Component 3 Speech is the proposed source of reading measurements. The reading
activity is the proposed owner of session lifecycle and observed task context.
An agreed producer joins those inputs for one learner and logical session before
handoff. Component 4 accepts finalized measurements and computes educational
analytics from the supplied counts and durations. Component 4 does not perform
recognition, align a transcript to a passage, or infer missing observations.
Raw audio, transcripts, recognition confidence, client-computed scores and
client-supplied consent assertions are outside the closed input schema.

The checked-in [Documents router](../apps/backend/app/modules/documents/router.py),
[Simplification router](../apps/backend/app/modules/simplification/router.py) and
[Speech router](../apps/backend/app/modules/speech/router.py) are placeholders.
The [reading results screen](../apps/mobile/src/features/learnerModelling/screens/ReadingSessionTestScreen.tsx)
works with fictional samples and developer-entered measurements. There is no
verified runtime producer that finalizes real telemetry for this receiver. The
[existing handoff](component-4-integration-handoff.md#exact-arrival-path-and-current-gap)
records the proposed ownership split.

## B. Existing API contract

Send JSON matching [ReadingSessionIngest](../apps/backend/app/modules/learner_modelling/schemas.py)
to `POST /api/v1/learner-modelling/reading-sessions`. The
[router](../apps/backend/app/modules/learner_modelling/router.py) and
[ingestion service](../apps/backend/app/modules/learner_modelling/service.py) use
the shared authenticated Bearer principal and protect the Auth session for the
write. The server checks `PERFORM_LEARNING_INTERACTION` for the specific learner,
then evaluates `learning_support` consent before any existing-session lookup or
write. The shared Learners policy grants this action to learner self and qualifying
educator instructors. The current mobile submit client accepts learner role only.
The producer identity and submitter policy still require owner agreement. The
registered consent dependency denies with `403 consent_required` until an approved
evaluator is wired. A sign-in or a stored consent record alone supplies no consent
decision. See the [learner authorization service](../apps/backend/app/modules/learners/service.py)
and [API contract](component-4-backend-api-contracts.md#consent-remains-blocked).

The [receipt contract](../apps/backend/app/modules/learner_modelling/api_contracts.py)
contains exactly `id` (stored session UUID), `client_session_id` (producer's
logical session UUID) and `created` (boolean). The router commits the shared
request transaction before returning success.

| HTTP status | Receiver behavior |
| --- | --- |
| `201` | New session with `created: true`. |
| `200` | Identical authorized retry with the same IDs and `created: false`. |
| `401` | Missing, invalid, expired or revoked authentication. |
| `403 consent_required` | Consent absent or unverified. Denied before receipt lookup or write. |
| `404` | Learner unavailable or learner-level action denied. |
| `409 digest_conflict` | Changed canonical payload under the same `(learner_id, client_session_id)`. |
| `422` | Invalid request shape or inconsistent measurements. Derived values exceeding storage precision are rejected with `measurement_out_of_range`. |
| `503` | Sanitized service failure, such as an unexpected evaluator or database failure. |

The server owns the canonical digest. UUIDs normalize to lowercase hyphenated
strings, equivalent timestamps normalize to UTC, and omitted nullable fields
compare the same as explicit `null`. Numeric `0` is distinct from `null`.
The digest's `v1` is the receiver's canonicalization version. It carries no
measurement method, model version or producer attestation. Reuse the logical ID
and payload for a retry after a lost acknowledgement. A changed measurement
requires an agreed correction workflow. Issuing a new UUID for the same
session risks double-counting.

## C. Field-by-field measurement dictionary

The server schema has nine required fields, four defaulted enum fields and five
nullable optional fields. In the table, **Required** means omission or `null`
is invalid. **Defaulted** means omission uses the listed server default and
`null` is invalid. A producer should supply all four enum fields explicitly,
as the mobile `ReadingSessionInput` requires them and defaults do not establish
what happened. **Nullable** means omission or explicit `null` represents an
unavailable value. The shared range for count and duration fields is integer
`0..2,147,483,647`, which reflects storage capacity. These bounds do not establish
measurement quality. Send integer JSON numbers and timezone-aware ISO 8601
timestamp strings. Every owner question in the table is **OPEN**.

| Field and wire type | Presence and server validation | Proposed owner, observation and units | Missingness and current availability | Open owner question |
| --- | --- | --- | --- | --- |
| `learner_id` · UUID string | Required. UUID validated. Server independently checks the learner-scoped action and consent. | Reading activity with Learners. Bind the authorized learner profile UUID to the session. Identifier with no unit. | No missing value allowed. The signed-in mobile host can select an authorized learner through `/learners`. The real activity binding is unverified. | How is the selected learner pinned to this activity and checked after an account or learner switch? |
| `client_session_id` · UUID string | Required. UUID validated. Scoped uniqueness and canonical comparison are applied by the service and database. | Session lifecycle owner. A stable identifier for one logical finalized session and its exact retries. Identifier with no unit. | No missing value allowed. Only fictional session identities are exercised by the current upstream examples. | Who issues the ID, when is it frozen, and how is it preserved across interruptions or lost acknowledgements? |
| `document_id` · UUID string or null | Nullable. The receiver validates UUID shape when supplied. There is no document foreign key or content lookup in this ingest path. | Documents with the activity owner. Identify the existing document associated with the presented material. Identifier with no unit. | Omit or use `null` when unavailable. No verified Documents runtime supplies it in this checkout. | Which document ID may be sent, and who verifies its association, authorization and exact displayed passage? |
| `session_start_time` · timezone-aware timestamp | Required. Aware datetime. End must be at or after start. | Activity/session owner. Capture the approved start event as an absolute instant and define how it aligns with Speech events. | No missing value allowed. Demo timestamps are prepared or initialized from the clock. | Which event starts the session and which clock owns the timestamp? |
| `session_end_time` · timezone-aware timestamp | Required. Aware datetime at or after start. | Activity/session owner. Capture the approved end event as an absolute instant and correlate it with finalization. | No missing value allowed. No verified real finalization event. | Which event sets the end when a session is completed, abandoned, interrupted or awaiting Speech output? |
| `task_type` · enum string | Defaulted to `independent_reading`. Also accepts `assisted_read_aloud` and `guided_echo_reading`. | Reading activity. Record the actual task performed using the supported category. Unitless. | The server default is available on omission. The producer should supply observed context explicitly. Current examples are fictional. | How does each runtime activity map to one task code, including any task switch? |
| `difficulty_tier` · enum string | Defaulted to `intermediate`. Also accepts `early` and `advanced`. | Reading activity with content owner. Record the tier of the actual task or presented material according to an agreed mapping. Unitless. | The server default is available on omission. There is no verified runtime tier mapping. | Who assigns the observed tier and what happens if the material or tier changes mid-session? |
| `support_mode` · enum string | Defaulted to `adaptive`. Also accepts `baseline_fixed` and `manual_override`. | Reading activity. Record the observed mode from the effective task context. Unitless. | The server default is available on omission. Current examples are fictional. The field provides no setting-level delivery evidence. | Which activity state establishes the mode, and how are fallback, overrides and mid-session changes represented? |
| `completion_status` · enum string | Defaulted to `completed`. Also accepts `abandoned` and `interrupted`. | Session lifecycle owner. Record the actual finalized outcome under agreed lifecycle rules. Unitless. | The server default is available on omission. No real finalization policy is verified. | What distinguishes the three outcomes, and when is each eligible for finalization and submission? |
| `words_attempted` · integer | Required. Shared integer range. Must be at least `words_correct`. | Speech with reading activity. Count observed attempts against the presented passage under agreed tokenization and alignment. Unit is words. | No missing value allowed. Current inputs are fictional. | How are omissions, partial utterances, words outside the passage, repetitions and uncertain recognition counted? |
| `words_correct` · integer | Required. Shared integer range. Cannot exceed `words_attempted`. | Speech. Count attempts meeting the agreed correctness criteria under the same alignment and counting policy. Unit is words. | No missing value allowed. No verified scoring producer. | How do the rules handle dialect, self-corrections, repeats and low-confidence alignments? |
| `target_word_count` · integer | Required. Shared integer range. No enforced comparison with attempted words. | Reading activity with Documents and Simplification. Count tokens in the intended reading assignment for the presented text or segment. Unit is words. | No missing value allowed. Current target counts are fictional. | How is the assigned span pinned, tokenized and counted if text is simplified, segmented or replaced? |
| `active_duration_ms` · integer | Required. Shared integer range. Cannot exceed total duration. | Reading activity with Speech. Sum only the intervals classified as active under the agreed clock policy. Unit is milliseconds. | No missing value allowed. Currently provided by fictional samples or manual entry. | What starts and stops active time, and how do pauses, playback, backgrounding and speech uncertainty affect it? |
| `total_duration_ms` · integer | Required. Shared integer range. Must cover active duration and any supplied total pause duration. The receiver does not compare it to elapsed timestamp difference. | Activity/session owner. Measure total duration under the agreed session clock. Unit is milliseconds. | No missing value allowed. The real clock policy is unverified. | Should total include background or offline intervals, and how is clock drift handled? |
| `hesitation_count` · integer or null | Nullable. Shared integer range when supplied. The receiver does not classify events from this count. | Speech. Count events flagged as hesitations under an agreed definition tied to reading evidence. Unit is events. | Omit or use `null` if unmeasured. `0` means measured and none. No verified real detector. | Which acoustic evidence, threshold, alignment and counting rules define one hesitation? |
| `pause_count` · integer or null | Nullable. Shared integer range when supplied. No rule equates it with `hesitation_count`. | Reading activity with Speech. Count agreed pause events. Unit is events. | Omit or use `null` if unmeasured. `0` means measured and none. No verified real event mapping. | Which explicit or inferred pauses qualify, and how are overlaps or repeated events counted? |
| `total_pause_duration_ms` · integer or null | Nullable. Shared integer range when supplied. Cannot exceed total duration. No enforced active-plus-pause equation. | Reading activity with Speech. Aggregate the durations of intervals qualifying as measured pauses. Unit is milliseconds. | Omit or use `null` if unmeasured. `0` means measured zero pause time. No verified real source. | How are overlapping intervals, pause boundaries and background time treated? |
| `replay_count` · integer or null | Nullable. Shared integer range when supplied. | Reading activity or playback owner. Count replay events verified by the approved playback signal. Unit is events. | Omit or use `null` if unmeasured. `0` means measured and none. The shared fixture exercises zero as fictional evidence. | Does the count track a replay request, playback start or completion, and how are retries or repeated taps handled? |

The [analytics implementation](../apps/backend/app/modules/learner_modelling/analytics.py)
calculates accuracy as correct divided by attempted words, rounded to four decimal
places. Zero attempts make accuracy unavailable. Speed is attempted words divided
by active minutes, rounded to two decimal places. Active time below 1,000 ms makes
speed unavailable. With at least 1,000 ms of active time, zero attempts yield zero
WPM. Hesitation frequency used in progress is hesitations per attempted word.
A missing hesitation count or zero attempted words makes that rate unavailable.
The code documents an acoustic hesitation convention of at least 2.5 seconds
before a word. The receiver accepts a count and cannot verify that convention,
which remains open for producer review. The
[history repository](../apps/backend/app/modules/learner_modelling/repository.py)
does not read pause counts or replay counts into the current projection, even
though ingestion can store them.

## D. Measurements requiring owner decisions

- **OPEN · Identity and finalization.** Agree who issues and freezes
  `client_session_id`, who joins activity context to Speech output, and what marks
  a session as final. Specify how completion, abandonment and interruption differ
  and whether each can be submitted with available evidence.
- **OPEN · Word evidence.** Agree the displayed passage span and tokenization,
  attempted and correct word criteria, and how alignment handles omissions,
  repetitions, corrections and uncertain speech. A recognizer's transcript length
  alone does not establish attempted or correct words.
- **OPEN · Timing and events.** Agree start and end clocks, precise active-time
  inclusion and exclusion rules, hesitation and pause event definitions, and
  what playback observation counts as one replay.
- **OPEN · Missing or late evidence.** Agree who can defer or reject finalization
  when required measurements are unavailable. The current contract has no null
  representation for required measurements and no correction protocol. Keep a
  pending session out of submission if required evidence is unavailable. Never
  substitute zero or a context default for an unknown value. Define how late
  Speech results are handled before or after submission and how a correction is
  linked without creating a duplicate session.

## E. Passage and support provenance

A document UUID refers to a document. Identifying the passage actually read
requires its displayed segment, revision and language. Keep the original passage,
the simplification request and its output, and the variant actually displayed
distinct. The activity owner must be able to show when the original was displayed
as a fallback. A learner's language preference cannot establish passage language.

The selected or observed support mode, the settings requested by the activity,
and the support verified as delivered serve different purposes. A setting can be
unavailable or fail to apply. The existing session receipt acknowledges ingest
only. It cannot attest that support took effect during a specific interval.
The current request has no fields for passage revision, actual task language,
simplification version or output, requested settings, delivery attestation,
per-setting outcomes, or producer provenance. The [applied-support draft](component-4-applied-support-handoff.md#d-proposed-payloads-and-field-semantics)
records proposed concepts for review. Keep them outside the existing payload.

## F. Fictional example and error cases

Use the existing [finalized-session fixture](../apps/backend/tests/fixtures/component4/finalized_session_v1.json).
It represents a fictional completed reading task. It supplies measured zero
replays in the example and omits unavailable hesitation and pause measurements.
Its counts and active time lead to **90% accuracy** and **25 attempted WPM**.
The progress regression uses the fixture with a test-authorized learner ID and
exposes the captured insert to the real progress projection over a matching
window.

| Case | Current evidence | Producer evidence still needed |
| --- | --- | --- |
| Completed | The HTTP tests cover a fixture POST followed by a progress GET using the accepted row. | A producer-owned trace showing the real completion event and how the included values were measured using fictional input. |
| Interrupted or abandoned | The telemetry boundary tests preserve these supported enum values. They do not define producer eligibility, and required fields still apply. | One interrupted trace and an agreed abandoned-session example, including how partial or unavailable required measurements are handled. |
| Missing versus measured zero | The fixture omits hesitation and pause measurements and sets replay to zero. A receiver test also verifies measured zero hesitations. | Event instrumentation showing how unavailable, measured none and nonzero observations arise. |
| Invalid duration | Tests reject active time above total time and cover invalid telemetry at the schema boundary. | A producer trace showing how an invalid or incomplete clock record is withheld or rejected. |
| Unauthorized learner or absent consent | The receiver tests cover wrong-learner `404` and default consent-denial `403` before lookup or write. | Tests for the approved actor and consent policy, including withdrawal ordering. |
| Exact retry or changed data | The HTTP tests cover `201`, exact retry `200` with the same IDs, unchanged one-session progress, and `409 digest_conflict` on changed data. | A producer-owned lost-acknowledgement trace and agreed handling of late or corrected data. |

The [backend HTTP tests](../apps/backend/tests/unit/test_learner_http_api.py) use
the real receiver and progress projection with test identity, test consent and
mocked storage. The [telemetry boundary tests](../apps/backend/tests/unit/test_learner_telemetry_contract_integration.py)
start at schema validation. The [mobile client tests](../apps/mobile/src/features/learnerModelling/__tests__/liveBackend.test.ts)
and [mobile screen tests](../apps/mobile/src/features/learnerModelling/__tests__/liveScreens.test.tsx)
use the shared fixture and mocked transport. These tests establish receiver
compatibility. A producer implementation, PostgreSQL behavior and live consent
evaluation require their own evidence.

## G. Integration handoff

The existing mobile seam is `pendingSession?: ReadingSessionInput` on
[DashboardModeBoundary](../apps/mobile/src/features/learnerModelling/components/DashboardModeBoundary.tsx).
The [account host](../apps/mobile/src/features/learnerModelling/components/Component4AccountBoundary.tsx)
supplies an authenticated learner connection and currently supplies no pending
session. Once an approved host supplies a finalized payload, the learner can submit
it explicitly in Live Mode. The [client](../apps/mobile/src/features/learnerModelling/data/component4Client.ts)
checks learner role, learner ID, payload shape and receipt identity. A valid
receipt triggers a new progress request for the selected period length with
fresh rolling bounds. Consent denial leaves the screen in Live Mode with an
error. Fictional samples stay in their separate demo path.

The first producer-to-receiver test should run the actual producer with fictional
input in an isolated environment. It needs a trace of the presented passage and
variant from Documents and Simplification, a finalized activity record with the
same learner and session identity, and a matching Speech measurement trace. Verify
that the mapped request contains only existing wire fields, supplies all required
measurements and explicit context, and distinguishes optional missing evidence
from zero. Exercise the existing receipt, progress, retry, conflict and denial
paths. Use test-only identity and consent for successful fictional cases and
exercise the default denial separately. This adds producer evidence beyond the
current mocks. It supplies no approval for live processing.

Live ingestion remains blocked on two independent gates. The upstream owners
must agree and verify the actual producer and measurement mapping. Shared Auth,
Learners, consent and governance owners must approve the submitter, consent
evaluator, withdrawal handling and child-data lifecycle before live use.

## H. Owner decision checklist

Use the [cross-component checklist](component-4-cross-component-approval-checklist.md#c-decisions-by-owner)
to record the owner, agreement and version of the supporting evidence. Each
entry below remains **OPEN**.

| Proposed owner | Decision to close | Evidence to request | Status |
| --- | --- | --- | --- |
| Component 3 · Speech | Which counting, alignment, correctness, hesitation and uncertainty rules produce the required measurements? | Versioned measurement definitions and annotated fictional examples covering uncertain, missing and measured-zero evidence. | OPEN |
| Reading activity | Who issues and freezes the logical UUID, joins the evidence and finalizes the activity? Which clocks, context, pause and replay signals apply? | Fictional completed and interrupted traces, including any late result, lost acknowledgement or mode change. | OPEN |
| Component 1 · Documents | How are document, presented segment, revision and language identified and verified? | Issuer contract and a fictional example with two distinct revisions and associated reading spans. | OPEN |
| Component 2 · Simplification | How are the source, requested configuration, produced variant and actual displayed fallback distinguished? | Fictional traces for displayed simplification and original-text fallback. | OPEN |
| Component 4 | How can corrections link to the original logical session, and how should receipt and progress compatibility be verified? | Agreed retry and correction rules plus a producer-to-receiver test using the current contract. | OPEN |
| Shared Auth, Learners and consent | Who may submit or retry, which authority, notice and assent evidence satisfy `learning_support`, and how does withdrawal interact with lookup, write and read? | Approved action matrix, public evaluator contract and negative and concurrent-withdrawal tests. | OPEN |
| Data governance | What minimum data is permitted for each purpose, and how are retention, deletion, withdrawal, research reuse and export handled? | Written approvals and a fictional lifecycle walkthrough, including any separately governed Speech audio or transcript handling. | OPEN |
