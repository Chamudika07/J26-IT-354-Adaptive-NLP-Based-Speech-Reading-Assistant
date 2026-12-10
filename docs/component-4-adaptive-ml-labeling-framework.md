# Component 4 adaptive-support ML labeling framework

**PROPOSED FOR SUPERVISOR AND SPECIALIST REVIEW — NO VALIDATED LABELS OR TRAINING DATASET AVAILABLE.**

Project J26-IT-354. Step 7.2 found no independent support-need labels in the
repository or available research data. This framework proposes how to obtain
them after approval. The current fixtures are fictional and the study protocol
is still a draft. [Completion audit](component-4-completion-audit.md#fr01-fr14-mapping) ·
[Study readiness](component-4-fixed-vs-adaptive-evaluation-protocol.md#n-exit-criteria-before-any-live-pilot)

## A. Prediction question

> What level of support is independently judged appropriate for this learner's next comparable reading task, based only on evidence available before that task?

One example represents a learner, a planned comparable task and a frozen
prediction cutoff. The target is a specialist judgment about appropriate
task support. Clinical status, learner ability and intervention effectiveness
are outside the target. Agree comparability criteria for language, passage,
task and difficulty before choosing cases.

## B. Proposed target and C. Support interpretation

All descriptions below are **proposed and unvalidated**. They illustrate
observable configurations that reviewers can discuss. They establish no
performance thresholds, clinical cutoffs or approved intervention levels.

| Proposed rating | Candidate interpretation | Observable configuration examples for rubric review |
| --- | --- | --- |
| Low support | Routine access options are expected to suffice for the specified task. | Usual reading layout and access to an optional cue or replay. Preserve required accessibility accommodations. |
| Medium support | Additional help may be appropriate at selected parts of the task. | Targeted speech or syllable cues, or line focus for selected segments. |
| High support | More sustained or coordinated scaffolding may be appropriate for this task. | A combination of pacing, line focus and speech or phoneme cues across a larger part of the task. |
| Insufficient evidence / not labelable | The permitted evidence or task description cannot justify a rating. | Record the missing, unscorable or incomparable evidence and leave the supervised target unset. Preserve the case in the quality audit. |

The reading specialist and supervisor must define the permitted supports,
bundles, intensity, frequency and evidence required for each distinction.
They must decide how baseline accommodations, learner preferences, language
and task difficulty affect judgments and when raters should abstain.
Availability of a feature in settings establishes only that it can be
configured. A delivered setting needs separate runtime evidence.
[Support settings model](../apps/backend/app/modules/learner_modelling/models.py) ·
[Support states](component-4-applied-support-handoff.md#e-keep-each-state-distinct) ·
[Owner decisions](component-4-cross-component-approval-checklist.md#c-decisions-by-owner)

## D. Independent labeling workflow

1. **Freeze the case.** Set a UTC prediction cutoff before the next task starts
   and before its support decision is observed. Include only comparable prior
   sessions that were finalized and whose measurements were available by the
   cutoff. Freeze the permitted packet, its context, and the rubric version.
   Exclude late corrections first available after the cutoff.
2. **Build the blinded packet.** Show pseudonymous cases, the planned task
   context known at cutoff, permitted prior measurements and their
   completeness. Hide the rule engine's actions, reasons, thresholds and
   suggested settings. Hide earlier ratings, other reviewers' decisions,
   decisions made for the next task, later delivery and outcomes, and
   identifying data. Prior context may describe a past session as recorded.
   A mode or configured setting supplies no proof of delivery.
3. **Obtain independent reviews.** In a future approved pilot, at least two
   qualified reviewers independently rate the same frozen packet using the
   same rubric. Each can select insufficient evidence and give an approved
   reason code. Lock original decisions before reconciliation. The rubric
   calls for educational judgment from permitted evidence. A formula that
   assigns ratings directly from predictor cutoffs would instead reproduce
   those cutoffs.
4. **Review disagreements separately.** Preserve each independent decision
   and record disagreement, abstentions and the adjudication result separately.
   Use an agreed adjudication process with the same blinded packet. Preserve
   unresolved cases without a training target. Report agreement and class
   distributions before adjudication as well as final coverage afterward.
5. **Limit use to approved research.** Obtain written research, consent,
   assent and data-governance approvals before collecting child data. Define
   permissions, secure storage, retention, withdrawal and research export.
   Rater comments or rationale stay in restricted review records.
   [Governance gate](component-4-fixed-vs-adaptive-evaluation-protocol.md#j-data-governance)

## E. Proposed dataset schema

This is a logical design for future approved research data. Case and rating
records link by a research-generated case key. Only the explicitly approved
predictor fields enter the model feature matrix. No dataset rows are supplied.

| Record and field | Type and role | Definition |
| --- | --- | --- |
| Case · `learner_pseudonym`, `case_id`, `planned_task_id` | Opaque strings · linkage only | Group all sessions for one learner. Identify one prediction decision and its planned task. Keep identifiers and crosswalks outside the feature matrix. |
| Case · `task_context` | Categorical fields · candidate inputs after review | Task type, difficulty and approved language or passage characteristics known at cutoff. Keep raw passage IDs and revision IDs as audit metadata only. |
| Case · `prediction_cutoff_at`, `evidence_available_at`, `packet_version` | UTC timestamps and version · audit only | Bound the evidence in the frozen packet. Preserve per-source availability and provenance for reproduction. Exclude timestamps and versions from model inputs. |
| Predictor · `prior_reading_features` | Numeric or nullable · candidate inputs | Approved summaries of prior comparable sessions. Candidate measurements include attempted and correct counts, active duration, accuracy, attempted WPM, and distinct hesitation, pause and replay measures where available. Define lookback, aggregation and measurement version before extraction. |
| Predictor · `evidence_completeness` | Counts and indicators · candidate inputs | Eligible session and valid observation counts, plus unavailable-measurement indicators derived at cutoff. Keep missing values separate from measured zero. |
| Rating · `rater_pseudonym`, `independent_decision`, `rubric_version` | Opaque string, enum and version · restricted labels and audit only | One locked decision per rater and case under the frozen rubric, including insufficient evidence. Store rating provenance and approved reason or abstention codes here. |
| Review · `adjudicated_target`, `review_status`, `label_provenance` | Nullable enum, status and structured audit metadata | Preserve the final eligible Low, Medium or High target separately from original ratings. Record method, rubric, adjudicator provenance and whether pending, agreed, adjudicated or unresolved. Keep unresolved or insufficient cases out of supervised fitting and account for them in coverage. |

[Existing telemetry fields](component-4-finalized-telemetry-measurement-dictionary.md#c-field-by-field-measurement-dictionary) ·
[Analytics calculations](../apps/backend/app/modules/learner_modelling/analytics.py) ·
[Advisory adaptation rules](../apps/backend/app/modules/learner_modelling/adaptation.py)

The backend derives accuracy, attempted WPM and hesitation frequency from
submitted evidence. Its engagement score is exploratory and outside the
initial candidate feature set. Advice, configured settings and verified
delivery describe different things. Rule outputs and later delivery or
outcomes belong outside both the feature matrix and blinded rating packet.

## F. Requirements before supervised training

- Approve the prediction question, task comparability rules, data collection
  and versioned rubric. Verify producer measurement definitions and evidence
  provenance for the permitted features.
- Obtain independently collected ratings through a consistent blinded
  procedure. Review disagreement and abstention cases, preserve original
  ratings, and identify which adjudicated labels are eligible for fitting.
- Inspect class counts by learner as well as by case, pre-adjudication
  agreement, missing evidence, abstention coverage and possible class or
  context imbalance. Have the supervisor approve feasibility based on
  those findings before any fit. No numerical acceptance threshold is set here.
- Assign disjoint training, validation and held-out test sets by learner,
  keeping all cases from a learner together. Audit every join and verify that
  feature availability precedes the case cutoff. Fit preprocessing using
  training data only, use validation for model selection, and evaluate the
  frozen procedure once on the untouched learner-level test set. Confirm that
  the splits support the proposed classes and contexts before reporting results.

## G. Exploratory alternatives

A synthetic Decision Tree could demonstrate how faithfully a model imitates
the current rule engine. Label that exercise as software rule imitation and
assess agreement with the rules. Its targets come from the same policy the
tree is learning, so the exercise supplies no independent evidence about
appropriate reading support. Keep any such demonstration separate from the
proposed labeled dataset.

The existing NAEP OLS experiment is a retrospective external fluency benchmark.
It predicts released passage correct WPM from word-list and pseudoword-list
correct WPM. NAEP fluency measurements provide no Low/Medium/High support
ratings. [Committed NAEP results and limitations](component-4-naep-orf-ml-experiment-results.md#h-research-limitations)
