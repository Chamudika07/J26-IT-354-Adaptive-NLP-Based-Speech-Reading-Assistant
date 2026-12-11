"""Synthetic checks for ECRI model fitting, validation isolation and reporting."""

import csv
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from math import sqrt
from pathlib import Path
from typing import cast
from unittest.mock import patch
from zipfile import ZipFile

from research.ecri import data_prep, train

SCHOOLS = (1, 1, 1, 1, 1)


def example(predictor: float, outcome: float) -> data_prep.Example:
    return data_prep.Example((predictor,), outcome)


def linear_folds() -> tuple[tuple[data_prep.Example, ...], ...]:
    return tuple((example(x, 7 + 3 * x), example(x + 1, 7 + 3 * (x + 1))) for x in range(0, 10, 2))


class TrainingOnly:
    training_folds = linear_folds()
    summary = {
        "validation_folds": [{"eligible_schools": 1, "eligible_learners": 2} for _ in SCHOOLS]
    }

    @property
    def holdout(self) -> None:
        raise AssertionError("Holdout was accessed.")


class EcriTrainTest(unittest.TestCase):
    def test_baseline_mean_excludes_validation_targets(self) -> None:
        folds = linear_folds()
        first, second = folds[0]
        shifted = ((example(0, first.target + 100), example(1, second.target + 100)), *folds[1:])
        report = train.cross_validate(shifted, SCHOOLS)
        # The other folds' target mean is 23.5. The validation targets are 107 and 110.
        self.assertEqual(report.folds[0].mean_baseline.mae, 85.0)

    def test_affine_data_recovers_ols_intercept_and_slope(self) -> None:
        report = train.cross_validate(linear_folds(), SCHOOLS)
        self.assertEqual(report.final_ols, train.LinearFit(7.0, 3.0))
        self.assertEqual(report.ols, train.Metrics(0.0, 0.0))
        self.assertEqual(report.mae_improvement.percent, 100)
        self.assertEqual(report.rmse_improvement.absolute, report.mean_baseline.rmse)

    def test_ols_fit_excludes_validation_rows_and_final_fit_uses_all_rows(self) -> None:
        folds = linear_folds()
        first_fold = (example(0, 107), example(1, 110))
        shifted = (first_fold, *folds[1:])
        with patch.object(train, "_fit_ols", wraps=train._fit_ols) as fit:
            report = train.cross_validate(shifted, SCHOOLS)
        self.assertEqual(report.folds[0].ols, train.Metrics(100.0, 100.0))
        for index, call in enumerate(fit.call_args_list[:-1]):
            expected = tuple(x for i, fold in enumerate(shifted) if i != index for x in fold)
            self.assertEqual(call.args[0], expected)
        self.assertEqual(fit.call_count, 6)
        self.assertEqual(fit.call_args_list[-1].args[0], tuple(x for fold in shifted for x in fold))

    def test_validation_groups_reuse_the_prepared_school_disjoint_folds(self) -> None:
        csv_data = io.StringIO(newline="")
        writer = csv.writer(csv_data)
        writer.writerow(("StuID", "SchlID", "Time", "SAtoS", "Tx", "Wave"))
        for school in range(1, 16):
            for learner in (1, 2):
                score = school * 10 + learner
                writer.writerow((score, school, "1.0", score, "0:C", "Wave 1"))
                writer.writerow((score, school, "2.0", 7 + 3 * score, "0:C", "Wave 1"))
        source = io.BytesIO()
        with ZipFile(source, "w") as archive:
            archive.writestr(data_prep.RAW_MEMBER, csv_data.getvalue())
        prepared = data_prep.prepare_data(source)
        with (
            patch.object(data_prep, "prepare_data", return_value=prepared),
            patch.object(train, "_fit_ols", wraps=train._fit_ols) as fit,
        ):
            report = train.run_archive(Path("fictional.zip"))
        self.assertEqual((report.training_learners, report.training_schools), (24, 12))
        for validation, call, result in zip(
            prepared.training_folds, fit.call_args_list[:-1], report.folds, strict=True
        ):
            validation_schools = {int(x.predictors[0]) // 10 for x in validation}
            fit_schools = {int(x.predictors[0]) // 10 for x in call.args[0]}
            self.assertTrue(validation_schools.isdisjoint(fit_schools))
            self.assertEqual(len(validation_schools), result.validation_schools)
            self.assertEqual(len(fit_schools), result.fit_schools)

    def test_archive_runner_never_accesses_holdout(self) -> None:
        with patch.object(data_prep, "prepare_data", return_value=TrainingOnly()) as prepare:
            report = train.run_archive(Path("fictional.zip"))
        prepare.assert_called_once_with(Path("fictional.zip"))
        self.assertEqual(report, train.cross_validate(linear_folds(), SCHOOLS))

    def test_exactly_one_baseline_predictor_is_required(self) -> None:
        self.assertEqual(data_prep.PREDICTORS, ("Time=1.0 SAtoS",))
        self.assertEqual(data_prep.TARGET, "Time=2.0 SAtoS")
        for extra in ((), (1.0, 2.0)):
            invalid = cast(tuple[float], extra)
            folds = ((data_prep.Example(invalid, 10),), *linear_folds()[1:])
            with self.subTest(), self.assertRaisesRegex(ValueError, "exactly one baseline"):
                train.cross_validate(folds, SCHOOLS)

    def test_metrics_use_absolute_and_squared_errors(self) -> None:
        overall = train._metrics([1.0, -3.0])
        self.assertEqual(overall, train.Metrics(2.0, sqrt(5)))

    def test_pooling_weights_learners_not_folds(self) -> None:
        folds = (
            (example(0, 0), example(1, 0)),
            (example(2, 10),),
            (example(3, 0),),
            (example(4, 0),),
            (example(5, 0),),
        )
        report = train.cross_validate(folds, SCHOOLS)
        self.assertEqual(report.mean_baseline.mae, 21 / 6)
        self.assertEqual(report.mean_baseline.rmse, sqrt(124.5 / 6))
        # OLS has a different set of errors. The two-case first fold carries twice the weight.
        errors = [error for fold in report.folds for error in [fold.ols] * fold.validation_learners]
        self.assertAlmostEqual(report.ols.mae, sum(error.mae for error in errors) / 6)
        self.assertAlmostEqual(report.ols.rmse, sqrt(sum(error.rmse**2 for error in errors) / 6))

    def test_within_fold_input_order_does_not_change_results(self) -> None:
        folds = linear_folds()
        reversed_rows = tuple(tuple(reversed(fold)) for fold in folds)
        self.assertEqual(
            train.cross_validate(folds, SCHOOLS), train.cross_validate(reversed_rows, SCHOOLS)
        )

    def test_constant_baseline_predictor_reports_singular_fit(self) -> None:
        folds = tuple((example(1, y),) for y in range(5))
        with self.assertRaisesRegex(ValueError, "constant baseline predictor"):
            train.cross_validate(folds, SCHOOLS)

    def test_zero_baseline_error_has_undefined_relative_improvement(self) -> None:
        folds = tuple((example(x, 20),) for x in range(5))
        result = train.cross_validate(folds, SCHOOLS)
        self.assertEqual(result.mae_improvement, train.Improvement(0, None))
        self.assertEqual(result.rmse_improvement, train.Improvement(0, None))

    def test_cli_emits_aggregates_without_exporting_files(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        with (
            patch("sys.argv", ["train", "fictional.zip"]),
            patch.object(data_prep, "prepare_data", return_value=TrainingOnly()),
            patch("builtins.open", side_effect=AssertionError("Unexpected file access.")),
            patch("io.open", side_effect=AssertionError("Unexpected file access.")),
            patch("os.open", side_effect=AssertionError("Unexpected file access.")),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            train.main()
        report = json.loads(out.getvalue())
        self.assertEqual(
            set(report),
            {
                "training_learners",
                "training_schools",
                "folds",
                "mean_baseline",
                "ols",
                "mae_improvement",
                "rmse_improvement",
                "final_ols",
            },
        )
        self.assertEqual(report["final_ols"], {"intercept": 7.0, "slope": 3.0})
        self.assertEqual(len(report["folds"]), 5)
        self.assertNotRegex(out.getvalue(), r'"(?:predictors|predictions|holdout|targets|errors)"')
        self.assertEqual(err.getvalue(), "")
