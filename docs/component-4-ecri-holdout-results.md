# Component 4 ECRI frozen holdout results

**Step 7.14 evaluated the reserved schools once, after the predictor, models
and split were frozen.**

## Source and frozen protocol

The evaluation used `data/ECRIRawData.csv` from the external public ECRI ZIP,
SHA-256 `485a2d2954bc4bbc210b5e1ae391de2a47eb69c2906f33702088e6faffad358d`.
It reused the school assignments frozen at commit
`3a358e796e1c365baa69c74437a565a0eeaa5918` and the training implementations
committed at `e6aa5a2efa4c77c9291e98d6872cd9cabc574378`.
[Source and split design](component-4-ecri-longitudinal-experiment-design.md) ·
[Committed training CV](component-4-ecri-training-cv-results.md)

| Partition | Eligible learners | Schools |
| --- | ---: | ---: |
| Outer training | 4,460 | 35 |
| Outer holdout | 1,258 | 9 |

The evaluator verified zero learner overlap and zero school overlap using the
committed parser and school assignments. Each learner needed an observed
baseline `SAtoS` at `Time=1.0` and an observed outcome `SAtoS` at `Time=2.0`.
Baseline `SAtoS` was the only predictor. IDs served the membership audit
and stayed outside the model inputs.

The outcome-mean baseline and OLS with intercept were fixed before holdout
scoring. Both were fitted on the same 4,460 outer-training learners. The OLS
intercept **278.67577446** and slope **0.56732802** reproduced the final
training-only fit before the evaluator predicted any holdout case. Both
models then scored the same 1,258 holdout cases. No feature, split or model
decision changed after scoring.

## Training CV and one-time holdout results

MAE and RMSE are in released SAT10 Total Reading score points. Training CV
values are the previous pooled results from five school-grouped validation
folds within the outer-training partition.

| Evaluation | Model | MAE | RMSE |
| --- | --- | ---: | ---: |
| Training-only CV | Training-fold mean | 34.38 | 44.10 |
| Training-only CV | OLS with intercept | 22.70 | 29.11 |
| Outer holdout | Outer-training mean | 38.06 | 48.09 |
| Outer holdout | OLS with intercept | 22.61 | 28.80 |

| Holdout error reduction versus the mean baseline | Absolute points | Relative reduction |
| --- | ---: | ---: |
| MAE | 15.44 | 40.58% |
| RMSE | 19.29 | 40.11% |

The reductions use the unrounded errors. The evaluator reported counts,
aggregate errors and fitted OLS coefficients. It exported no records,
identifiers, individual predictions or fitted model files.

## Interpretation

- The benchmark covers US first-graders in ECRI. ReadBuddy targets ages 9–12.
  The school-disjoint result is retrospective evidence on this release.
  Prospective validity and adaptation effectiveness require separate studies.
- The evaluation includes only learners with both observed scores. Missing
  assessments and the original study's selection process limit coverage.
- Fall SESAT 2 and spring Primary 1 used different SAT10 forms and subtests.
  Forecast errors describe later released scores. They support no inference
  about reading growth, intervention effects, or clinical diagnosis.
- No independent Low/Medium/High support judgments entered the experiment.
  The results leave the validity of ReadBuddy's adaptive-support classifier
  unestablished.

[Assessment-form notes](component-4-ecri-longitudinal-experiment-design.md#question-and-source) ·
[Frozen evaluator](../research/ecri/evaluate.py) ·
[Synthetic tests](../research/ecri/tests/test_evaluate.py)
