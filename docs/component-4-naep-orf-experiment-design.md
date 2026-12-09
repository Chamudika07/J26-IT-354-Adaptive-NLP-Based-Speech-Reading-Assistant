# Component 4 NAEP ORF experiment design

**Research preparation only. The experiment estimates released passage fluency scores retrospectively. Model fitting and evaluation are outside Step 5.6.**

This external experiment concerns the 2018 NAEP Grade 4 Oral Reading Fluency assessment. It provides no evidence for adaptive support needs, dyslexia diagnosis, or Fixed-versus-Adaptive effectiveness. Any future held-out error will describe prediction within this public release. Prospective performance, causal effects, national generalization, and clinical performance require separate evidence.

## Source and integrity

Use the external `y49orfp.zip` for the NCES 2018 Grade 4 ORF public-use release, product NCES 2022-084. The reference archive was compared byte-for-byte with the NCES download during the suitability audit. Check the local SHA-256 with `Get-FileHash -Algorithm SHA256 -LiteralPath <local ZIP path>` before running. The reference digest is `0736144699d142a7b007c438486777797cb0cdfb7eeb33655aa26eecb66707c1`. Use the publisher's Data Companion sections 4–5 and Appendix B for scoring, imputation, weighting, and coverage. [NCES data product](https://nces.ed.gov/nationsreportcard/studies/orf/data_product.aspx)

Pass the ZIP path explicitly. The validator opens the archive read-only and checks that the expected SAS layout, Stata dictionary, and data member each appear once. It cross-checks the required byte positions and SAS scaling against its allowlist, then reads `Y49ORFP/Data/OF49NT1ATP.dat` in memory. ZIP reads check the CRC of each consumed member. The validator does not run bundled scripts or extract members. The checksum check identifies the official release independently of the layout checks. [Preparation code](../research/naep_orf/data_prep.py)

```powershell
python -B -m research.naep_orf.data_prep 'C:\path\to\y49orfp.zip'
```

Keep student records and any later research artifacts outside Git. The command prints aggregate counts. It does not export case identifiers, splits, or examples. The public-use file is for statistical research. Avoid reidentification or linkage to identifiable learner data. A restricted-use file requires separate NCES approval. [NCES data access](https://nces.ed.gov/nationsreportcard/studies/orf/data_product.aspx) · [Repository research rules](../research/README.md)

## Fixed-width fields and eligibility

Each record is 746 bytes, excluding the line ending. Positions are one-based and inclusive. Numeric fields use ASCII digits with space padding. Divide the three reading-rate fields by 10,000 to apply the four implied decimal places.

| Field | Positions | Purpose |
| --- | --- | --- |
| `CASEID` | 1–4 | Required unique identifier for validation and split assignment only. Strip spaces and left-pad with zeroes to four ASCII digits. |
| `WLISTCPM` | 698–706 | Predictor. Correct real words per minute on the 24-word list. |
| `PLISTCPM` | 707–715 | Predictor. Correct pseudowords per minute on the 18-item list. |
| `PWCPM` | 734–742 | Target. Released average of passage correct words per minute. Correct WPM and attempted WPM use different numerators. |

An example is eligible when both predictors and the target are present. Blank fields remain unavailable. A reported zero is a numeric reading rate. Reject a missing, malformed, or duplicate case ID, an invalid record width, and malformed, nonfinite, or negative numeric fields. A row with more than one blank predictor counts once in the missing-predictor total. A row with both a missing predictor and a missing target appears in both missing-field totals and counts once as ineligible.

Keep the two predictor columns in the order shown above. `CASEID` is discarded from the prepared examples. Exclude same-passage `PACC` and `PRATE`, expression `PEXP`, `ORIGWT` and `SRWT1`–`SRWT62`, `RRPCM1`–`RRPCM20`, `ORFRC1`–`ORFRC20`, and demographic or disability fields. Raw ranges observed in the official release provide audit context and are not eligibility thresholds. [NAEP scoring](https://nces.ed.gov/nationsreportcard/studies/orf/scoring.aspx)

## Identity split and validation folds

1. Verify the full identity set. Rank it by SHA-256 of the ASCII prefix `naep-orf55-holdout-v1:` followed by the canonical ID. Break any hash tie by canonical ID. The first `floor(n / 5)` identities form the holdout and the rest form training.
2. Rank training identities independently with `naep-orf55-cv-v1:` and assign them round-robin to five folds, starting at fold index 0. The CLI lists fold counts in index order. For each later validation run, fit on four folds and assess on the fifth.
3. Apply the eligibility rule after the assignments are fixed. Do not move cases to refill a fold or the holdout. Keep the same partition under file reordering or changes to feature and target values for a fixed identity set. Report eligible train, test and fold counts and overall ineligibility.

The complete verified release has 1,800 eligible cases. Its expected counts are 1,440 training and 360 holdout, with 288 cases per training fold. Tests generate fictional fixed-width records and ZIPs in memory. [Synthetic tests](../research/naep_orf/tests/test_data_prep.py)

```powershell
python -B -m unittest discover -s research/naep_orf/tests -v
```

### Run training-only CV

The experiment requires NumPy. The verified runtime is Python 3.12.16 with NumPy 2.3.5. The backend virtual environment does not include NumPy. This step uses an existing interpreter without installing or upgrading packages. Keep the external ZIP outside the Git repository.

Run these commands from the repository root. `PATH_TO_EXISTING_NUMPY_ENABLED_PYTHON` is a placeholder for an executable path on your machine.

```powershell
# Set these to the existing NumPy-enabled Python and external archive.
$ResearchPython = "PATH_TO_EXISTING_NUMPY_ENABLED_PYTHON"
$NaepZip = "C:\Users\Test\Downloads\y49orfp.zip"

& $ResearchPython -B -m unittest discover -s research/naep_orf/tests -v
& $ResearchPython -B -m research.naep_orf.experiment $NaepZip
```

Cross-validation uses only the 1,440-case outer-training partition. Each of the five validation folds contains 288 cases. The 360-case outer holdout remains unevaluated. The experiment command reports aggregate metrics only. This retrospective NAEP fluency experiment is separate from adaptive-support classification.

## Leakage and claims

- **Same-passage evidence.** Passage accuracy and rate share the measurements used to compute passage correct WPM. Neither enters the model feature matrix. The task uses only the list scores, which were administered before passage reading in the study protocol. [NCES study design](https://nces.ed.gov/nationsreportcard/studies/orf/design.aspx)
- **Imputation precedes any split.** NCES imputed missing oral-reading measures using other available reading measures, selected demographics, and two feedback answers. The single completed public release has no case-level imputation flags for the selected fields. The two list scores and target can depend on one another through imputation. A holdout of released rows cannot isolate performance on independently observed outcomes. [NCES study, Appendix A](https://nces.ed.gov/nationsreportcard/subject/studies/orf/2021025_orf_study.pdf#page=58)
- **Schools and weights.** The public layout cannot provide school-disjoint validation. Use `ORIGWT` and the 62 replicate weights only for a separately designed survey analysis. Ordinary holdout errors do not provide nationally representative uncertainty for the complex sample. [NCES public-use coverage](https://nces.ed.gov/nationsreportcard/studies/orf/data_product.aspx) · [NCES weighting methods](https://nces.ed.gov/nationsreportcard/tdw/weighting/)
- **Later modeling.** Obtain approval for a retrospective released-file comparison before fitting. The proposed baseline is the fold-training mean. The first candidate is ordinary least squares with the two fixed predictors and an intercept. Start with raw decoded rates and fit any future preprocessing only on training-fold predictors. Freeze the analysis before inspecting holdout MAE and RMSE in correct WPM. No model, predictions, or performance scores are produced by this utility.
