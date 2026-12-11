# Component 4 ECRI training-only cross-validation results

**Step 7.12 fitted two retrospective reading-score forecasts. The outer holdout remains unevaluated.**

## Dataset and fitting protocol

The run used `data/ECRIRawData.csv` from the external public ECRI archive,
SHA-256 `485a2d2954bc4bbc210b5e1ae391de2a47eb69c2906f33702088e6faffad358d`.
The preparation code and frozen school assignments came from
`3a358e796e1c365baa69c74437a565a0eeaa5918`. Training used the **4,460**
eligible learners and **35** schools in the outer-training partition.
Each validation fold contained seven schools. Its corresponding fit used the
other 28. The sole predictor was observed baseline `SAtoS` at `Time=1.0`.
The outcome was observed later `SAtoS` at `Time=2.0`. The fit used the
released scores directly, without imputation or scaling.
[Frozen design](component-4-ecri-longitudinal-experiment-design.md#frozen-membership-and-coverage) ·
[Committed preparer](../research/ecri/data_prep.py)

1. **Mean baseline:** predict the mean outcome of the four fitting folds.
2. **OLS with intercept:** compute slope from centered sums and intercept
   from the fitting-fold means. A constant predictor makes the slope
   undefined and causes the runner to stop.

Each model predicted a learner only from a fold that excluded that learner's
school. Pooled MAE averages the absolute out-of-fold errors over all 4,460
cases. Pooled RMSE takes the square root of their mean squared error.
The fold means alone receive no equal weighting.

The unchanged preparer reads the full archive in memory to construct the
frozen partitions and count eligible records. The training runner reads only
its training folds and training-fold coverage. The reserved 1,258 learners
in nine schools supplied no score distributions, predictions, metrics,
preprocessing, tuning or model choices. The release's split membership stays
fixed.

## Observed cross-validation results

Errors are in released SAT10 Total Reading score points.

| Validation fold | Fit learners | Validation learners | Mean MAE | Mean RMSE | OLS MAE | OLS RMSE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 3,460 | 1,000 | 34.65 | 44.62 | 22.45 | 28.88 |
| 2 | 3,633 | 827 | 33.03 | 42.75 | 21.59 | 27.62 |
| 3 | 3,605 | 855 | 36.73 | 46.51 | 24.23 | 31.22 |
| 4 | 3,611 | 849 | 33.51 | 43.23 | 22.04 | 28.05 |
| 5 | 3,531 | 929 | 33.95 | 43.23 | 23.12 | 29.60 |
| **Pooled out of fold** | — | **4,460** | **34.38** | **44.10** | **22.70** | **29.11** |

OLS reduced pooled MAE by **11.69 points (33.99%)** and pooled RMSE by
**14.99 points (33.98%)** relative to the mean baseline. Both errors were
lower in all five validation folds.

The final OLS fit used all 4,460 outer-training learners. Its intercept was
**278.67577446** and its baseline-`SAtoS` coefficient was **0.56732802**.
Only these aggregate parameters and the CV results were reported. The runner
writes no fitted model file, student records or individual predictions.

## Interpretation and limitations

- The outcome is a later released reading score. The original study used
  different fall and spring SAT10 forms and subtests, so interpreting a
  score difference as reading growth requires further evidence. The slope
  describes a fitted association and supplies no causal estimate.
- The benchmark includes learners with both baseline and follow-up scores.
  Assessment availability and the study's selection process can limit how
  well these results describe learners with missing assessments.
- ECRI enrolled US first-graders. ReadBuddy targets ages 9–12. Performance
  across held-out schools within the training partition is retrospective
  evidence. Clinical validity, deployment performance and adaptive-support
  effectiveness require independent evidence.

## Reproduce the training-only run

From the repository root, use an existing Python environment. The verified
run used Python 3.13.16 and standard-library fitting.

```powershell
python -B -m unittest discover -s research/ecri/tests -v
python -B -m research.ecri.train "C:\Users\Test\Downloads\ECRI.zip"
```

[Training runner](../research/ecri/train.py) ·
[Synthetic training tests](../research/ecri/tests/test_train.py) ·
[Assessment form notes](component-4-ecri-longitudinal-experiment-design.md#question-and-source)
