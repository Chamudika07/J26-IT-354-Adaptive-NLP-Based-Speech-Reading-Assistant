# Component 4 Fixed versus Adaptive Support evaluation protocol

**DRAFT RESEARCH PROTOCOL — NOT APPROVED — NO PARTICIPANT DATA COLLECTED UNDER THIS PROTOCOL.**

Project J26-IT-354. Component 4: Transparent Learner Model & Adaptive Learning Analytics. This draft is for supervisor and specialist review. Every design and collection decision in the [approval register](#m-approval-and-decision-register) is unconfirmed.

## A. Study purpose and scope

The proposed study asks whether an approved Fixed Support policy and an approved Adaptive Support policy differ on an independently justified reading outcome for comparable tasks. It also asks how reliably the activity delivers the assigned support and how learners and authorized reviewers experience the recommendations. Performance during a supported task describes performance in that setting. A claim about learning or transfer would need a separately designed assessment under agreed conditions.

Software verification can use fictional data to check deterministic rules, settings attribution, missingness and receipt handling. It cannot establish educational effectiveness. The current engine produces advisory recommendations. The current receipt acknowledges a stored session and does not attest to accommodation-level delivery. Real upstream measurement integration is unverified and shared learning-support consent still fails closed. The repository audit found fictional fixtures and no approved study dataset or proposal PDF in the inspected checkout. [Completion audit](component-4-completion-audit.md), [current receiving contract](component-4-backend-api-contracts.md#component-3-finalized-session-handoff), [integration gap](component-4-integration-handoff.md#exact-arrival-path-and-current-gap).

## B. Research questions and candidate hypotheses

| Proposed question | Candidate hypothesis or decision |
| --- | --- |
| Under an approved design, do the two assigned policies differ on a reading outcome assessed at an agreed time under comparable conditions? | **PROPOSED H1.** The conditions could differ on the eventual independently justified outcome. Agree its definition, assessment conditions, and whether a directional hypothesis is warranted before collection. |
| How closely does actual support delivery correspond to assignment and the activity request in each condition? | **PROPOSED fidelity question.** Describe full, partial and unknown delivery and reasons for deviations. No directional hypothesis or fidelity threshold is selected. |
| How do learners and authorized reviewers understand and accept the tips, and how easily can they use the reading workflow? | **PROPOSED experience question.** Assess comprehension, usability and acceptance separately with approved instruments. Confirm whether these comparisons are hypothesis-driven or exploratory. |

The supervisor must approve the questions, any hypotheses, educationally meaningful differences and interpretation, and the role of each measure. The draft makes no claim about effect size, improvement or significance.

## C. Proposed conditions

| Condition | Proposed implementation for evaluation |
| --- | --- |
| **Fixed Support** | Begin from an approved support configuration and maintain it over the agreed comparison window, subject to documented safety and accessibility exceptions. Existing accommodations may be included. |
| **Adaptive Support** | Use the same agreed accessibility baseline, then permit documented adjustments using approved evidence, a versioned rule and the approved human review workflow. A tip alone changes no setting. |

`baseline_fixed`, `adaptive` and `manual_override` in the application are configuration or observed-mode values. Study assignment requires a separate authorized record. Manual override is an unresolved protocol issue. Specify who can override, for what reasons, whether the activity can continue safely, and how an override affects exposure reporting. Preserve the original assignment and record any permitted change separately. Decide whether the two conditions expose the same explanation and review interface. If the experience differs by design, the comparison concerns the combined workflow. [Advisory rules](../apps/backend/app/modules/learner_modelling/adaptation.py), [handoff state definitions](component-4-applied-support-handoff.md#e-keep-each-state-distinct).

## D. Candidate designs for supervisor review

| Candidate | What it would compare | Questions and safeguards to review |
| --- | --- | --- |
| Within-learner | Each learner experiences both conditions, with matched tasks over agreed periods. | Decide whether order can be balanced and comparable passages alternated. Practice and support learned in an earlier period may carry into the next. Decide whether that carryover can be handled without withdrawing accommodations. |
| Between-group | Each learner remains in one assigned condition for the agreed window. | Decide how to allocate learners and handle initial differences, facilitator effects and support shared between groups. Repeated sessions still belong to the same learner. |

The final design, allocation unit and method, recruitment criteria, sample size, duration and scheduling remain **UNCONFIRMED**. The supervisor and specialist should assess feasibility and accessibility before choosing. No sample-size calculation or claim about statistical power is made here.

## E. Assignment and exposure evidence

| Record | Proposed evidence and interpretation |
| --- | --- |
| Study assignment | Study-scoped assignment identifier, assigned condition and applicable period from the approved allocator. This persists when an activity is missed, overridden, or only partly delivered. |
| Recommendation and human decision | Independently reference the proposed change and rule version, and an authorized approval, rejection or override if one occurred. Record the approved support revision separately. A fixed session may have no recommendation. |
| Requested settings | Capture the activity's effective request at session start against the approved revision and actual task version. Attribute any separately permitted appearance preference to its source. |
| Delivered settings | Require setting-specific runtime attestation and interval boundaries for verified delivery. Preserve partial delivery per setting and interval. An unavailable, unsupported, failed or unknown setting supplies no verified exposure. Record authorized changes and actual delivery separately. |
| Finalized session and receipt | Link the logical session, frozen finalized evidence and accepted receipt. An exact retry must retain the same accepted identity once the proposed contract is approved. Today the receipt contains only `id`, `client_session_id` and `created`. Do not infer exposure when an older or incomplete record lacks a delivery attestation. |

Study assignment, configuration mode, and intended and delivered support answer different questions. The [applied-support payload draft](component-4-applied-support-handoff.md#d-proposed-payloads-and-field-semantics) defines candidate interfaces. The current [receipt schema](../apps/backend/app/modules/learner_modelling/api_contracts.py) does not implement those fields.

## F. Candidate measures

**No primary outcome has been selected.** Accuracy or task completion could be considered for primary-outcome review if the supervisor and specialist approve the task, scoring, timing and independent assessment procedure. The measures below remain candidates. Software telemetry can describe what was recorded during an activity. An independent assessment needs its own approved collection and scoring procedure, separate from the evidence used to generate advice.

| Candidate and role | Definition and units | Proposed source and missingness | Current support and verification needed |
| --- | --- | --- | --- |
| Reading accuracy · descriptive telemetry or potential primary candidate under independent assessment | Correctly read ÷ attempted words, a proportion or percentage. | Component 3 finalized counts for session telemetry, or a separately approved scored task for independent assessment. Zero attempts leaves the software rate unavailable. Record unscorable observations. | Deterministic calculation exists. Confirm alignment, repeat attempts and correct-word definitions. Validate independent scoring separately. |
| Attempted reading speed · descriptive or secondary candidate | Attempted words per active minute. | Component 3 attempted count and active milliseconds. The existing default leaves WPM unavailable below 1,000 ms; zero attempts with sufficient active time gives measured zero. | Deterministic calculation exists. Confirm clock and attempted-word rules; this rate does not represent correct words per minute. |
| Hesitation frequency · descriptive or exploratory candidate | Hesitations per attempted word, scaled to events per 100 attempts. | Optional Component 3 hesitation count and attempted words. Missing count or zero attempts leaves frequency unavailable. Measured zero with positive attempts gives a zero rate. | Calculation and display exist. Confirm the event definition and distinguish hesitation counts from pause counts and pause duration. |
| Task completion and interruptions · descriptive or potential primary candidate under independent assessment | Declared completed, interrupted or abandoned status. An approved completion outcome could use counts or a proportion with a predefined denominator. | Session orchestrator reports actual status, with reason categories only if approved. Missing status is unresolved evidence for study purposes; the API default is `completed`. | Status is stored. Approve completion criteria and an independent assessment if chosen. Attempted-to-target progress is a separate derived value. |
| Active reading time · descriptive or secondary candidate | Active time in milliseconds, optionally displayed in seconds. | Component 3 and the activity clock. A measured zero is valid; a missing required duration needs a finalization rule and cannot be sent as zero. | Schema requires active duration and bounds it by elapsed time. Agree how playback, background time, pauses and interruptions affect it. |
| Engagement heuristic · exploratory only | Unitless 0–1 composite of completion, active-time fraction and pause duration. | Existing deterministic calculation from finalized inputs. Missing pause duration, zero target or zero elapsed duration leaves it unavailable. Measured zero pause is valid; zero active time can still leave a completion contribution. | `v0.1-research-heuristic` exists. Approve any exploratory use and freeze formula and weights. It shares inputs with other measures and does not establish attention, motivation, or learning. |
| Learner-reported difficulty, comfort and willingness to continue · participant-reported secondary candidates | Three separate optional categorical answers. | An approved age-appropriate prompt in a fixed post-task window. Keep a skipped item, a skipped questionnaire and an unanswered form distinct from negative responses. | A standalone prompt is tested with fictional data and mocked submission. Live session-linked collection is unavailable. Approve wording, administration, eligibility and scoring before use. |
| Usability · secondary candidate | Completion of predefined interface tasks, assistance or errors, or ratings on an approved instrument. Units depend on the instrument. | Approved observation or questionnaire at preset times. Record incomplete tasks and missing responses separately. | UI tests verify behavior. A participant instrument and collection workflow were not found. Approve age suitability, facilitator instructions and scoring. |
| Transparency and recommendation comprehension · secondary candidate | Ability to explain why a tip appeared and whether a setting changed, using an approved rubric or response categories. | Independently scored comprehension prompts after a standard walkthrough. Record skipped and unscorable responses separately. | Reading Tips can display supplied reasons and advisory status. No comprehension instrument or study scoring exists in the inspected code. Approve the rubric and scorer procedure. |
| Acceptance · participant-reported secondary candidate | Willingness to use the system or accept advisory support, recorded as approved response categories or scale points. | Approved learner and reviewer instruments. Analyze roles separately. Missing responses and decisions to decline a tip are distinct. | Demo interaction and feedback do not provide a validated acceptance measure. Choose respondent roles, timing and interpretation. |

Repository references: [analytics calculations](../apps/backend/app/modules/learner_modelling/analytics.py), [receiving schema](../apps/backend/app/modules/learner_modelling/schemas.py), [engagement missingness](component-4-engagement-heuristic.md#c-missingness-and-edge-cases), [standalone feedback prompt](../apps/mobile/src/features/learnerModelling/screens/PostSessionFeedbackPrompt.tsx), [fictional feedback tests](../apps/mobile/src/features/learnerModelling/__tests__/postSessionFeedback.test.tsx), [proposed feedback contract](component-4-post-session-feedback-contract.md), and [Reading Tips tests](../apps/mobile/src/features/learnerModelling/__tests__/readingTipsPresentation.test.tsx).

## G. Task comparability and measurement timing

- Agree passage identity and revision, presented language, task type and difficulty. Log the actual presented variant, especially where simplification changes the text. Verify comparison materials and scoring equivalence with the specialist. Current history groups by task, difficulty and mode without matching passage revision or language.
- Hold the agreed task conditions constant where appropriate and record verified support delivered. If a difference in text or support is intended as part of the intervention, specify it in advance so the resulting comparison is interpretable.
- Component 3 and the activity owner must agree attempted and correct word definitions, repeated words, hesitation, pause, replay, completion and clock boundaries. Distinguish active reading, elapsed time and attested support intervals.
- Predefine the same measurement windows for both conditions. Candidate windows include baseline before exposure, during activity, immediate post-task, and a separate approved assessment window for retention or transfer if studied. Set allowable scheduling deviations, cutoff rules and window duration before collection. Do not use the app's dashboard window or minimum trend counts as study requirements. [Historical comparison constraints](component-4-engagement-heuristic.md#e-longitudinal-comparison-constraints).

## H. Missingness and protocol deviations

| Event | Proposed handling to approve before collection |
| --- | --- |
| Missing versus measured zero | Retain measurement status separately from the value. Never silently impute zero or reuse earlier evidence as though it belonged to the current session. |
| Incomplete or interrupted task | Preserve the original status and available measurements. Predefine which outcomes are scorable and keep interruption and device failure distinct from a completed task with a low score. |
| Dropout or missed assessment | Retain an approved accounting of assigned participants and missing windows. Review differential loss by condition and keep nonattendance distinct from technical failure or withdrawal. |
| Partial or unknown delivery | Preserve assignment. Attribute only attested exposure and report missing delivery coverage separately. Do not relabel the session as Fixed or Adaptive from the settings it appears to have used. |
| Human override or crossover | Record the permission and actual effective interval through the approved workflow. Predefine how to report the deviation while preserving the original assignment. |
| Retry or late event | Deduplicate by approved session and receipt identity. Use a predefined finalization cutoff and a governed correction workflow where allowed. An accepted receipt must not silently change. |
| Consent withdrawal | Stop further collection and recheck permitted access and use according to the approved ordering and withdrawal policy, including pending submissions and exports. Follow that policy for retention or deletion of existing records. |

## I. Proposed analysis principles

- **Assignment-based analysis** would compare learners or periods according to the approved allocation, with deviations and missingness reported. **Verified-exposure analysis** would use only attested setting events under explicitly stated eligibility and coverage criteria. Disclose the distinct questions and selection risks. Neither analysis can substitute the mode field for assignment or delivery evidence.
- Plan for repeated sessions within a learner. A within-learner design could compare paired learner-level summaries or use a model accounting for learner and period. A between-group design could compare learner-level summaries or use a clustered analysis. These are options for review. No final statistical test is selected and no power is claimed.
- Freeze each outcome, scoring rule, window, eligibility rule, exclusion and missing-data treatment before collection. Specify how to examine incomplete or unknown data and how alternative assumptions will be reported. Report the approved measure and its denominator separately from any exploratory composite.
- Keep variables measured after assignment, including overrides, delivery and feedback, distinct from baseline variables. Treat exposure and subsequent events as part of the realized workflow. Avoid adjusting or filtering an assignment comparison on post-treatment variables without an explicit analysis question and justification. Time-stamp the prediction or decision cutoff where relevant so future or post-decision evidence cannot leak into earlier analyses.
- Keep ML outside this protocol. Any later supervised work requires a separate approved dataset, defensible independent target, and learner-level data splits. Current rule outputs and fictional fixtures cannot supply ground-truth support labels. [Research workspace](../research/README.md).

## J. Data governance

- Obtain written ethics approval and approved parental or guardian informed consent and age-appropriate child assent before participation. Establish who verifies authority, handles refusal or withdrawal, and confirms eligibility for each collection purpose. The existing fail-closed consent boundary remains in force throughout planning.
- Approve least-privilege roles for administering tasks, accessing participant records, validating receipts and exporting data. Separate account identity, consent records and study outcomes. Restrict the mapping from study pseudonyms to identities to authorized custodians. Avoid raw audio, transcripts and identifying free text unless a separately approved purpose requires them.
- Document approved storage, access, retention and deletion, including backups and logs. Specify withdrawal ordering, what may be retained, and how requests propagate to prior research exports. Pseudonymize approved exports and verify a minimum-field allowlist and disclosure rules before release. No retention interval or export permission is set by this draft. [Consent boundary](component-4-backend-api-contracts.md#consent-remains-blocked), [applied-support privacy and retention](component-4-applied-support-handoff.md#h-privacy-authorization-and-retention).

## K. Blank evaluation evidence table

Proposed review structure only. This is not an implemented database schema or an export approval. The table contains headings only. Use a minimal eligibility status if governance approves it and keep consent records outside research exports.

| Pseudonymous learner reference | Session or receipt reference | Assigned condition | Observed support mode | Task, passage version, and language | Approved support revision | Requested support reference | Delivered support evidence status and attestation reference | Outcome availability and window | Protocol deviation | Consent and assent eligibility status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

## L. Risks and validity limitations

- **Selection and attrition.** Eligibility and recruitment can shape who is represented. Missing tasks or responses may differ by condition. Keep the flow and exclusions visible in analysis.
- **Passage and difficulty confounding.** Language, presented variant and level can change results. Capture them and predefine task comparisons.
- **Repeated measures, practice and carryover.** Several sessions from one learner are related. Earlier tasks, tips or support can change later performance. Account for learner, order and period under the approved design.
- **Assignment and exposure mismatch.** Fallback, partial delivery, overrides or support use outside the activity may differ by condition. Document deviations and uncertainty. A configured mode cannot verify delivered treatment.
- **Heuristic circularity and instrument validity.** The engagement heuristic uses timing and completion already used elsewhere in the evidence. Treat it as exploratory and review measure validity independently. Readability or software tests cannot establish whether learners understood, accepted or benefited from the intervention.
- **Interpretation.** This draft and its fictional software evidence support no causal or clinical conclusion. Any eventual claim must be bounded by the approved design, real evidence and its limitations.

## M. Approval and decision register

| Owner role | Decision and evidence required | Status |
| --- | --- | --- |
| Supervisor and research lead | Approve questions and hypotheses, design, allocation, sample-size rationale, duration, primary and secondary outcomes, independent assessment windows and analysis plan. | UNCONFIRMED |
| Reading specialist | Approve accommodations, allowable support adjustments, threshold rationale, task comparability, assessment scoring and age-appropriate participant instruments. | UNCONFIRMED |
| Components 1–3 and reading activity owner | Verify presented passage provenance, actual variant, measurement definitions and time windows, and delivery attestation and session finalization contracts with a fictional end-to-end example. | UNCONFIRMED |
| Component 4 and shared backend owner | Approve compatibility, revision linkage, receipt validation, duplicate/correction semantics and separate assignment and delivery representation. | UNCONFIRMED |
| Shared Auth and consent owners | Approve learner relationships, producer authentication, reviewer and override authorities, consent evaluation and access, and ordering for withdrawal and retries. | UNCONFIRMED |
| Ethics and data-governance owners | Approve recruitment and materials, parent/guardian consent, child assent, permitted fields, storage, retention, deletion and export controls. | UNCONFIRMED |

Record dated sign-off and the accepted protocol version against the [cross-component approval checklist](component-4-cross-component-approval-checklist.md#c-decisions-by-owner).

## N. Exit criteria before any live pilot

1. Supervisor and specialist approve the versioned protocol, including the selected design, allocation, sample-size rationale, duration, assessment conditions, outcomes, analysis plan and override safeguards.
2. Technical owners approve and verify the joined handoff with fictional inputs across both conditions. Acceptance covers observed passage and language, assignment provenance, delivered settings or explicit unknowns, valid receipt linkage, duplicate and conflict handling, and missing or late evidence. Fictional verification establishes software readiness only.
3. Auth and consent owners approve and verify producer identity, role permissions, consent and assent checks, and withdrawal behavior. Test denial and cross-learner isolation in the approved non-live setting before a pilot.
4. Ethics and data-governance approvals are on record. Approved participant materials, consent and assent procedures, minimum data fields, storage, deletion and export controls are operationally verified. Any proposed feedback collection has its own required approvals.
5. The study team confirms the approved tasks, instruments, collection windows, scoring procedures and facilitator instructions are usable in a fictional dry run. The supervisor explicitly authorizes the next stage under the agreed approvals before recruitment or live collection.
