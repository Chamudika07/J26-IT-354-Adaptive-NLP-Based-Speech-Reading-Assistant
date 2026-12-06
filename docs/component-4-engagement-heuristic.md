# Component 4 experimental engagement heuristic

## A. Purpose and scope

This document describes the existing `v0.1-research-heuristic` for reproducibility. It is a deterministic summary of recorded completion and timing inputs. It is unvalidated for educational or clinical interpretation. The implementation accepts finalized session summaries from a producer. The Component 3 handoff leaves producer measurement definitions open, and fictional fixtures demonstrate calculation behavior only.

## B. Formula and component definitions

The default score is `clamp(round(0.50 × C + 0.30 × A + 0.20 × P, 4), 0, 1)`, where `clamp` limits the result to the interval from 0 to 1. The implementation uses Python `round` and rounds the components before combining them as shown below. Durations are in milliseconds.

| Component | Calculation |
| --- | --- |
| Completion (`C`, 50%) | Let `f = min(1, words_attempted / target_word_count)`. For `completed`, `C = 1.0` regardless of attempted count. For `abandoned`, `C = round(f, 4)`. For `interrupted`, `C = round(0.50 × f, 4)`. The status is producer-supplied or defaulted by ingestion. Correct word count does not contribute to this component. |
| Active-time fraction (`A`, 30%) | `A = round(min(1, active_duration_ms / total_duration_ms), 4)`. |
| Pause-duration component (`P`, 20%) | With positive active time, `P = round(max(0, 1 − min(1, total_pause_duration_ms / (0.50 × active_duration_ms))), 4)`. With zero active time, `P = 0.0`. The unrounded component declines from the first positive pause duration and reaches zero when pause duration is half the active duration. That half-duration point is a formula constant with no validated educational meaning. |

The separate factual `pause_time_ratio` uses total elapsed time as its denominator. The heuristic's pause component uses half the active duration. Pause count, replay count, hesitation count, accuracy and self-reported feedback do not enter the composite.

## C. Missingness and edge cases

| Input or condition | Current behavior |
| --- | --- |
| Pause duration omitted or `null` | Ingestion maps both to `None`. The heuristic returns no score, `is_computable=False` and all three subscores as `None`. `missing_measurements` includes `total_pause_duration_ms`. |
| Pause duration recorded as `0` | This is usable telemetry. With positive active time the pause component is `1.0`. With zero active time it is `0.0`. An optional pause or replay count, including a count of zero, does not fill missing pause duration. |
| Target word count or elapsed duration is `0` | Either makes the score unavailable. The field name is added to `missing_measurements` along with any other failing input. The list can therefore include a supplied value that is unusable as a denominator. |
| Active duration is `0` | A score is still computable if target and elapsed duration are positive and pause duration is present. The active and pause components are zero, so only completion contributes. For this case, a declared completed session scores `0.50` with the default weights. |
| No attempted words | This alone does not make the heuristic unavailable. With a positive target, the attempted fraction is zero. The declared completion status still determines how the completion component is assigned. |

At ingestion, word counts and durations are bounded nonnegative integers. Attempted words must cover correct words, and active duration and pause duration are each bounded by elapsed duration. Session timestamps must be timezone-aware, with end at or after start. The schema does not reconcile elapsed duration with the timestamp difference, enforce a combined active-plus-pause limit, or infer completion from counts. The producer still needs to define clock boundaries, overlap and completion criteria. Send observed context and status explicitly because ingestion defaults to `independent_reading`, `intermediate`, `adaptive` and `completed` when those fields are omitted.

**Hesitation and pause telemetry.** `hesitation_count`, `pause_count` and `total_pause_duration_ms` are separate fields. The hesitation helper's docstring describes a pre-word acoustic pause of at least 2.5 seconds. The helper consumes a count and does not detect events or verify their duration. The producer definition and threshold still require agreement under the handoff. Hesitation frequency is `round(hesitation_count / words_attempted, 4)` in **hesitations per attempted word**, displayed in the chart after scaling by 100. An absent count or zero attempts leaves this rate unavailable. A measured count of zero with positive attempts yields a zero rate. The separate per-minute rate uses active duration and is unavailable below its default 1,000 ms minimum.

## D. Versioning and reproducibility

Ingestion computes the default score and stores it, when available, with `v0.1-research-heuristic`. The identifier is returned even when the score is unavailable. Historical retrieval reads a minimal raw-telemetry projection and recomputes scores with the current default implementation. It does not replay the stored score or version. A future default change could therefore change a historical report generated from the same rows.

The calculation helper accepts custom weights and returns the weights used, but it emits the same version identifier for custom and default weights. A matching version alone cannot establish equivalent weights. Longitudinal comparisons block engagement trends when scored observations in a partition carry different versions. They report `mixed_metric_versions` and `insufficient_evidence` and omit early/late means and numeric change. The pooled descriptive mean and first/latest values can still appear and should not be interpreted as a comparable trend.

For future formula changes, assign an explicit version to changes in weights, components, eligibility or rounding, and retain the exact configuration and telemetry definitions needed to reproduce a result. Define whether a future report reproduces earlier scores or recalculates a cohort with one specified version. Record that choice in the research analysis.

## E. Longitudinal comparison constraints

History uses session start times in a half-open UTC window and partitions by task type, difficulty tier and support mode (`baseline_fixed`, `adaptive` or `manual_override`). It orders observations by timestamp and session ID. Within a partition, a trend compares the earliest three and latest three valid observations for that metric when there are at least six and the metric is comparable. The six-observation rule is an implementation requirement for producing a trend. It is not a study sample-size requirement.

Unscored engagement sessions are counted as `engagement_inputs_missing`, including zero target or elapsed duration. Missing observations are not imputed, so the first and latest valid observations can differ from the first and latest sessions. The longitudinal calculation can include interrupted and abandoned sessions. Differences in completion status or measurement coverage can change the observations contributing to a comparison.

The current history projection has no task-language or passage field. Ingestion can accept an optional `document_id`, but the history projection does not use it for matching. Sessions in the same partition can therefore come from different languages or passages. The recorded support mode also does not establish the exact accommodations a learner received. Treat historical comparisons as descriptive within the recorded context.

## F. Interpretation and research limitations

The score reflects the formula's response to completion status and timing. A pause can reflect an accessibility break, a reading strategy or a technical interruption. Timing differences can affect both the active-time and pause components. The heuristic cannot establish attention, concentration, motivation, reading ability, dyslexia severity, clinical outcomes or causal improvement. The weights and pause curve do not supply educational cutoffs. Learner self-reports should remain separate evidence about the child's reported experience.

## G. Future validation requirements

To evaluate Fixed Support versus Adaptive Personalized Support, agree with the supervisor and reading specialist on the research question, a separately justified outcome and whether the heuristic is an exploratory measure. Agree with Component 3 on event definitions, clock boundaries, completed and interrupted session handling, and when zero may be recorded. Verify measurement consistency with fictional fixtures before collecting learner evidence.

An approved study should use comparable tasks by language, difficulty and passage characteristics, document the support assigned and actually delivered, and preserve agreed accessibility accommodations. Plan how to address task order, practice and carryover effects and repeated sessions within learners. Predefine how incomplete sessions and missing timing will be reported by condition, and assess how the formula responds to those choices. Keep independently justified outcomes separate from changes in the heuristic. Obtain the required ethics, consent and assent approvals before collecting new child data.

## H. Source code and test references

- [Analytics formula, weights and hesitation helper](../apps/backend/app/modules/learner_modelling/analytics.py)
- [Ingestion schema](../apps/backend/app/modules/learner_modelling/schemas.py) and [score persistence](../apps/backend/app/modules/learner_modelling/service.py)
- [Historical observation mapping](../apps/backend/app/modules/learner_modelling/historical.py), [repository projection](../apps/backend/app/modules/learner_modelling/repository.py) and [longitudinal comparisons](../apps/backend/app/modules/learner_modelling/longitudinal.py)
- [Mobile hesitation display units](../apps/mobile/src/features/learnerModelling/preview/syntheticData.ts) and [chart explanation](../apps/mobile/src/features/learnerModelling/components/MetricChart.tsx)
- [Analytics tests](../apps/backend/tests/unit/test_learner_analytics.py), [historical mapping tests](../apps/backend/tests/unit/test_learner_historical_retrieval.py) and [longitudinal tests](../apps/backend/tests/unit/test_learner_longitudinal.py)
- [Component 3 finalized-session handoff](component-4-backend-api-contracts.md#component-3-finalized-session-handoff), [integration handoff](component-4-integration-handoff.md) and [feedback contract draft](component-4-post-session-feedback-contract.md)
