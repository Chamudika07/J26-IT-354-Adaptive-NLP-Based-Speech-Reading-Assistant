# Component 4 NAEP oral reading fluency experiment results and limitations

Project J26-IT-354. Step 5.11 records the completed retrospective experiment. All model metrics below come from the previously reported runs. Preparing this summary involved no new fitting, scoring, or holdout evaluation.

## A. Research objective

The experiment tested whether two word-list fluency measures could estimate released passage correct words per minute (`PWCPM`). The inputs were real-word list correct words per minute (`WLISTCPM`) and pseudoword list correct words per minute (`PLISTCPM`). This is an external, retrospective benchmark for fluency prediction within the NAEP release. ReadBuddy's adaptive-support recommendations address a separate question about support decisions. [NAEP task and scoring definitions](https://nces.ed.gov/nationsreportcard/studies/orf/scoring.aspx)

## B. Dataset and provenance

The source was the U.S. National Center for Education Statistics (NCES) 2018 NAEP Grade 4 Oral Reading Fluency public-use release, product NCES 2022-084. The audited archive contained **1,800 records and 116 variables**. The original external `y49orfp.zip` was previously matched byte-for-byte to the publisher's download. Its SHA-256 is `0736144699d142a7b007c438486777797cb0cdfb7eeb33655aa26eecb66707c1`. The archive remains outside the repository. No raw NAEP records were committed. [NCES public-use data product](https://nces.ed.gov/nationsreportcard/studies/orf/data_product.aspx) · [Archive verification procedure](component-4-naep-orf-experiment-design.md#source-and-integrity)

## C. Data preparation

The parser checked the bundled SAS and Stata layouts, read the fixed-width data member in memory, and verified the 746-byte record layout. It decoded the three rate fields with four implied decimal places. Byte ranges are one-based and inclusive. [Committed parser](../research/naep_orf/data_prep.py) · [Field definitions and eligibility](component-4-naep-orf-experiment-design.md#fixed-width-fields-and-eligibility)

| Field | Bytes | Role |
| --- | --- | --- |
| `CASEID` | 1–4 | Required unique case identifier for validation and split assignment only. |
| `WLISTCPM` | 698–706 | Predictor. Correct real words per minute. |
| `PLISTCPM` | 707–715 | Predictor. Correct pseudowords per minute. |
| `PWCPM` | 734–742 | Target. Released average passage correct words per minute. |

Split assignment preceded eligibility filtering. A case required both predictors and the target. Blank values were unavailable, while recorded zeros were preserved. Invalid numeric fields and missing or duplicate case identifiers were rejected. The prior audit found all 1,800 cases eligible after applying these rules to the released file. The predictor allowlist excludes identifiers, sensitive and disability attributes, survey and replicate weights, reading achievement plausible values and their derived categories, and same-passage measures such as `PACC` and `PRATE`.

## D. Experimental procedure

1. The frozen split ranked canonical four-digit case identifiers by SHA-256 using the prespecified holdout prefix. The first 20% formed the **360-case outer holdout** and the remaining **1,440 cases** formed the outer-training partition. A separate prefix and round-robin assignment created five training-only validation folds. Eligibility rules did not reassign cases.
2. Training-only cross-validation (CV) fit both models on **1,152 cases** per fold and evaluated on the remaining **288 cases**. Every outer-training case contributed one out-of-fold error. The baseline predicted the mean target of the four fit folds. Ordinary least squares (OLS) fit an intercept and the two allowlisted predictors, using the decoded values directly.
3. After the procedure was fixed, both models were fit on all 1,440 outer-training cases and scored on the same 360 holdout cases in a single evaluation. Fit inputs came from the outer-training partition. Holdout targets entered final scoring after predictions were formed. The holdout informed no feature selection, model selection, or tuning. [Frozen split](component-4-naep-orf-experiment-design.md#identity-split-and-validation-folds) · [CV runner](../research/naep_orf/experiment.py) · [Holdout runner](../research/naep_orf/holdout.py)

## E. Previously reported training-only CV results

The table records the pooled out-of-fold results reported in Step 5.7 and retained as the frozen CV reference in Step 5.8. Mean absolute error (MAE) averages absolute prediction errors. Root mean squared error (RMSE) takes the square root of the mean squared prediction error. Both are in **correct words per minute (WCPM)**. Pooling used all 1,440 out-of-fold errors. [CV metric calculation](../research/naep_orf/experiment.py) · [Frozen CV reference](../research/naep_orf/holdout.py)

| Model | Pooled CV MAE | Pooled CV RMSE |
| --- | ---: | ---: |
| Training-target mean baseline | 28.87 | 35.66 |
| OLS with intercept | 18.44 | 23.38 |

## F. Previously reported one-time frozen holdout results

Step 5.9 evaluated the outer holdout once. Step 5.10 reviewed the recorded result without rerunning the evaluation. This summary uses those previously reported aggregates. The signed changes below are holdout minus CV for the same model, using the reported two-decimal metrics. Negative values indicate lower error on the holdout.

| Model | Holdout MAE | Holdout RMSE | MAE change from CV | RMSE change from CV |
| --- | ---: | ---: | ---: | ---: |
| Training-target mean baseline | 27.56 | 34.04 | -1.31 | -1.62 |
| OLS with intercept | 19.85 | 25.67 | +1.41 | +2.29 |

Absolute reduction is baseline error minus OLS error within the same assessment. Relative reduction divides that difference by the corresponding baseline error and multiplies by 100. Both calculations use the published rounded metrics. Absolute differences are in WCPM.

| Assessment | Absolute MAE reduction | Relative MAE reduction | Absolute RMSE reduction | Relative RMSE reduction |
| --- | ---: | ---: | ---: | ---: |
| Training-only CV | 10.43 | 36.13% | 12.28 | 34.44% |
| Frozen outer holdout | 7.71 | 27.98% | 8.37 | 24.59% |

## G. Interpretation

OLS had lower MAE and RMSE than the constant baseline on the frozen holdout. Its absolute advantage was smaller on the holdout than in training-only CV. The two assessments used different scored cases and different fit sizes, so the differences describe those assessments. They do not quantify statistical significance, confidence intervals, or prospective performance. These errors concern prediction of released WCPM values and supply no clinical or causal effectiveness evidence.

## H. Research limitations

- **Imputation preceded the split.** NCES imputed missing oral reading measures using other measured reading variables, demographic information, and feedback items. The released predictors and target may share information through that process. The public file has no case-level imputation flags for the selected fields, so an observed-only sensitivity analysis was unavailable. Holding out case identities cannot undo a dependency introduced before the split. [NCES study, Appendix A](https://nces.ed.gov/nationsreportcard/subject/studies/orf/2021025_orf_study.pdf#page=58)
- **School grouping and survey uncertainty.** The identity split did not verify that schools were disjoint across partitions. Reported errors were unweighted, and the experiment did not estimate survey-representative uncertainty using the sampling or replicate weights. [Public-use coverage](https://nces.ed.gov/nationsreportcard/studies/orf/data_product.aspx) · [NAEP weighting methods](https://nces.ed.gov/nationsreportcard/tdw/weighting/)
- **Population and task scope.** The source covers U.S. public-school fourth-graders performing NAEP assessment tasks. It does not establish performance across ReadBuddy's full intended learner population, languages, curricula, or repeated application interactions.
- **Support, diagnosis and intervention evidence.** The release supplies no independently justified adaptive-support targets, dyslexia diagnosis labels, or Fixed-versus-Adaptive assignment and delivered-support evidence. It cannot validate a support policy, diagnostic decision, or intervention effect. [Applied-support evaluation requirements](component-4-cross-component-approval-checklist.md#g-research-evaluation-readiness)

## I. Reproducibility and result lineage

The verified prior runtime was **Python 3.12.16 with NumPy 2.3.5**. Use the existing [training-only CV instructions](component-4-naep-orf-experiment-design.md#run-training-only-cv) for the environment and external archive setup. The holdout runner is linked for method review and audit. No holdout command was run to prepare this summary. No model artifacts, raw records, or case-level predictions were exported by the prior experiment runs.

| Component | Committed reference | Synthetic coverage |
| --- | --- | --- |
| [Parser and split](../research/naep_orf/data_prep.py) | `54b4201661545212ea61b7305477eef14735105e` | [Layout, eligibility, and split tests](../research/naep_orf/tests/test_data_prep.py) |
| [Training-only CV](../research/naep_orf/experiment.py) | `27bbc0fcf7da8b081b762108e37f312824bb5ba7` | [Fold isolation and metrics tests](../research/naep_orf/tests/test_experiment.py) |
| [Frozen outer holdout](../research/naep_orf/holdout.py) | `c6f66b739ca880858a255930b6dea35ace9102b1` | [Fit, scoring, and output isolation tests](../research/naep_orf/tests/test_holdout.py) |

## J. ReadBuddy research boundary and next work

Component 4 generates deterministic advisory recommendations from learner evidence and configured rules. The NAEP OLS experiment estimates a released fluency score in an external assessment. Its output does not enter ReadBuddy's recommendation path, and the model has no automatic deployment into the learner application. A future adaptive-support ML study would require independently justified support targets and relevant learner-interaction evidence, with the study population, governance, and validation procedure defined in advance. [Component 4 advisory recommendation implementation](../apps/backend/app/modules/learner_modelling/adaptation.py) · [Component 4 evaluation protocol](component-4-fixed-vs-adaptive-evaluation-protocol.md)
