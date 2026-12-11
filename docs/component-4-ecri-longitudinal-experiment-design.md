# Component 4 ECRI longitudinal experiment design

**Research-only data preparation. Step 7.10 runs no model fitting or evaluation.**

## Question and source

Can baseline Stanford Total Reading score predict the later released Stanford
Total Reading score for a first-grade learner in a held-out ECRI school?
This retrospective regression benchmark uses the public ECRI release.
The archive was verified against the authors' published ZIP. Its SHA-256 is
`485a2d2954bc4bbc210b5e1ae391de2a47eb69c2906f33702088e6faffad358d`.
The authors publish the data under **CC BY-NC-SA 4.0**. Keep the archive and raw
records outside the repository. [ECRI variable definitions](https://ecri-data.github.io/) ·
[Dataset release](https://github.com/ecri-data/ECRI-Dataset) ·
[Release license](https://github.com/ecri-data/ECRI-Dataset/blob/main/LICENSE)

| Role | Released field | Rule |
| --- | --- | --- |
| Sole predictor | `SAtoS` at `Time=1.0` | Observed baseline score in its released units. |
| Outcome | `SAtoS` at `Time=2.0` | Observed later score in its released units. |
| Linkage and grouping | `StuID`, `SchlID` | Link assessments by learner and partition by school. Exclude both IDs from examples returned for fitting. |
| Coverage audit | `Tx`, `Wave` | Count eligible learners by assigned control/intervention arm and recruitment wave. Exclude both from examples returned for fitting. |

Read only `data/ECRIRawData.csv` in memory and validate the required member's
ZIP checksum as it is read. Ignore the processed and school-metadata members.
The CSV stores explicit decimal numbers. Apply no implied decimal scaling,
cross-form conversion or rescaling. Blank score cells and absent visits count as
missing. Numeric zero remains observed. Duplicate learner-time pairs and
inconsistent learner-to-school mappings are errors.

The original efficacy study describes grade-normed total scaled scores and
different first-grade SAT10 forms: SESAT 2 in fall and Primary 1 in spring,
with different subtest content. The release provides ordered time codes rather
than visit dates or a per-record form, norm or equating crosswalk. Use the exact
released codes and predict the later score directly. The cross-form
interpretation of subtracting the two scores as reading growth remains unresolved.
[Original study assessment methods, p. 10 of PDF](https://www.azed.gov/sites/default/files/2025/11/ECRI%20Paper_%20Fien_Examination%20of%20Efficacy%20on%20Early%20Reading%20Outcomes.pdf#page=10)

## Frozen membership and coverage

1. Canonicalize each school ID to an integer and rank the distinct raw-file
   schools by SHA-256 of the byte prefix `ecri-satos-holdout-v1:` followed by
   the ASCII decimal school ID. Break hash ties by numeric ID.
2. Assign the first ceiling of one fifth of the ranked schools to the
   outer holdout. Rank the remaining schools with prefix `ecri-satos-cv-v1:`
   and assign their zero-based ranks modulo five to the five validation folds.
   Prefixes are the fixed split seeds. All school membership is set before
   filtering pairs. No scores, eligibility flags, arms or waves determine membership.
3. A later cross-validation run would validate on one fold and fit on the
   other four outer-training folds. Fit any preprocessing within the fit
   partition. Keep the outer holdout out of model selection and preprocessing.
4. Check eligible learners, eligible schools and both arm and wave margins in
   each partition. A false `coverage_complete` flag identifies an absent arm
   or wave among eligible learners. The flag does not establish statistical
   adequacy or balance. Report any coverage problem without reranking schools.

The verified raw file has 27,664 rows, 6,916 learners and 44 schools. There are
5,718 observed pairs across all 44 schools and 1,198 excluded learners.
Missing baseline covers 753 learners, missing follow-up covers 812, and
367 are in both counts. Assessment coverage and study selection limit who the
eventual result describes.

| Partition | Schools | Eligible learners |
| --- | ---: | ---: |
| Outer training | 35 | 4,460 |
| Outer holdout | 9 | 1,258 |
| Training validation fold 1 | 7 | 1,000 |
| Training validation fold 2 | 7 | 827 |
| Training validation fold 3 | 7 | 855 |
| Training validation fold 4 | 7 | 849 |
| Training validation fold 5 | 7 | 929 |

Both arms and both waves are represented among eligible learners in every
partition. The CLI reports coverage counts only.

## Leakage and interpretation

Only the baseline `SAtoS` value is allowed into the initial predictor vector.
Any additional baseline assessments require a separately prespecified
experiment. Exclude `Tier`, `Tx`, outcomes derived from score gains,
post-baseline assessments, dosage, fidelity, demographics, teacher and school
attributes, and identifiers. Use the raw later score directly as the outcome.
The historical tiers describe ECRI screening assignments. This benchmark
provides no independent labels for ReadBuddy adaptive support.

ECRI represents US first-grade study participants. ReadBuddy targets a different
age range and collects different evidence. A school-disjoint split reduces
overlap within this release. Prospective validity, adaptive-support efficacy
and causal intervention conclusions require separate evidence.

## Reproduce the aggregate audit

From the repository root, use an existing Python environment and the external
archive. The preparer and tests use only the Python standard library.

```powershell
python -B -m unittest discover -s research/ecri/tests -v
python -B -m research.ecri.data_prep "C:\Users\Test\Downloads\ECRI.zip"
```

[Preparation code](../research/ecri/data_prep.py) ·
[Synthetic tests](../research/ecri/tests/test_data_prep.py) ·
[Research workspace rules](../research/README.md)
