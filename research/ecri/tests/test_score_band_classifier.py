"""Synthetic tests for fold-relative ECRI score-band classification."""

import csv
import io
import json
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from dataclasses import replace
from pathlib import Path
from typing import cast
from unittest.mock import patch
from zipfile import ZipFile

from sklearn.tree import DecisionTreeClassifier  # type: ignore[import-untyped]

from research.ecri import data_prep
from research.ecri import score_band_classifier as classifier


def _folds() -> classifier._Folds:
    return tuple(
        tuple(
            classifier._Learner(i * 1000 + j, i + 1, data_prep.Example((x,), y))
            for j, (x, y) in enumerate([(1.0, 10.0)] * 66 + [(2.0, 20.0)] * 63 + [(3.0, 30.0)] * 51)
        )
        for i in range(data_prep.FOLD_COUNT)
    )


def _archive() -> bytes:
    schools = set(range(1, 11))
    assignments = data_prep._school_partitions(schools)
    raw = io.StringIO(newline="")
    writer = csv.writer(raw)
    writer.writerow(("StuID", "SchlID", "Time", "SAtoS", "Tx", "Wave"))
    for school in sorted(schools):
        if assignments[school] is None:
            # Fail loudly if reserved rows reach the committed score or learner parser.
            writer.writerow(("invalid-learner", school, "invalid-time", "invalid-score", "", ""))
            continue
        for offset, baseline, outcome in ((0, "0", "10"), (1, "", "20"), (2, "30", "")):
            writer.writerow((school * 10 + offset, school, "1.0", baseline, "0:C", "Wave 1"))
            writer.writerow((school * 10 + offset, school, "2.0", outcome, "0:C", "Wave 1"))
    result = io.BytesIO()
    with ZipFile(result, "w") as archive:
        archive.writestr(data_prep.RAW_MEMBER, raw.getvalue())
    return result.getvalue()


class ScoreBandClassifierTest(unittest.TestCase):
    def test_nearest_rank_uses_one_based_ceiling_with_sorted_scores(self) -> None:
        self.assertEqual(classifier._cut_points([9, 3, 6, 1]), (3, 6))
        self.assertEqual(classifier._cut_points([5, 4, 3, 2, 1]), (2, 4))

    def test_tied_scores_never_split(self) -> None:
        scores = [0, 10, 10, 10, 20, 20, 30]
        cuts = classifier._cut_points(scores)
        self.assertEqual(cuts, (10, 20))
        self.assertEqual([classifier._band(y, cuts) for y in scores], [0, 0, 0, 0, 1, 1, 2])
        self.assertEqual(classifier._cut_points(reversed(scores)), cuts)

    def test_exact_boundaries_stay_in_the_lower_adjacent_band(self) -> None:
        self.assertEqual(
            [classifier._band(y, (10, 20)) for y in [9.9, 10, 10.1, 20, 20.1]],
            [0, 0, 1, 1, 2],
        )

    def test_validation_outcomes_do_not_influence_own_cut_points(self) -> None:
        folds = _folds()
        shifted = tuple(
            replace(row, example=data_prep.Example(row.example.predictors, row.example.target - 1))
            for row in folds[0]
        )
        original = classifier.cross_validate(folds)
        changed = classifier.cross_validate((shifted, *folds[1:]))
        self.assertEqual(original.folds[0].cut_points, (10, 20))
        self.assertEqual(original.folds[0].cut_points, changed.folds[0].cut_points)

    def test_majority_baseline_uses_fitting_labels_only(self) -> None:
        folds = _folds()
        changed = tuple(
            replace(
                row,
                example=data_prep.Example(
                    row.example.predictors, 20 if i < 4 else row.example.target
                ),
            )
            for i, row in enumerate(folds[0])
        )
        result = classifier.cross_validate((changed, *folds[1:])).folds[0]
        self.assertEqual(result.validation_counts, (62, 67, 51))
        self.assertEqual(result.fitting_counts, (264, 252, 204))
        self.assertEqual(result.majority_band, "LOWER")
        self.assertEqual(result.majority.confusion_matrix, ((62, 0, 0), (67, 0, 0), (51, 0, 0)))

    def test_tree_receives_only_fitting_rows_and_fitting_cut_labels(self) -> None:
        folds = _folds()
        # Distinguish otherwise identical folds in the fitting-call assertion.
        folds = tuple(
            tuple(
                replace(
                    row,
                    example=data_prep.Example(
                        (row.example.predictors[0] + i / 50,), row.example.target
                    ),
                )
                for row in fold
            )
            for i, fold in enumerate(folds)
        )
        fits = []

        def recording_tree(**kwargs: object) -> DecisionTreeClassifier:
            self.assertEqual(kwargs, classifier.TREE_PARAMS)
            tree = DecisionTreeClassifier(
                max_depth=3, min_samples_leaf=50, random_state=42, criterion="gini"
            )
            fits.append(stack.enter_context(patch.object(tree, "fit", wraps=tree.fit)))
            return tree

        with ExitStack() as stack:
            stack.enter_context(
                patch.object(classifier, "DecisionTreeClassifier", side_effect=recording_tree)
            )
            classifier.cross_validate(folds)
        self.assertEqual(len(fits), 5)
        for i, fit in enumerate(fits):
            expected = [row for j, fold in enumerate(folds) if j != i for row in fold]
            fit.assert_called_once_with(
                [list(row.example.predictors) for row in expected],
                [classifier._band(row.example.target, (10, 20)) for row in expected],
            )

    def test_only_one_baseline_feature_is_accepted(self) -> None:
        self.assertEqual(data_prep.PREDICTORS, ("Time=1.0 SAtoS",))
        self.assertEqual(data_prep.TARGET, "Time=2.0 SAtoS")
        folds = _folds()
        invalid = data_prep.Example(cast(tuple[float], (1.0, 5.0)), 10)
        with self.assertRaisesRegex(ValueError, "one baseline"):
            classifier.cross_validate(((replace(folds[0][0], example=invalid),), *folds[1:]))

    def test_overlapping_school_is_rejected(self) -> None:
        folds = _folds()
        with self.assertRaisesRegex(ValueError, "School overlap"):
            classifier.cross_validate(
                ((replace(folds[0][0], school=folds[1][0].school),), *folds[1:])
            )

    def test_overlapping_learner_is_rejected(self) -> None:
        folds = _folds()
        with self.assertRaisesRegex(ValueError, "Learner overlap"):
            classifier.cross_validate(
                ((replace(folds[0][0], learner=folds[1][0].learner),), *folds[1:])
            )

    def test_reserved_rows_are_excluded_before_score_parsing(self) -> None:
        assignment = data_prep._school_partitions(set(range(1, 11)))
        with patch.object(
            data_prep, "prepare_data", side_effect=AssertionError("Holdout prepared.")
        ):
            folds = classifier._training_folds(_archive())
        self.assertEqual(sum(map(len, folds)), 8)
        for i, fold in enumerate(folds):
            self.assertEqual(
                {row.school for row in fold}, {s for s, j in assignment.items() if j == i}
            )

    def test_confusion_matrix_is_actual_by_predicted_in_fixed_order(self) -> None:
        self.assertEqual(classifier.BANDS, ("LOWER", "MIDDLE", "UPPER"))
        matrix = classifier._confusion([0, 0, 1, 2], [0, 1, 2, 2])
        self.assertEqual(matrix, ((1, 1, 0), (0, 0, 1), (0, 0, 1)))
        metrics = classifier._metrics(matrix)
        self.assertAlmostEqual(metrics.macro_f1, 4 / 9)
        self.assertAlmostEqual(metrics.balanced_accuracy, 0.5)

    def test_pooled_metrics_come_from_summed_confusions(self) -> None:
        result = classifier.cross_validate(_folds())
        self.assertEqual(
            result.folds[0].tree.confusion_matrix, ((66, 0, 0), (0, 63, 0), (0, 0, 51))
        )
        self.assertEqual(
            result.pooled_tree.confusion_matrix, ((330, 0, 0), (0, 315, 0), (0, 0, 255))
        )
        self.assertEqual(result.pooled_tree.macro_f1, 1)
        self.assertEqual(
            result.pooled_majority.confusion_matrix, ((330, 0, 0), (315, 0, 0), (255, 0, 0))
        )
        self.assertAlmostEqual(result.pooled_majority.balanced_accuracy, 1 / 3)
        small = classifier._metrics(((1, 0, 0), (0, 1, 0), (0, 0, 1)))
        large = classifier._metrics(((9, 0, 0), (9, 0, 0), (9, 0, 0)))
        self.assertNotAlmostEqual(
            classifier._pooled([small, large]).macro_f1, (small.macro_f1 + large.macro_f1) / 2
        )

    def test_results_are_deterministic_under_input_reordering(self) -> None:
        folds = _folds()
        self.assertEqual(
            classifier.cross_validate(folds),
            classifier.cross_validate(tuple(f[::-1] for f in folds)),
        )

    def test_missing_scores_excluded_and_observed_zero_retained(self) -> None:
        folds = classifier._training_folds(_archive())
        rows = [row for fold in folds for row in fold]
        self.assertEqual(len(rows), 8)
        self.assertTrue(all(row.example == data_prep.Example((0.0,), 10.0) for row in rows))

    def test_cli_reports_only_aggregates_and_never_writes_files(self) -> None:
        report = classifier.cross_validate(_folds())
        out, err = io.StringIO(), io.StringIO()
        with (
            patch("sys.argv", ["score_band_classifier", "fictional.zip"]),
            patch.object(classifier, "run_archive", return_value=report) as run,
            patch("builtins.open", side_effect=AssertionError("Unexpected file access.")),
            patch("io.open", side_effect=AssertionError("Unexpected file access.")),
            patch("os.open", side_effect=AssertionError("Unexpected file access.")),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            classifier.main()
        run.assert_called_once_with(Path("fictional.zip"))
        self.assertEqual(err.getvalue(), "")
        content = json.loads(out.getvalue())
        self.assertEqual(content["class_order"], list(classifier.BANDS))
        self.assertEqual(content["learners"], 900)
        self.assertNotRegex(out.getvalue(), r'"(?:learner|school|predictors|predictions|targets)"')
