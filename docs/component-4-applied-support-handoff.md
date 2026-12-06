# Component 4 applied-support handoff

**PROPOSED — NOT IMPLEMENTED — REQUIRES CROSS-COMPONENT AND POLICY APPROVAL.**

Project J26-IT-354. This draft proposes a versioned evidence contract for finalized reading sessions. All examples use fictional values and references.

## A. Purpose and current-state limitations

The question this handoff answers is which support the reading activity can attest it delivered, for which session interval, and under which configuration. Existing Component 4 code distinguishes a suggestion from current support, but it cannot establish delivery to a learner.

| Existing source | Verified capability and boundary |
| --- | --- |
| [Demo preferences](../apps/mobile/src/features/learnerModelling/preview/PreviewSession.tsx) and [device-local storage](../apps/mobile/src/features/learnerModelling/preview/demoPersistence.ts) | Learner choices for font, spacing, highlighting and audio preference. The audio choice does not establish playback. |
| [Shared learner preferences model](../apps/backend/app/modules/learners/models.py) and [preference routes](../apps/backend/app/modules/learners/router.py) | Separate versioned accessibility preferences for `preferred_language_tag`, `text_scale`, `line_spacing`, `theme` and `reduce_motion`. Preferred language is not the language of a particular passage. |
| [Component 4 support settings model](../apps/backend/app/modules/learner_modelling/models.py), [schema](../apps/backend/app/modules/learner_modelling/schemas.py) and [private read](../apps/backend/app/modules/learner_modelling/support_settings.py) | One settings row per learner with `row_version`, `support_mode`, `default_difficulty_tier`, scaffold parameters and `manual_override_locked`. The model carries the last editor and timestamps. `SupportSettingsRead` validates the stored values and excludes identity metadata. An absent row stays absent. There is no live Component 4 approval or settings-writer workflow. |
| [Recommendation presentation](../apps/backend/app/modules/learner_modelling/recommendation_presentation.py) and [decision snapshot](../apps/backend/app/modules/learner_modelling/decision_snapshots.py) | Advisory output separates configured settings and proposed adjustments. The private `adaptation-evaluation-v1` snapshot has a learner-scoped `evaluation_key`, optional `trigger_reading_session_id`, actor provenance, rule and analytics versions, thresholds and decision evidence. It has no approval, persistence or application behavior. |
| [Session ingest schema](../apps/backend/app/modules/learner_modelling/schemas.py), [repository](../apps/backend/app/modules/learner_modelling/repository.py) and [HTTP receipt](../apps/backend/app/modules/learner_modelling/api_contracts.py) | `ReadingSessionIngest` accepts learner and client-session UUIDs, aware start/end times, word counts, durations, task, difficulty, support mode and completion status. Context and completion have defaults. `document_id`, hesitation count, pause duration, pause count and replay count are nullable. The receipt exposes only `{id, client_session_id, created}`. The existing endpoint has no applied-support envelope or receipt ID beyond the stored session ID. |
| [Historical mapping](../apps/backend/app/modules/learner_modelling/historical.py), [longitudinal analytics](../apps/backend/app/modules/learner_modelling/longitudinal.py) and [adaptation mapping](../apps/backend/app/modules/learner_modelling/adaptation_mapping.py) | History groups by task type, difficulty and support mode. Recommendation evidence uses completed sessions in an exact context. The historical projection does not carry passage, task language or a delivered-support snapshot. |

The present receiving contract is described in the [Component 3 finalized-session handoff](component-4-backend-api-contracts.md#component-3-finalized-session-handoff). Extra fields in this draft are outside that API. Keep current clients and ingestion behavior intact until a versioned extension is approved.

## B. Roles and ownership

| Responsibility | Owner to confirm |
| --- | --- |
| Generate a deterministic recommendation with reasons, source evidence and rule version | Component 4. Recommendation generation remains advisory. |
| Authorize review, approval, override and lock changes | Shared Auth and Learners policy owners with the supervisor. The effective learner relationship and permitted action must be verified by the server. The eligible learner, guardian and educator roles, priority among them, and lock ownership are open. |
| Supply the passage, language and content revision | Components 1 and 2 with the reading-activity owner. Confirm which service owns document/passage provenance and which can verify the simplification variant actually presented. |
| Resolve the activity request and attest to delivery | Reading-activity runtime owner with the component that implements each setting. A requested setting alone is insufficient. Only a producer that can verify runtime application can attest to it. |
| Produce measurements and finalize the session | Component 3 and the session orchestrator. Component 3 supplies finalized measurements and their definitions. The orchestrator joins them to the authenticated delivery record and session context. |
| Validate, retain and analyze the accepted evidence | Component 4 owns receipt validation and analytics. Shared Auth, Learners/consent and research data-governance owners must approve identity, purpose, withdrawal, disclosures and retention. |

The [Documents](../apps/backend/app/modules/documents/router.py), [Simplification](../apps/backend/app/modules/simplification/router.py) and [Speech](../apps/backend/app/modules/speech/router.py) routers are reserved boundaries on this branch. No upstream delivery integration was verified. Use the [integration handoff](component-4-integration-handoff.md#exact-arrival-path-and-current-gap) to coordinate the producer work.

## C. Proposed lifecycle

1. Component 4 selects comparable completed history and generates a versioned, advisory recommendation.
2. A verified human reviews, declines, approves or overrides it. If allowed, an approved action creates a new configuration revision. A decline or stale decision does not write settings.
3. The reading activity resolves an explicit request for the next session using that configuration revision and any separately permitted preferences. Pin the resolved request and passage revision at session start.
4. The activity records delivery outcomes against the request, with a timestamped interval and setting-specific runtime evidence. If delivery changes, record a new interval. Component 3 finalizes the measurements separately.
5. The session orchestrator binds context, requested support, delivery attestations and measurements into one immutable finalized submission. Component 4 validates it and acknowledges storage through a separately approved versioned contract.
6. Component 4 uses the accepted record for later analysis within the approved purpose. Unknown exposure remains unknown. Existing historical rows have no retrospective delivery attestation.

## D. Proposed payloads and field semantics

The following JSON illustrates a future internal exchange. Names, required fields, allowed actor/action mappings, and schemas are proposals. The `session` object illustrates the existing measurement payload. The surrounding objects must not be posted to the current endpoint. The examples use invented values and non-production identifiers.

```json
{
  "handoff_version": "applied-support-draft-v1",
  "finalization_id": "10000000-0000-4000-8000-000000000001",
  "recommendation": {
    "evaluation_key": "10000000-0000-4000-8000-000000000002",
    "snapshot_schema_version": "adaptation-evaluation-v1",
    "rule_set_version": "v0.1-research-heuristic"
  },
  "human_decision": {
    "decision_id": "10000000-0000-4000-8000-000000000003",
    "actor_role": "guardian",
    "action": "approve",
    "decided_at_utc": "2030-01-01T09:00:00Z"
  },
  "configuration": {
    "configuration_ref": "10000000-0000-4000-8000-000000000004",
    "revision": 3
  },
  "activity_context": {
    "task_language_tag": "en",
    "passage_ref": "fictional-passage-01",
    "passage_revision": "fictional-revision-01",
    "experiment_assignment_ref": null
  },
  "requested_support": {
    "enable_speech_cues": true,
    "speech_rate_multiplier": 1.1,
    "enable_syllable_assistance": true,
    "enable_line_focus": true,
    "enable_visual_pacing": true
  },
  "delivery": {
    "attestation_ref": "10000000-0000-4000-8000-000000000005",
    "producer_version": "fictional-activity-v1",
    "segments": [
      {
        "start_offset_ms": 0,
        "end_offset_ms": 50000,
        "outcomes": {
          "enable_speech_cues": {"status": "applied", "delivered_value": true},
          "speech_rate_multiplier": {"status": "unknown", "delivered_value": null},
          "enable_syllable_assistance": {"status": "unavailable", "delivered_value": null},
          "enable_line_focus": {"status": "unsupported", "delivered_value": null},
          "enable_visual_pacing": {"status": "failed", "delivered_value": null}
        }
      }
    ]
  },
  "measurement_definition_version": "fictional-component3-draft-v1",
  "session": {
    "learner_id": "10000000-0000-4000-8000-000000000006",
    "client_session_id": "10000000-0000-4000-8000-000000000007",
    "session_start_time": "2030-01-01T09:05:00Z",
    "session_end_time": "2030-01-01T09:05:50Z",
    "task_type": "independent_reading",
    "difficulty_tier": "intermediate",
    "support_mode": "adaptive",
    "completion_status": "completed",
    "document_id": null,
    "words_attempted": 50,
    "words_correct": 45,
    "target_word_count": 50,
    "active_duration_ms": 40000,
    "total_duration_ms": 50000,
    "hesitation_count": null,
    "total_pause_duration_ms": null,
    "pause_count": null,
    "replay_count": 0
  }
}
```

An illustrative acknowledgment from the **proposed** receiving contract would contain `receipt_version: "applied-support-receipt-draft-v1"`, a server-issued `receipt_id`, and the associated `finalization_id`, stored `reading_session_id` and `client_session_id`. It would acknowledge acceptance of the submitted evidence, including any explicitly unknown outcomes. Today `SessionIngestReceipt.id` identifies the stored session and there is no separate finalized-delivery receipt. Neither acknowledgment measures how the learner responded.

| Field group | Proposed validation and interpretation |
| --- | --- |
| Recommendation and decision | Recommendation reference is nullable for a fixed/manual workflow with no generated advice. A decision reference is required when a human authorization is the basis for the revision. Candidate actions are `approve`, `decline`, and `override`, pending approval. Resolve references within the same learner scope and authorize against the expected configuration revision. Actor role and decision time are server-attributed records. A role string in the handoff cannot grant authority. Keep actor identity in access-controlled audit storage separately from the research export. |
| Configuration and request | `configuration_ref` plus positive `revision` identifies an immutable approved configuration revision in the proposed workflow. Its identity, storage and link to the current settings `row_version` need approval. The activity sends the effective requested settings explicitly. Appearance preferences can be a separately attributed input to a request for supported appearance features. Never treat a preference or a live settings lookup as a request captured at session start. |
| Context and assignment | Keep existing task, difficulty and observed mode explicit in `session`. Capture the language of the presented passage and its versioned reference separately. A nullable assignment reference means no assignment evidence is supplied. Only the authorized research assignment source can attest an arm. A mode value cannot fill the assignment reference. |
| Delivery and timing | Bind the attestation and producer version to the session and requested configuration in the trusted service boundary. Segments use non-overlapping half-open millisecond offsets from activity start. The activity owner must agree the elapsed clock and segment coverage rules with Component 3. Outside attested coverage delivery is unknown. For an in-session override, require a new authorized request reference and revision for the new segment before attributing exposure. This example has one request and one segment. |
| Setting outcomes | `applied` means a setting-specific runtime check confirmed the effective value during the segment. `unavailable` means a supported capability was unavailable for this activity. `unsupported` means the runtime cannot supply it. `failed` means application was attempted and failed. `unknown` means delivery could not be verified. Only `applied` carries a typed value in this draft, including a verified `false`. If a runtime falls back to another configuration, record a separately identified request and verified outcome before attributing that exposure. |
| Units and measurement provenance | Booleans represent enabled/disabled settings, speech rate is a dimensionless multiplier, visual pacing is words per minute, and pause thresholds are milliseconds. Where settings reuse existing Component 4 fields, their current domain constraints remain the starting point. Objective measurements are nonnegative word/event counts and integer milliseconds. Component 4 calculates accuracy as correct ÷ attempted and reading speed as **attempted** words per active minute using its existing guards. Component 3 must agree what counts as an attempt, a correct reading, active time, hesitation, pause, replay and completion, and supply the measurement-definition version. |
| Missing, null and zero | Require one explicit outcome per requested setting in a version that supports delivery reporting. Use `unknown` with `null` when a requested setting has no attestation. Omitted optional telemetry or `null` is unmeasured. A measured zero or an explicitly observed `false` is evidence. Reject unrecognized required status codes and unsupported versions. Missing mandatory session measurements follow the existing receiving contract and the still-open producer finalization policy. |

## E. Keep each state distinct

| State | What it establishes |
| --- | --- |
| Preferred | What the learner chose. The preference can inform a request. |
| Configured | Which revision was saved for the learner or sample. A particular activity may resolve a different effective request. |
| Proposed | What the deterministic rule suggested. Human authorization remains separate. |
| Approved | A verified actor accepted or overrode a proposal for a particular revision. The actual activity request still needs recording. |
| Requested | The activity asked the runtime for a setting. The runtime still has to apply and verify it. |
| Delivered | The trusted runtime verified the effective setting during an attested interval. Learner use and measured outcome are separate observations. |
| Finalized | The accepted session binds its context, measurements and delivery provenance. A Fixed or Adaptive mode label alone supplies no setting-level exposure evidence. |

## F. Idempotency, races and historical integrity

The existing ingestion uses `(learner_id, client_session_id)` and a canonical digest of the current payload. A new write returns 201, an identical authorized retry returns 200 with the same session ID, and a changed payload under the same key returns `409 digest_conflict`. Authorization and consent precede even the retry lookup. The current digest has no knowledge of delivered support. See the [ingestion service](../apps/backend/app/modules/learner_modelling/service.py) and [router](../apps/backend/app/modules/learner_modelling/router.py).

- **Proposed retry identity.** Retain the logical session key and bind one accepted finalization to one server receipt. Include the accepted evidence and its versions in the new canonical comparison. Compare structured content as well as identity. An identical authorized retry should return the same receipt ID. Changing the finalization ID alone must not permit duplicate evidence for the same logical session. Resolve concurrent inserts atomically so a conflicting retry cannot overwrite the winner.
- **Late events and acknowledgments.** The orchestrator needs a documented finalization cutoff. A lost response can be retried with the frozen submission. A delayed event should never silently rewrite an accepted record. A future correction workflow, if approved, must link and supersede the old evidence with an audit trail and suppress double counting. Decide whether to defer finalization pending acknowledgment or finalize with explicit unknown delivery.
- **Concurrent approvals and overrides.** Verify the expected settings revision and current lock ownership at write time. A stale review must be reloaded and reconsidered. An accepted later change applies to a future request by default. If an in-session safety override is permitted, preserve the original request and record the new authorized request and actual interval. Never backfill from the newer settings row.
- **Withdrawal ordering.** Shared policy owners must define the transaction order for withdrawal, writes, retries, pending acknowledgments and downstream research use. Until approved, the existing fail-closed boundary remains. Do not retrieve an old receipt on a retry before rechecking the required access and consent.
- **Immutability and deletion.** Accepted delivery evidence is historical. An approved governed correction or deletion process may supersede or remove it under policy. Updating preferences, recommendation rules or settings must not recalculate past delivery.

## G. Trust and validation

The activity runtime and underlying capability owner attest only to setting outcomes they can verify. Component 3 attests to the measurement summary and finalization process. The orchestrator binds both to the same session, passage and learner scope. Component 4 should verify approved producer identity, references, versions, time bounds and typed values before accepting the joined record. Producer trust, including provenance for offline data, needs approval. A client string or digest does not authenticate a producer.

Any later display or export must identify preferred, configured, requested and delivered values by their source. When telemetry is absent, retain the unknown state. Do not infer exposure from a mode, recommendation, approval or preference. The handoff must not diagnose dyslexia, infer attention or motivation, claim educational improvement, or generate Low/Medium/High support labels.

## H. Privacy, authorization and retention

This draft grants no live permissions. Use the existing authenticated principal and learner-specific relationship checks as the starting security boundary. The current accessibility-preference permission does not authorize support approval or applied-evidence submission. The public [Learners authorization service](../apps/backend/app/modules/learners/service.py) distinguishes relationship authorization from consent. Existing Component 4 learning-support routes deny by default while approved consent evaluation is unresolved. The [consent boundary](component-4-backend-api-contracts.md#consent-remains-blocked) remains in force.

Collect the minimum setting outcomes and session context needed for the approved purpose. Keep child identifiers and actor identity out of demo materials, logs and analyst exports. Exclude raw audio, transcripts, passage text, free-text reasons and credentials from this handoff. Use pseudonymous study identifiers and restrict access to the re-identification mapping; a pseudonym is still linkable data. Minimize dates and rare context combinations in exports where research design permits. Approve consent and assent, purpose-specific access, disclosure, retention, backups, withdrawal, deletion and research reuse before collecting or exporting real learner records. No retention interval or new consent purpose is proposed as approved.

## I. Integration test scenarios and acceptance criteria

Run these scenarios with fictional data and test-only authorization and consent decisions after contracts are approved.

| Scenario | Acceptance criterion |
| --- | --- |
| Approved tip followed by partial delivery | Preserve the proposed values, approved revision, actual request and per-setting attestation independently. An unavailable, unsupported, failed or unknown setting contributes no verified exposure. |
| A learner preference differs from the runtime outcome | The preference remains a preference. Only attested runtime values appear as delivered. Verify a measured `0`, an applied `false` and an unmeasured `null` independently. |
| Fixed or manual support without a recommendation | A valid trace can have no recommendation reference. Mode alone leaves delivery unknown without runtime evidence. A declined proposal leaves the approved configuration unchanged. |
| Lost acknowledgment and concurrent duplicate submissions | Identical authorized retries reuse one stored session and one receipt. Conflicting evidence on the same session key is rejected and leaves prior evidence intact. |
| Stale approval, in-session change and late event | A stale writer cannot overwrite a newer revision. A verified in-session change has its own interval and request reference. Late events cannot change a finalized record through a retry. |
| Unauthorized actor, cross-learner reference, forged producer or withdrawal | Reject without writing evidence or returning a stored receipt to an unauthorized requester. Exercise both transaction orderings for withdrawal and finalization under the approved policy. |
| Invalid version, out-of-range value or timing overlap | Reject unsupported versions and invalid evidence. Do not coerce, invent a setting value or substitute a default mode when the producer must report the observed one. |
| History and research export | Existing rows without delivery evidence remain unknown. Session counts are stable on retry. Approved exports preserve assignment, exposure and outcome separation and exclude identifying fields. |

Existing receiving-side coverage includes [HTTP contract tests](../apps/backend/tests/unit/test_learner_http_api.py), [decision snapshot tests](../apps/backend/tests/unit/test_learner_decision_snapshots.py), and [historical retrieval tests](../apps/backend/tests/unit/test_learner_historical_retrieval.py). They exercise current foundations and do not validate this draft extension.

## J. Open questions and approval gates

| Owner | Decision required before implementation |
| --- | --- |
| Components 1 and 2 with the content and activity owners | Which identifiers and revisions establish the presented passage, language and simplification variant? Which settings are supported, and which runtime event proves each effective value? |
| Component 3 and session orchestrator | Who issues the session UUID and finalization ID? Which measurement definitions, clocks, segment offsets, end-of-session cutoff and late-event policy are shared? |
| Component 4 and shared backend owner | Where are approved revisions, human decisions and delivery attestations stored and versioned? How do older clients coexist with the new contract, and what is the approved atomic write, correction and replay behavior? |
| Shared Auth and Learners/consent owners | Which actor can review, approve, override, lock, request and attest on behalf of which learner? How is producer identity verified? Which purpose, consent and assent apply, and what ordering applies to withdrawal and retries? |
| Research data-governance owner and ethics reviewers | What may be collected or exported, who can read it, how long may it be kept, and how do withdrawal and deletion propagate to backups and research extracts? |
| Supervisor and reading specialist | Which supports and task comparisons are educationally appropriate, and what independently justified outcomes, exposures and protocol are approved for the study? |

Approve the producer, validation and policy contracts before activating a live route or writer. Validate a fictional end-to-end handoff before requesting separate approval for any live pilot.

## K. Fixed-versus-adaptive research implications

Store the approved study assignment separately from observed mode, requested support and attested exposure. A session assigned to Adaptive can receive unchanged, partial or unknown support. Fixed sessions may include agreed accessibility accommodations. Predefine how crossovers, missing delivery, interrupted sessions and exposure intervals are handled. Preserve assignment-based analyses under the approved protocol and identify any separate delivered-exposure analyses explicitly.

Compare tasks with agreed language, passage characteristics and difficulty. Track the actual passage revision and delivered settings, including changes mid-session, and account for repeated learners, order and practice effects. Use independently justified outcomes and a supervisor- and specialist-approved evaluation plan. The [experimental engagement heuristic](component-4-engagement-heuristic.md#f-interpretation-and-research-limitations) is an exploratory summary with separate validity limitations. Neither the heuristic nor existing recommendations establish treatment exposure, effectiveness or ground-truth ML labels.
