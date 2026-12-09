import io
import json
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from math import isclose, sqrt
from pathlib import Path
from typing import Never, cast
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np

from research.naep_orf import experiment
from research.naep_orf.data_prep import Example
from research.naep_orf.tests.test_data_prep import archive_with, record


def linear_folds() -> tuple[tuple[Example, ...], ...]:
    return tuple(
        tuple(
            Example((word, pseudoword), 7 + 2 * word + 3 * pseudoword)
            for word, pseudoword in ((float(i + j + 1), float(i + 2 + j % 2)) for j in range(i + 2))
        )
        for i in range(5)
    )


def fictional_archive_rows() -> list[bytes]:
    return [
        record(
            str(i).encode("ascii"),
            str(i * 10_000).encode("ascii"),
            str((2 + i % 7) * 10_000).encode("ascii"),
            str((20 + i + 2 * (i % 3)) * 10_000).encode("ascii"),
        )
        for i in range(1, 26)
    ]


class ExperimentTest(unittest.TestCase):
    def test_mean_baseline_excludes_validation_targets(self) -> None:
        folds = tuple(
            tuple(replace(example, target=110.0 if i == 0 else 10.0) for example in fold)
            for i, fold in enumerate(linear_folds())
        )

        result = experiment.evaluate_training_folds(folds)

        self.assertEqual(result.folds[0].metrics.mean_baseline, experiment.Metrics(100.0, 100.0))

    def test_ols_recovers_a_fictional_linear_relationship_with_intercept(self) -> None:
        result = experiment.evaluate_training_folds(linear_folds())

        for fold in result.folds:
            self.assertAlmostEqual(fold.metrics.linear_regression.mae, 0.0, places=10)
            self.assertAlmostEqual(fold.metrics.linear_regression.rmse, 0.0, places=10)
        self.assertAlmostEqual(result.pooled_oof.linear_regression.rmse, 0.0, places=10)
        self.assertGreater(result.pooled_oof.mean_baseline.mae, 0.0)

    def test_ols_fit_uses_exactly_the_other_four_folds(self) -> None:
        folds = linear_folds()
        with patch.object(
            experiment, "_fit_linear_regression", wraps=experiment._fit_linear_regression
        ) as fit:
            result = experiment.evaluate_training_folds(folds)

        self.assertEqual(fit.call_count, 5)
        self.assertEqual(result.training_count, sum(map(len, folds)))
        for index, call in enumerate(fit.call_args_list):
            training = [example for fold in folds[:index] + folds[index + 1 :] for example in fold]
            with self.subTest(fold=index):
                np.testing.assert_array_equal(call.args[0], [row.predictors for row in training])
                np.testing.assert_array_equal(call.args[1], [row.target for row in training])
                self.assertEqual(result.folds[index].fold, index)
                self.assertEqual(result.folds[index].train_count, len(training))
                self.assertEqual(result.folds[index].validation_count, len(folds[index]))

    def test_mae_and_rmse_use_absolute_and_squared_errors_respectively(self) -> None:
        scores = experiment._metrics(np.array([-3.0, 4.0]))

        self.assertEqual(scores.mae, 3.5)
        self.assertAlmostEqual(scores.rmse, sqrt(12.5))

    def test_pooled_metrics_use_validation_rows_and_not_a_fold_mean(self) -> None:
        folds = tuple(
            tuple(replace(example, target=10.0 + (i * i)) for example in fold)
            for i, fold in enumerate(linear_folds())
        )
        result = experiment.evaluate_training_folds(folds)

        for model in ("mean_baseline", "linear_regression"):
            with self.subTest(model=model):
                weighted = [
                    (getattr(fold.metrics, model), fold.validation_count) for fold in result.folds
                ]
                pooled = getattr(result.pooled_oof, model)
                expected_mae = sum(score.mae * n for score, n in weighted) / result.training_count
                expected_mse = (
                    sum(score.rmse**2 * n for score, n in weighted) / result.training_count
                )
                self.assertAlmostEqual(pooled.mae, expected_mae)
                self.assertAlmostEqual(pooled.rmse, sqrt(expected_mse))
                self.assertFalse(isclose(pooled.mae, sum(s.mae for s, _ in weighted) / 5))
                self.assertFalse(isclose(pooled.rmse, sum(s.rmse for s, _ in weighted) / 5))

    def test_entrypoint_reads_only_the_prepared_training_partition(self) -> None:
        class TrainingOnly:
            training_folds = linear_folds()

            @property
            def test(self) -> Never:
                raise AssertionError("Unexpected outer holdout access")

        fixture = TrainingOnly()
        source = io.BytesIO()
        with patch.object(experiment, "prepare_data", return_value=fixture) as prepare:
            result = experiment.run_archive(source)

        prepare.assert_called_once_with(source)
        self.assertEqual(result, experiment.evaluate_training_folds(fixture.training_folds))

    def test_outer_holdout_values_do_not_affect_fit_or_scoring(self) -> None:
        rows = fictional_archive_rows()
        original = experiment.run_archive(archive_with(rows))
        # These are the holdout identities from the frozen 25-record synthetic split test.
        for i in (11, 15, 16, 17, 23):
            rows[i - 1] = record(str(i).encode("ascii"), b"990000", b"980000", b"970000")

        result = experiment.run_archive(archive_with(rows))

        self.assertEqual(result.training_count, 20)
        self.assertEqual(result, original)

    def test_reordered_archive_and_excluded_columns_produce_identical_results(self) -> None:
        rows = fictional_archive_rows()
        original = experiment.run_archive(archive_with(rows))
        modified = [
            row[:4] + b"9" * 693 + row[697:715] + b"9" * 18 + row[733:742] + b"9999"
            for row in reversed(rows)
        ]

        self.assertEqual(experiment.run_archive(archive_with(modified)), original)

    def test_rejects_invalid_predictor_shapes_and_values(self) -> None:
        folds = linear_folds()
        for example, message in (
            (Example(cast(tuple[float, float], (2.0, 3.0, 4.0)), 8.0), "two predictor values"),
            (Example((float("nan"), 3.0), 8.0), "finite"),
            (Example((2.0, 3.0), float("inf")), "finite"),
            (Example((-2.0, 3.0), 8.0), "nonnegative"),
            (Example((2.0, 3.0), -8.0), "nonnegative"),
        ):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                experiment.evaluate_training_folds(((example,), *folds[1:]))

    def test_rejects_missing_empty_and_rank_deficient_folds(self) -> None:
        folds = linear_folds()
        for invalid in (folds[:4], ((), *folds[1:])):
            with self.assertRaisesRegex(ValueError, "five|5 nonempty"):
                experiment.evaluate_training_folds(invalid)
        with self.assertRaisesRegex(ValueError, "both OLS slopes"):
            experiment.evaluate_training_folds(((Example((1.0, 2.0), 3.0),),) * 5)

    def test_experiment_has_no_disk_writes_or_extraction(self) -> None:
        source = archive_with(fictional_archive_rows())
        with (
            patch.object(ZipFile, "extract", side_effect=AssertionError("Unexpected extraction")),
            patch.object(
                ZipFile, "extractall", side_effect=AssertionError("Unexpected extraction")
            ),
            patch("builtins.open", side_effect=AssertionError("Unexpected disk I/O")),
            patch("io.open", side_effect=AssertionError("Unexpected disk I/O")),
            patch("numpy.save", side_effect=AssertionError("Unexpected model export")),
        ):
            result = experiment.run_archive(source)

        self.assertEqual(result.training_count, 20)

    def test_cli_outputs_aggregate_metrics_and_counts_only(self) -> None:
        result = experiment.evaluate_training_folds(linear_folds())
        output = io.StringIO()
        with (
            patch("sys.argv", ["experiment.py", "fictional.zip"]),
            patch.object(experiment, "run_archive", return_value=result) as run,
            redirect_stdout(output),
        ):
            experiment.main()

        run.assert_called_once_with(Path("fictional.zip"))
        payload = json.loads(output.getvalue())
        self.assertEqual(set(payload), {"training_count", "folds", "pooled_oof"})
        comparisons = [payload["pooled_oof"]]
        for fold in payload["folds"]:
            self.assertEqual(set(fold), {"fold", "train_count", "validation_count", "metrics"})
            comparisons.append(fold["metrics"])
        for metrics in comparisons:
            self.assertEqual(set(metrics), {"mean_baseline", "linear_regression"})
            for model in metrics.values():
                self.assertEqual(set(model), {"mae", "rmse"})
