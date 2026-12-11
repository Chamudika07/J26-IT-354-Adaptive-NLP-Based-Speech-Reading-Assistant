"""Synthetic checks for the frozen ECRI holdout evaluation boundary."""

import csv
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from math import sqrt
from pathlib import Path
from statistics import fmean
from typing import cast
from unittest.mock import patch
from zipfile import ZipFile

from research.ecri import data_prep, evaluate, train

TRAINING = tuple(data_prep.Example((float(x),), 7.0 + 3 * x) for x in range(4))
HOLDOUT = (data_prep.Example((4.0,), 20.0), data_prep.Example((5.0,), 20.0))
TRAIN_GROUP = evaluate._Membership({1, 2, 3, 4}, {1, 2})
HOLDOUT_GROUP = evaluate._Membership({5, 6}, {3})


def synthetic_archive() -> bytes:
    csv_data = io.StringIO(newline="")
    writer = csv.writer(csv_data)
    writer.writerow(("StuID", "SchlID", "Time", "SAtoS", "Tx", "Wave"))
    for school in range(1, 11):
        for learner in (1, 2):
            score = school * 10 + learner
            writer.writerow((score, school, "1.0", score, "0:C", "Wave 1"))
            writer.writerow((score, school, "2.0", 7 + 3 * score, "0:C", "Wave 1"))
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr(data_prep.RAW_MEMBER, csv_data.getvalue())
    return buffer.getvalue()


class EcriEvaluateTest(unittest.TestCase):
    def test_mean_is_fitted_on_training_outcomes_only(self) -> None:
        with patch.object(evaluate, "fmean", wraps=fmean) as mean:
            report = evaluate._evaluate(TRAINING, HOLDOUT, TRAIN_GROUP, HOLDOUT_GROUP)
        mean.assert_called_once()
        self.assertEqual(report.mean_baseline, train.Metrics(8.5, 8.5))

    def test_ols_is_fitted_once_on_training_and_independent_of_holdout_targets(self) -> None:
        changed = tuple(data_prep.Example(item.predictors, 100.0) for item in HOLDOUT)
        with patch.object(train, "_fit_ols", wraps=train._fit_ols) as fit:
            report = evaluate._evaluate(TRAINING, changed, TRAIN_GROUP, HOLDOUT_GROUP)
        fit.assert_called_once_with(TRAINING)
        self.assertEqual(report.final_ols, train.LinearFit(7.0, 3.0))

    def test_exact_predictor_allowlist_for_fitting_and_scoring(self) -> None:
        self.assertEqual(data_prep.PREDICTORS, ("Time=1.0 SAtoS",))
        self.assertEqual(data_prep.TARGET, "Time=2.0 SAtoS")
        invalid = data_prep.Example(cast(tuple[float], (1.0, 2.0)), 20.0)
        for training, holdout in (
            ((invalid, *TRAINING[1:]), HOLDOUT),
            (TRAINING, (invalid, HOLDOUT[1])),
        ):
            with self.subTest(), self.assertRaisesRegex(ValueError, "exactly one baseline"):
                evaluate._evaluate(training, holdout, TRAIN_GROUP, HOLDOUT_GROUP)

    def test_frozen_assignments_have_no_school_or_learner_overlap(self) -> None:
        training, holdout = evaluate._audit_membership(synthetic_archive())
        self.assertTrue(training.schools.isdisjoint(holdout.schools))
        self.assertTrue(training.learners.isdisjoint(holdout.learners))
        self.assertEqual((len(training.learners), len(training.schools)), (16, 8))
        self.assertEqual((len(holdout.learners), len(holdout.schools)), (4, 2))

    def test_inconsistent_school_overlap_is_rejected_before_fitting(self) -> None:
        overlap = evaluate._Membership(HOLDOUT_GROUP.learners, {1})
        with (
            patch.object(train, "_fit_ols", side_effect=AssertionError("Fitting started.")),
            self.assertRaisesRegex(ValueError, "School overlap"),
        ):
            evaluate._evaluate(TRAINING, HOLDOUT, TRAIN_GROUP, overlap)

    def test_inconsistent_learner_overlap_is_rejected_before_fitting(self) -> None:
        overlap = evaluate._Membership({1, 6}, HOLDOUT_GROUP.schools)
        with (
            patch.object(train, "_fit_ols", side_effect=AssertionError("Fitting started.")),
            self.assertRaisesRegex(ValueError, "Learner overlap"),
        ):
            evaluate._evaluate(TRAINING, HOLDOUT, TRAIN_GROUP, overlap)

    def test_mae_and_rmse_use_the_same_holdout_outcomes(self) -> None:
        report = evaluate._evaluate(TRAINING, HOLDOUT, TRAIN_GROUP, HOLDOUT_GROUP)
        self.assertEqual(report.mean_baseline, train.Metrics(8.5, 8.5))
        self.assertEqual(report.ols, train.Metrics(1.5, sqrt(2.5)))
        self.assertEqual((report.learner_overlap, report.school_overlap), (0, 0))

    def test_absolute_and_relative_improvements_use_unrounded_errors(self) -> None:
        report = evaluate._evaluate(TRAINING, HOLDOUT, TRAIN_GROUP, HOLDOUT_GROUP)
        self.assertEqual(report.mae_improvement, train.Improvement(7.0, 7 / 8.5 * 100))
        delta = 8.5 - sqrt(2.5)
        self.assertEqual(report.rmse_improvement, train.Improvement(delta, delta / 8.5 * 100))

    def test_input_order_does_not_change_the_report(self) -> None:
        original = evaluate._evaluate(TRAINING, HOLDOUT, TRAIN_GROUP, HOLDOUT_GROUP)
        reversed_rows = evaluate._evaluate(
            TRAINING[::-1], HOLDOUT[::-1], TRAIN_GROUP, HOLDOUT_GROUP
        )
        self.assertEqual(original, reversed_rows)

    def test_malformed_partitions_and_nonfinite_scores_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "counts do not match"):
            evaluate._evaluate(TRAINING, HOLDOUT[:1], TRAIN_GROUP, HOLDOUT_GROUP)
        bad = data_prep.Example((1.0,), float("nan"))
        with self.assertRaisesRegex(ValueError, "finite baseline and outcome"):
            evaluate._evaluate(TRAINING, (bad, HOLDOUT[1]), TRAIN_GROUP, HOLDOUT_GROUP)

    def test_wrong_frozen_coefficients_abort_before_any_holdout_prediction(self) -> None:
        with (
            patch.object(
                train.LinearFit, "predict", side_effect=AssertionError("Scoring started.")
            ),
            self.assertRaisesRegex(ValueError, "do not match the frozen specification"),
        ):
            evaluate._evaluate(
                TRAINING, HOLDOUT, TRAIN_GROUP, HOLDOUT_GROUP, expected_fit=train.LinearFit(0, 0)
            )

    def test_wrong_archive_checksum_aborts_before_preparation(self) -> None:
        external = Path(evaluate.__file__).resolve().parents[3] / "fictional.zip"
        with (
            patch.object(Path, "read_bytes", return_value=b"wrong archive"),
            patch.object(data_prep, "prepare_data", side_effect=AssertionError("Archive opened.")),
            self.assertRaisesRegex(ValueError, "checksum"),
        ):
            evaluate.run_archive(external)

    def test_cli_runs_a_synthetic_archive_and_emits_only_aggregates_without_exports(self) -> None:
        raw = synthetic_archive()
        external = Path(evaluate.__file__).resolve().parents[3] / "fictional.zip"
        output, errors = io.StringIO(), io.StringIO()
        with (
            patch("sys.argv", ["evaluate", str(external)]),
            patch.object(Path, "read_bytes", return_value=raw),
            patch.object(evaluate, "_ARCHIVE_SHA256", sha256(raw).hexdigest()),
            patch.object(evaluate, "_TRAINING_COUNTS", (16, 8)),
            patch.object(evaluate, "_HOLDOUT_COUNTS", (4, 2)),
            patch.object(evaluate, "_FROZEN_OLS", train.LinearFit(7.0, 3.0)),
            patch("builtins.open", side_effect=AssertionError("Unexpected file access.")),
            patch("io.open", side_effect=AssertionError("Unexpected file access.")),
            patch("os.open", side_effect=AssertionError("Unexpected file access.")),
            redirect_stdout(output),
            redirect_stderr(errors),
        ):
            evaluate.main()
        report = json.loads(output.getvalue())
        self.assertEqual(
            set(report),
            {
                "training_learners",
                "training_schools",
                "holdout_learners",
                "holdout_schools",
                "learner_overlap",
                "school_overlap",
                "mean_baseline",
                "ols",
                "mae_improvement",
                "rmse_improvement",
                "final_ols",
            },
        )
        self.assertEqual((report["training_learners"], report["holdout_learners"]), (16, 4))
        self.assertEqual(report["ols"], {"mae": 0.0, "rmse": 0.0})
        self.assertEqual(errors.getvalue(), "")
