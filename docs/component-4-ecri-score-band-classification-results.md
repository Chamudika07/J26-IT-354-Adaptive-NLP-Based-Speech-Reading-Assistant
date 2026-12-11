# Component 4 ECRI score-band classification results

**Research-only internal cross-validation on observed ECRI reading scores.**

## Dataset and fixed protocol

The source was `data/ECRIRawData.csv` in the external ECRI archive with SHA-256
`485a2d2954bc4bbc210b5e1ae391de2a47eb69c2906f33702088e6faffad358d`.
The experiment reused the 35 outer-training schools and five school folds
from the committed regression preparation. The **4,460 eligible learners**
had observed `SAtoS` at both `Time=1.0` and `Time=2.0`. Each fit used four
folds representing 28 schools and validated on the other seven. School and
learner IDs were used for grouping and separation checks only.
[Committed preparation and split](component-4-ecri-longitudinal-experiment-design.md#frozen-membership-and-coverage)

The sole predictor was baseline `SAtoS` at `Time=1.0`. For each fold, sort
only the fitting learners' `Time=2.0` scores and choose the values at one-based
ranks `ceil(n/3)` and `ceil(2n/3)`. Given cut points `a` and `b`, assign
LOWER for `y <= a`, MIDDLE for `a < y <= b`, and UPPER for `y > b`.
Identical values stay together even when a tie produces unequal bands. Use
the same fitting-derived cut points on the validation outcomes.

The majority baseline predicts the most frequent fitting category, breaking
ties in LOWER, MIDDLE, UPPER order. The scikit-learn Decision Tree used
`criterion="gini"`, `max_depth=3`, `min_samples_leaf=50`, and
`random_state=42`. These parameters were fixed before fitting. There was no
feature selection, tuning, or final fit across the five folds. The isolated
environment ran Python 3.13.16 and scikit-learn 1.10.0.

The original nine-school holdout was used for the earlier regression study.
This classifier obtains school IDs from the archive roster to reproduce the
frozen split and discards reserved-school rows before assessment parsing.
Its fitting, cut-point calculation, predictions, and scoring use only the
35 outer-training schools. An untouched confirmatory classification
holdout would require independent data.
[Prior ECRI holdout use](component-4-ecri-holdout-results.md)

## Fold coverage and results

All counts are in LOWER, MIDDLE, UPPER order. All three classes appeared in
every fitting and validation partition.

| Fold | Cut points | Fitting counts | Validation counts | Majority band | Tree depth / leaves |
| --- | --- | --- | --- | --- | --- |
| 1 | 550 / 585 | 1182 / 1153 / 1125 | 333 / 334 / 333 | LOWER | 3 / 8 |
| 2 | 550 / 588 | 1218 / 1343 / 1072 | 297 / 315 / 215 | MIDDLE | 3 / 8 |
| 3 | 552 / 585 | 1263 / 1166 / 1176 | 336 / 237 / 282 | LOWER | 3 / 8 |
| 4 | 550 / 585 | 1235 / 1189 / 1187 | 280 / 298 / 271 | LOWER | 3 / 8 |
| 5 | 550 / 585 | 1224 / 1178 / 1129 | 291 / 309 / 329 | LOWER | 3 / 8 |

| Fold | Majority macro-F1 | Majority balanced accuracy | Tree macro-F1 | Tree balanced accuracy |
| --- | ---: | ---: | ---: | ---: |
| 1 | 0.167 | 0.333 | 0.645 | 0.654 |
| 2 | 0.184 | 0.333 | 0.634 | 0.635 |
| 3 | 0.188 | 0.333 | 0.641 | 0.640 |
| 4 | 0.165 | 0.333 | 0.652 | 0.646 |
| 5 | 0.159 | 0.333 | 0.616 | 0.628 |
| **Pooled out of fold** | **0.250** | **0.339** | **0.640** | **0.642** |

Per-class cells show precision / recall / F1. Precision and F1 are zero
when a model never predicts a class.

| Fold | Model | LOWER | MIDDLE | UPPER |
| --- | --- | --- | --- | --- |
| 1 | Majority | 0.333 / 1.000 / 0.500 | 0.000 / 0.000 / 0.000 | 0.000 / 0.000 / 0.000 |
| 1 | Tree | 0.683 / 0.835 / 0.751 | 0.520 / 0.419 / 0.464 | 0.728 / 0.709 / 0.718 |
| 2 | Majority | 0.000 / 0.000 / 0.000 | 0.381 / 1.000 / 0.552 | 0.000 / 0.000 / 0.000 |
| 2 | Tree | 0.758 / 0.643 / 0.696 | 0.521 / 0.559 / 0.539 | 0.637 / 0.702 / 0.668 |
| 3 | Majority | 0.393 / 1.000 / 0.564 | 0.000 / 0.000 / 0.000 | 0.000 / 0.000 / 0.000 |
| 3 | Tree | 0.790 / 0.750 / 0.769 | 0.442 / 0.468 / 0.455 | 0.695 / 0.702 / 0.698 |
| 4 | Majority | 0.330 / 1.000 / 0.496 | 0.000 / 0.000 / 0.000 | 0.000 / 0.000 / 0.000 |
| 4 | Tree | 0.738 / 0.725 / 0.732 | 0.510 / 0.591 / 0.547 | 0.738 / 0.624 / 0.676 |
| 5 | Majority | 0.313 / 1.000 / 0.477 | 0.000 / 0.000 / 0.000 | 0.000 / 0.000 / 0.000 |
| 5 | Tree | 0.688 / 0.794 / 0.737 | 0.463 / 0.369 / 0.411 | 0.683 / 0.720 / 0.701 |

| Pooled band | Majority precision / recall / F1 | Tree precision / recall / F1 |
| --- | --- | --- |
| LOWER | 0.341 / 0.807 / 0.480 | 0.727 / 0.751 / 0.739 |
| MIDDLE | 0.381 / 0.211 / 0.272 | 0.495 / 0.480 / 0.487 |
| UPPER | 0.000 / 0.000 / 0.000 | 0.697 / 0.693 / 0.695 |

## Confusion matrices

Rows are observed bands and columns are predicted bands, both in LOWER,
MIDDLE, UPPER order. Pooled metrics are computed from the summed
out-of-fold matrices. Balanced accuracy is mean class recall.

| Fold | Majority baseline | Decision Tree |
| --- | --- | --- |
| 1 | `[[333,0,0],[334,0,0],[333,0,0]]` | `[[278,49,6],[112,140,82],[17,80,236]]` |
| 2 | `[[0,297,0],[0,315,0],[0,215,0]]` | `[[191,104,2],[55,176,84],[6,58,151]]` |
| 3 | `[[336,0,0],[237,0,0],[282,0,0]]` | `[[252,68,16],[55,111,71],[12,72,198]]` |
| 4 | `[[280,0,0],[298,0,0],[271,0,0]]` | `[[203,76,1],[63,176,59],[9,93,169]]` |
| 5 | `[[291,0,0],[309,0,0],[329,0,0]]` | `[[231,54,6],[91,114,104],[14,78,237]]` |
| **Pooled** | `[[1240,297,0],[1178,315,0],[1215,215,0]]` | `[[1155,351,31],[376,717,400],[58,381,991]]` |

The tree improved macro-F1 and balanced accuracy in all five folds. MIDDLE
was the hardest band for the tree, with pooled recall of
**48.0%**. Each model emitted aggregate metrics only. No
individual predictions, raw datasets, or model files were exported.

## Interpretation

- These research-defined bands describe later SAT10 scores relative to the
  fitting fold. They are not published risk benchmarks or one globally
  fixed standard. No independently assessed support-need labels were
  available, and the results provide no evidence of ReadBuddy support-level
  classification validity.
- ECRI studied US first-graders. The results do not establish performance for
  ReadBuddy learners aged 9–12 or for prospective deployment.
- Of the 5,289 learners in the training-school roster, 829 lacked at least
  one required score. Findings describe complete cases in the study. Missing
  assessments and study selection limit generalizability.
- Fall SESAT 2 and spring Primary 1 use different SAT10 forms and subtests.
  This experiment forecasts a later released score band. The results do not
  establish reading growth, intervention effects, or clinical diagnoses.
  [Assessment-form notes](component-4-ecri-longitudinal-experiment-design.md#question-and-source)

[Classifier](../research/ecri/score_band_classifier.py) ·
[Synthetic checks](../research/ecri/tests/test_score_band_classifier.py)
