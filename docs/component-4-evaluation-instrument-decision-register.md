# Component 4 evaluation instrument decision register

**DRAFT — NOT VALIDATED — SUPERVISOR, SPECIALIST AND ETHICS REVIEW REQUIRED — NO LIVE COLLECTION AUTHORIZED.**

Project J26-IT-354. Step 5.3.2 · Transparent Learner Model & Adaptive Learning Analytics.

## A. Purpose and current limits

Use this register to decide how to evaluate learner experience and adult interpretation in the proposed Fixed versus Adaptive Support study. The [evaluation protocol](component-4-fixed-vs-adaptive-evaluation-protocol.md#f-candidate-measures) leaves instruments, collection windows and outcomes open. Current software evidence consists of demo behavior and fictional tests. There is no verified live feedback linkage, approved study instrument or collected study observation in the reviewed implementation.

## B. Existing instrument inventory

| Interface | Exact learner-facing question | Property | Answer label → value |
| --- | --- | --- | --- |
| Standalone | How hard was this reading? | `difficulty` | Easy → `easy`, In between → `in_between`, Hard → `hard` |
| Standalone | How comfortable did reading feel? | `comfort` | Comfortable → `comfortable`, In between → `in_between`, Uncomfortable → `uncomfortable` |
| Standalone | Would you like to read a little more now? | `willingnessToContinue` | Yes → `yes`, Maybe later → `maybe_later`, No → `no` |
| Device-local Demo | How did reading feel? | `feeling` | Happy → `Happy`, Unsure → `Unsure`, Tired → `Tired` |
| Device-local Demo | Was it easy, okay, or difficult? | `difficulty` | Easy → `Easy`, Okay → `Okay`, Difficult → `Difficult` |
| Device-local Demo | Would you like to continue reading? | `continueReading` | Yes → `Yes`, Maybe later → `Maybe later`, No → `No` |

- **Standalone prompt.** All answers start blank. Send requires at least one answer and passes only selected values with the caller's `sessionId`. Skip calls `onSkip` without submitting. Pending blocks duplicate actions. A rejected callback leaves answers available for retry or Skip, and a different session ID clears the draft. The tests pass a fictional receipt ID and mocked callbacks. The prompt owns no storage, network call or verification of a finalized-session receipt. [Prompt](../apps/mobile/src/features/learnerModelling/screens/PostSessionFeedbackPrompt.tsx), [prompt tests](../apps/mobile/src/features/learnerModelling/__tests__/postSessionFeedback.test.tsx).
- **Demo screen.** Each choice updates an optional field in the local draft. Partial choices can persist and unselected fields display “Not selected”. Clear empties the draft. The screen has no Submit or explicit Skip action, and leaving it records no skip. In supported native development Learner Demo builds, choices can be saved and restored in a device-local demo file. They form one demo draft without a learner or finalized-session key. A journey pointer stored beside the draft provides no binding. [Demo screen](../apps/mobile/src/features/learnerModelling/screens/SessionFeedbackScreen.tsx), [preview state](../apps/mobile/src/features/learnerModelling/preview/PreviewSession.tsx), [demo storage](../apps/mobile/src/features/learnerModelling/preview/demoPersistence.ts), [persistence tests](../apps/mobile/src/features/learnerModelling/__tests__/demoPersistence.test.tsx).
- **Proposed storage.** The draft contract would bind at most one versioned self-report to a verified server session UUID and map `willingnessToContinue` to `willingness_to_continue`. Omitted and null answers would be equivalent and Skip would create no record. The route, table and Live Mode wiring are unimplemented. The existing shared consent dependency fails closed. [Draft request contract](component-4-post-session-feedback-contract.md#b-api-endpoint-and-json-contracts), [draft mobile lifecycle](component-4-post-session-feedback-contract.md#f-session-and-mobile-lifecycle), [current router](../apps/backend/app/modules/learner_modelling/router.py).

The interfaces use different construct wording and coding. General feeling differs from comfort, and the Demo willingness question has no immediate “now” window. Even the two difficulty questions use different anchors. Keep them distinct in any review.

## C. Candidate construct register

Use the same construct ID across the three tables. The research questions are for reviewers. Item wording, administration, scoring and instrument choice remain open.

| ID | Candidate construct | Respondent | Intended research question | Candidate item or instrument source |
| --- | --- | --- | --- | --- |
| C1 | Perceived task difficulty | Learner | How hard did the task feel? | Standalone difficulty item. Demo difficulty item is a separate reference. |
| C2 | Reading comfort | Learner | How comfortable did reading feel during the task? | Standalone comfort item. |
| C3 | Immediate willingness to continue | Learner | Would the learner choose to read more at that moment? | Standalone willingness item. Demo wording has a different time reference. |
| C4 | General feeling or fatigue | Learner | Would a distinct fatigue or affect measure add useful information within the burden limit? | Demo feeling item for review only. Confirm the construct or omit it. |
| C5 | Usability | Learner, with facilitator observations kept separate | Can learners complete agreed app tasks and where do they need help? | Choose an observation procedure or an age-appropriate instrument. |
| C6 | Recommendation comprehension and transparency | Learner | Can the learner explain why a tip appeared and whether it changed a setting? | Reading Tips as stimulus. Choose an independent response task and rubric. |
| C7 | Perceived helpfulness | Learner | Did the learner perceive a particular aid or explanation as useful? | Select an item source after agreeing the object of the rating. |
| C8 | Trust and acceptance | Learner | Is the learner comfortable considering advice and choosing whether to use it? | Select sources for trust and acceptance separately before any combined analysis. |
| C9 | Guardian interpretation of progress | Guardian | Can a guardian interpret progress and its evidence limits? | Guardian report as stimulus. Select a role-specific interpretation procedure. |
| C10 | Educator interpretation of support | Educator | Can an educator distinguish recorded support mode, advice and evidence of delivery? | Educator overview as stimulus. Select a role-specific interpretation procedure. |

| ID | Administration timing | Accessibility or assistance mode | Response scale and coding | Scoring and interpretation | Missingness and skip handling | Session or exposure linkage |
| --- | --- | --- | --- | --- | --- | --- |
| C1 | Candidate immediate post-task window | Accessible self-response or approved neutral read-aloud | Existing three categories in B. Review anchors. | Describe categories as perceived difficulty. Agree any aggregation. | Optional item. Separate omission and Skip. | Verified eligible session and comparable task. |
| C2 | Same candidate post-task window | Accessible self-response or approved neutral read-aloud | Existing three categories in B. Review anchors. | Describe comfort separately from difficulty. | Optional item. Preserve explicit discomfort. | Verified session and known or unknown exposure. |
| C3 | Agree an immediate post-task cutoff | Accessible self-response or approved neutral read-aloud | Existing three categories in B. Retain `maybe_later` separately. | Interpret stated willingness in that window. No numeric score assumed. | Optional item. Preserve explicit `no`. | Verified session and administration window. |
| C4 | Decide whether and when to ask | Review fatigue burden and neutral assistance | Demo labels in B only. Choose a scale if retained. | Avoid ordering Demo feelings or mapping them to comfort. | Distinguish item omission from a decision to omit the measure. | Define task or study window if adopted. |
| C5 | During or after agreed app tasks | Accessible task setup and standardized assistance | Decide observation categories and any response scale. | Predefine completion, errors and help. Keep observer and self-report data separate. | Separate incomplete task, skipped rating and unobserved behavior. | Versioned task, interface and condition window. |
| C6 | After a standardized tip walkthrough | Screen reader or scripted read-aloud without coaching | Decide response format and rubric codes. | Use independently assessed understanding. Clicks supply interaction evidence only. | Separate skipped, unscorable and tip not shown. | Actual tip and explanation shown, recorded separately from assignment. |
| C7 | After the specified aid or explanation was encountered | Accessible self-response with neutral assistance | Select scale and allow for no opportunity to judge. | Report perceived helpfulness for the named support or explanation. | Separate no exposure, skipped and explicit unhelpful response. | Verified aid exposure or documented explanation shown. |
| C8 | After a defined opportunity to see and consider advice | Private self-response with standardized assistance | Choose separate coding for trust and acceptance unless a reviewed instrument justifies combining them. | Distinguish stated acceptance, trust and an observed decision to decline. | Separate advice unavailable, Skip and explicit decline. | Advice version, opportunity to consider and assessment window. |
| C9 | After viewing an authorized report or review scenario | Accessible adult self-response with neutral instructions | Select response format and interpretation rubric. | Score only the guardian's understanding of the report under an approved rubric. | Separate report inaccessible, item skipped and unscorable. | Report version and period under approved access. No child proxy answer. |
| C10 | After viewing an authorized overview or review scenario | Accessible adult self-response with neutral instructions | Select response format and interpretation rubric. | Score only the educator's interpretation of support and uncertainty. | Separate overview inaccessible, item skipped and unscorable. | Overview version and evidence shown under approved access. No child proxy answer. |

| ID | Validation and language suitability evidence needed | External licensing or permission | Responsible approval owner | Status |
| --- | --- | --- | --- | --- |
| C1 | Review meaning and anchors with ages 9–12 for each proposed language. | Local prototype. Verify reuse terms if replaced or adapted from an external source. | Reading specialist | UNCONFIRMED |
| C2 | Confirm children distinguish comfort from ease in each proposed language. | Local prototype. Verify reuse terms for any external replacement. | Reading specialist | UNCONFIRMED |
| C3 | Confirm “now”, “Maybe later” and voluntary refusal are understood consistently. | Local prototype. Verify reuse terms for any external replacement. | Reading specialist | UNCONFIRMED |
| C4 | Determine whether affect or fatigue is wanted and can be asked separately and understood. | Local demo reference. Check terms of any adopted instrument. | Supervisor and reading specialist | UNCONFIRMED |
| C5 | Verify age suitability, common task interpretation, accessible administration and rubric consistency. | Source unselected. Verify rights for the exact version, language and administration mode before adoption. | Supervisor and reading specialist | UNCONFIRMED |
| C6 | Review rubric validity, scorer agreement plan and equivalence across languages and conditions. | Source unselected. Verify rights for any external tasks or rubric. | Supervisor and reading specialist | UNCONFIRMED |
| C7 | Verify comprehension of the rated object and response anchors. | Source unselected. Verify rights for any external scale or adaptation. | Reading specialist | UNCONFIRMED |
| C8 | Review distinct construct definitions, age suitability and language equivalence. | Source unselected. Verify rights for any external scale or adaptation. | Supervisor and reading specialist | UNCONFIRMED |
| C9 | Confirm terminology, role suitability and consistent rubric use in each proposed language. | Source unselected. Verify rights for any external measure. | Supervisor | UNCONFIRMED |
| C10 | Confirm distinctions among mode, advice and delivery under each language and role context. | Source unselected. Verify rights for any external measure. | Supervisor | UNCONFIRMED |

All constructs also require the applicable governance and delivery sign-offs in the [approval matrix](#g-approval-matrix). No external scale, scoring weights, cutoff or licensing permission has been selected.

## D. Research interpretation safeguards

- Keep `maybe_later` categorical pending review. Demo Happy, Unsure and Tired describe different possible experiences and have no validated order as a comfort scale.
- Opening **Why This Tip?** demonstrates that the explanation was opened. Understanding requires independent evidence, such as an approved assessment of why it appeared and whether anything changed.
- Immediate willingness to continue is a self-report about reading more. Trust, perceived helpfulness and acceptance of advice need their own evidence.
- Guardian and educator perspectives are separate responses. Keep each separate from learner self-report. Support-mode summaries in reports describe recorded modes. Claims about actual accommodations require delivery evidence. Keep study assignment, verified exposure and independent outcomes distinct. [Evaluation exposure rules](component-4-fixed-vs-adaptive-evaluation-protocol.md#e-assignment-and-exposure-evidence), [handoff states](component-4-applied-support-handoff.md#e-keep-each-state-distinct).
- UI tests and fictional sessions verify software behavior. They supply no evidence of instrument validity, efficacy, attention, motivation, reading ability or clinical outcomes. Keep any later ML use under a separate approved purpose and dataset protocol.

## E. Accessibility and administration decisions

- Review the reading load for ages 9–12 with a reading specialist. Evaluate short screens, readable spacing and selected states. Existing choice controls use radio roles, text labels, wrapping and a 48-unit minimum height. Verify large-text layout, screen-reader focus and announcement of choices, errors and Skip on the target devices. [Choice controls](../apps/mobile/src/features/learnerModelling/components/PreviewChoiceGroup.tsx), [current UI tests](../apps/mobile/src/features/learnerModelling/__tests__/ageAppropriateUI.test.tsx).
- Approve each language version and check meaning and response anchors across translations. Decide whether a standard read-aloud or other assistance is appropriate. Agree a neutral script, limits on prompting and whether assistance mode is allowed as study metadata. Control adult influence and social desirability, including when guardians or educators are present.
- Use equivalent neutral instructions and windows across Fixed and Adaptive conditions. Avoid item phrasing that implies expected benefit or reveals allocation. Agree what happens when only one condition can show a tip. Confirm frequency, burden and interruption handling. Make Skip easy and preserve access to reading and support after refusal or withdrawal from the questionnaire.

## F. Missing-data taxonomy

| State | What the current software can distinguish | Decision for future study or contract |
| --- | --- | --- |
| Question not answered | Standalone omits the field from a partial callback. Demo shows “Not selected” for absent values. Neither provides a reason for the blank. | Agree item-level coding. The draft treats omitted and null answers alike. |
| Whole prompt skipped | Standalone signals an explicit Skip through a local callback without submitting. Demo has no equivalent action or marker. Neither persists a skip event. | Preserve no write on Skip under the current draft. Recording skip metadata would require separate approval. |
| Prompt never shown | There is no study administration or persistent display record. A missing record cannot establish whether a prompt was shown. | Decide whether a minimized opportunity or display status is needed and allowed. |
| Submission failed | Standalone shows an error when the callback rejects and keeps the draft for manual retry. Demo can show local save failure. Neither provides a persistent research status. | Distinguish confirmed failure from unknown server outcome and approve retry semantics. |
| Session ineligible | The standalone component receives an ID without an eligibility check. Demo has no session binding. | Approve eligibility, including completed, interrupted and abandoned sessions, and any permitted status tracking. |
| Consent or assent unavailable | Neither prompt evaluates live consent or assent. The existing backend learning-support boundary fails closed and provides no feedback record. | Approve checks, withdrawal ordering and whether a minimal eligibility status may be retained. Keep consent details outside study responses. |
| Explicit negative response | Standalone `no` and Demo `No` are explicit selections distinct from missing fields or Skip. | Preserve the relevant instrument version and literal meaning. Do not convert missing, failure or ineligibility to a negative answer. |

The [proposed feedback lifecycle](component-4-post-session-feedback-contract.md#f-session-and-mobile-lifecycle) and [protocol deviation rules](component-4-fixed-vs-adaptive-evaluation-protocol.md#h-missingness-and-protocol-deviations) govern review of any future changes. Blank storage by itself cannot distinguish the reasons above.

## G. Approval matrix

| ID | Accountable owner | Decision question | Required sign-off evidence | Status |
| --- | --- | --- | --- | --- |
| A1 | Supervisor and research lead | Which constructs belong in the study, which are secondary or exploratory, and who responds? | Versioned construct-to-research-question and respondent map, with selected or deferred measures. | UNCONFIRMED |
| A2 | Supervisor and research lead | Which windows, scoring rules, denominators and missing-data treatments support comparisons by assignment and by verified exposure? | Dated protocol and analysis plan specifying comparable windows, permitted exclusions and independent outcomes. | UNCONFIRMED |
| A3 | Reading specialist | Which exact wording, anchors and construct definitions are suitable for ages 9–12, including the local difficulty, comfort and willingness items? | Versioned questionnaire and rationale for retained items, response meanings and scoring. | UNCONFIRMED |
| A4 | Reading specialist | Which language versions, assistance script, accessibility checks and burden limits are acceptable across both conditions? | Reviewed administration script, translation review plan and device accessibility acceptance criteria. | UNCONFIRMED |
| A5 | Supervisor and research lead | If an external measure is proposed, what evidence supports this population and language, and what use, reproduction, translation or digital permissions apply? | Instrument suitability record and permission or license evidence for the exact version and use. | UNCONFIRMED |
| A6 | Ethics and data governance | What guardian permission and child assent are needed, how will refusal be respected, and what participant materials may be used? | Written ethics decision and approved assent, consent, neutral administration and withdrawal materials. | UNCONFIRMED |
| A7 | Ethics and data governance | Which response and status fields may be stored, who may access them, and what retention, deletion and export controls apply? | Approved minimal field list and access, pseudonymization, retention, deletion and export plan. | UNCONFIRMED |
| A8 | Shared Auth and consent owners | Which purpose and learner-self grant authorize submission and receipt retrieval, and which adult roles may access approved study material? | Approved purpose and role/action matrix with fictional cross-learner and impersonation denial cases. | UNCONFIRMED |
| A9 | Shared Auth and consent owners | How are missing or withdrawn consent, concurrent writes and retries ordered before any data or receipt is exposed? | Approved fail-closed transaction and withdrawal contract with fictional retry and denial cases. | UNCONFIRMED |
| A10 | Component 3 session and activity owners | Which finalized-session receipt and status identify an eligible prompt, including duplicate and delayed receipts and interrupted sessions? | Agreed receipt and finalization contract with fictional, scoped retries and eligibility examples. Supervisor and specialist approve eligibility. | UNCONFIRMED |
| A11 | Reading activity owner | What records prove the task, tip display, administration opportunity and delivered support for each condition? | Versioned fictional trace with assignment, prompt opportunity and full, partial or unknown exposure kept distinct. | UNCONFIRMED |

Record decisions against the [cross-component checklist](component-4-cross-component-approval-checklist.md#c-decisions-by-owner) and the [feedback contract's open approvals](component-4-post-session-feedback-contract.md#i-open-approval-questions).

## H. Copy-ready reviewer message

> Could you review which learner and adult experience measures belong in the Fixed versus Adaptive study? The three standalone prompts for difficulty, comfort and willingness are prototypes. Please advise on which items to retain for ages 9–12, suitable language and read-aloud options, acceptable timing and burden, and how we should assess understanding and helpfulness separately. We also need your recommendation on response interpretation and whether an external instrument is appropriate. The register records these choices as unconfirmed and no participant collection is authorized.

## I. Readiness gates before pilot or collection

1. Obtain dated supervisor and specialist sign-off on the versioned instruments, respondent roles, language and assistance, eligibility and timing, scoring and handling of missing responses. Verify permissions for any external materials before use.
2. Verify the session, opportunity and exposure evidence with fictional dry runs across both conditions. Include missing and interrupted sessions, Skip, partial response and failure cases, and check large text and screen-reader behavior. A fictional dry run supports software verification only.
3. Obtain written ethics and governance approval and confirm shared Auth and consent controls, including learner-self submission, assent, purpose, withdrawal, retention and any export. Verify fail-closed enforcement before any live operation.
4. Require explicit approval for the applicable pilot stage before involving children or collecting participant data. Use the [protocol exit criteria](component-4-fixed-vs-adaptive-evaluation-protocol.md#n-exit-criteria-before-any-live-pilot) for the wider study. An unconfirmed gate keeps that stage closed.

## J. Repository references

- **Current role views and interaction.** [Reading Tips](../apps/mobile/src/features/learnerModelling/components/ReadingTipsView.tsx), [guardian dashboard](../apps/mobile/src/features/learnerModelling/components/ParentDashboard.tsx), [educator overview](../apps/mobile/src/features/learnerModelling/components/EducatorReadingOverview.tsx) and [backend projections](../apps/backend/app/modules/learner_modelling/dashboard_projections.py).
- **Current receipt and handoff limits.** [Receipt schema](../apps/backend/app/modules/learner_modelling/api_contracts.py), [session handoff](component-4-integration-handoff.md#exact-arrival-path-and-current-gap), and [proposed delivery attestation](component-4-applied-support-handoff.md#d-proposed-payloads-and-field-semantics).
- **Research boundaries.** [Engagement heuristic interpretation](component-4-engagement-heuristic.md#f-interpretation-and-research-limitations), [implementation audit](component-4-completion-audit.md), and [research workspace](../research/README.md). The prototype prompts, storage and tests are linked in the [instrument inventory](#b-existing-instrument-inventory).
