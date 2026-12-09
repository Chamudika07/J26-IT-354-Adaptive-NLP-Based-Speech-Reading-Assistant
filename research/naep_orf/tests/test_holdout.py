import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from typing import cast
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np

from research.naep_orf import holdout
from research.naep_orf.data_prep import PREDICTORS, TARGET, Example, PreparedData
from research.naep_orf.experiment import Comparison, Metrics, _fit_linear_regression
from research.naep_orf.tests.test_data_prep import archive_with
from research.naep_orf.tests.test_experiment import fictional_archive_rows

# The training cases follow PWCPM = 5 + 2 * WLISTCPM + 3 * PLISTCPM.
TRAINING = (
    Example((1.0, 0.0), 7.0),
    Example((0.0, 1.0), 8.0),
    Example((2.0, 1.0), 12.0),
    Example((3.0, 2.0), 17.0),
    Example((0.0, 2.0), 11.0),
)
HOLDOUT = (Example((1.0, 1.0), 13.0), Example((2.0, 0.0), 7.0))


def prepared(
    training: tuple[Example, ...] = TRAINING, test: tuple[Example, ...] = HOLDOUT
) -> PreparedData:
    return PreparedData(
        row_count=len(training) + len(test),
        missing_predictor_rows=0,
        missing_target_rows=0,
        training_folds=tuple(training[i::5] for i in range(5)),
        test=test,
    )


class HoldoutTest(unittest.TestCase):
    def test_fits_once_with_all_and_only_outer_training_cases(self) -> None:
        with (
            patch.object(holdout, "_fit_linear_regression", wraps=_fit_linear_regression) as fit,
            patch.object(holdout, "_score_holdout", wraps=holdout._score_holdout) as score,
        ):
            result = holdout.evaluate_holdout(prepared())

        fit.assert_called_once()
        np.testing.assert_array_equal(fit.call_args.args[0], [row.predictors for row in TRAINING])
        np.testing.assert_array_equal(fit.call_args.args[1], [row.target for row in TRAINING])
        score.assert_called_once()
        self.assertEqual(score.call_args.args[0], HOLDOUT)
        self.assertEqual(score.call_args.args[1], 11.0)  # Mean of training targets only.
        np.testing.assert_allclose(score.call_args.args[2], [10.0, 9.0])
        self.assertEqual((result.training_count, result.holdout_count), (5, 2))

    def test_holdout_targets_are_read_only_during_final_scoring(self) -> None:
        with patch.object(holdout, "_score_holdout", wraps=holdout._score_holdout) as score:

            class GuardedExample:
                predictors = (1.0, 1.0)

                @property
                def target(self) -> float:
                    score.assert_called_once()
                    ols_predictions = score.call_args.args[2]
                    np.testing.assert_allclose(ols_predictions, [10.0])
                    return 13.0

            result = holdout.evaluate_holdout(prepared(test=(cast(Example, GuardedExample()),)))

        self.assertEqual(result.holdout.linear_regression, Metrics(3.0, 3.0))

    def test_metrics_match_known_errors_and_include_the_frozen_cv_context(self) -> None:
        result = holdout.evaluate_holdout(prepared())

        # Mean baseline residuals are [2, -4]. OLS residuals are [3, -2].
        self.assertEqual(result.holdout, Comparison(Metrics(3.0, 3.16), Metrics(2.5, 2.55)))
        self.assertEqual(
            result.training_cv_pooled_oof, Comparison(Metrics(28.87, 35.66), Metrics(18.44, 23.38))
        )

    def test_frozen_allowlist_and_file_order_do_not_change_results(self) -> None:
        rows = fictional_archive_rows()
        original = holdout.run_archive(archive_with(rows))
        excluded_columns_changed = [
            row[:4] + b"9" * 693 + row[697:715] + b"9" * 18 + row[733:742] + b"9999" for row in rows
        ]

        self.assertEqual(PREDICTORS, ("WLISTCPM", "PLISTCPM"))
        self.assertEqual(TARGET, "PWCPM")
        self.assertEqual(holdout.run_archive(archive_with(rows[::-1])), original)
        self.assertEqual(holdout.run_archive(archive_with(excluded_columns_changed)), original)

    def test_excludes_unavailable_records_without_refilling_the_holdout(self) -> None:
        rows = fictional_archive_rows()
        original = holdout.run_archive(archive_with(rows))
        self.assertEqual((original.training_count, original.holdout_count), (20, 5))
        rows[0] = rows[0][:733] + b" " * 9 + rows[0][742:]  # Missing target in training.
        rows[10] = rows[10][:697] + b" " * 9 + rows[10][706:]  # Missing predictor in holdout.

        result = holdout.run_archive(archive_with(rows))

        self.assertEqual((result.training_count, result.holdout_count), (19, 4))

    def test_rejects_insufficient_training_empty_holdout_and_rank_deficiency(self) -> None:
        for data in (prepared(training=TRAINING[:2]), prepared(test=())):
            with self.assertRaisesRegex(ValueError, "three eligible training cases"):
                holdout.evaluate_holdout(data)
        with self.assertRaisesRegex(ValueError, "both OLS slopes"):
            holdout.evaluate_holdout(prepared(training=(TRAINING[0],) * 5))

    def test_rejects_invalid_training_and_holdout_values(self) -> None:
        with self.assertRaisesRegex(ValueError, "nonnegative"):
            holdout.evaluate_holdout(prepared(training=(*TRAINING, Example((1.0, 2.0), -1.0))))
        for example, message in (
            (Example((float("nan"), 1.0), 3.0), "Holdout predictors"),
            (Example(cast(tuple[float, float], (1.0,)), 3.0), "exactly two predictor values"),
            (Example((1.0, 2.0), float("inf")), "Holdout targets"),
            (Example((1.0, 2.0), -1.0), "Holdout targets"),
        ):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                holdout.evaluate_holdout(prepared(test=(example,)))

    def test_holdout_runner_does_not_write_data_or_models_or_extract_the_zip(self) -> None:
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
            result = holdout.run_archive(source)

        self.assertEqual((result.training_count, result.holdout_count), (20, 5))

    def test_cli_outputs_only_aggregates_from_a_single_evaluation(self) -> None:
        result = holdout.evaluate_holdout(prepared())
        output = io.StringIO()
        with (
            patch("sys.argv", ["holdout.py", "fictional.zip"]),
            patch.object(holdout, "run_archive", return_value=result) as run,
            redirect_stdout(output),
        ):
            holdout.main()

        run.assert_called_once_with(Path("fictional.zip"))
        payload = json.loads(output.getvalue())
        self.assertEqual(
            set(payload), {"training_count", "holdout_count", "holdout", "training_cv_pooled_oof"}
        )
        for partition in ("holdout", "training_cv_pooled_oof"):
            self.assertEqual(set(payload[partition]), {"mean_baseline", "linear_regression"})
            for model in payload[partition].values():
                self.assertEqual(set(model), {"mae", "rmse"})
