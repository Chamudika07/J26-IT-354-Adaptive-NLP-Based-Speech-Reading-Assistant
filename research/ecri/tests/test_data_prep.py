"""Synthetic checks for the ECRI preparation and audit boundary."""

import csv
import io
import json
import unittest
import warnings
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from zipfile import ZIP_STORED, ZipFile

from research.ecri import data_prep

HEADER = ("StuID", "SchlID", "Time", "SAtoS", "Tx", "Wave", "Tier", "RMwidRS_target")


def row(student: int, school: int, time: str, score: str) -> tuple[str, ...]:
    arm = "0:C" if school % 2 else "1:I"
    wave = "Wave 1" if school % 3 else "Wave 2"
    return str(student), f"{school}.0", time, score, arm, wave, "Tier 2", "1"


def archive(
    rows: list[tuple[str, ...]], *, header: tuple[str, ...] = HEADER, members: tuple[str, ...] = ()
) -> io.BytesIO:
    csv_data = io.StringIO(newline="")
    writer = csv.writer(csv_data)
    writer.writerow(header)
    writer.writerows(rows)
    result = io.BytesIO()
    with ZipFile(result, "w", compression=ZIP_STORED) as bundle:
        for member in members or (data_prep.RAW_MEMBER,):
            bundle.writestr(member, csv_data.getvalue())
    result.seek(0)
    return result


def school_rows(offset: int = 0, *, missing_first_school: bool = False) -> list[tuple[str, ...]]:
    return [
        row(school * 10 + learner, school, time, score)
        for school in range(1, 16)
        for learner in (1, 2)
        for time, score in (
            ("1.0", str(school * 10 + learner + offset)),
            ("2.0", "" if missing_first_school and school == 1 else str(500 + school + offset)),
        )
    ]


def partitions(data: data_prep.PreparedData) -> tuple[tuple[data_prep.Example, ...], ...]:
    return (*data.training_folds, data.holdout)


class EcriDataPrepTest(unittest.TestCase):
    def test_invalid_zip_and_corrupt_raw_crc(self) -> None:
        valid = archive([row(1, 1, "1.0", "477.25")]).getvalue()
        damaged = valid.replace(b"477.25", b"478.25")
        self.assertNotEqual(valid, damaged)
        for data in (b"not a ZIP", damaged):
            with self.subTest(), self.assertRaisesRegex(ValueError, "Could not read"):
                data_prep.prepare_data(io.BytesIO(data))

    def test_required_raw_member_and_duplicate_rejection(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            duplicate = archive([], members=(data_prep.RAW_MEMBER, data_prep.RAW_MEMBER))
        for source in (archive([], members=("data/ECRIDataSet.csv",)), duplicate):
            with self.subTest(), self.assertRaisesRegex(ValueError, "exactly one archive member"):
                data_prep.prepare_data(source)

    def test_other_release_members_are_ignored(self) -> None:
        data = data_prep.prepare_data(
            archive(school_rows(), members=("data/ECRIDataSet.csv", data_prep.RAW_MEMBER))
        )
        self.assertEqual(data.summary["eligible_learners"], 30)

    def test_required_fields_and_rectangular_csv(self) -> None:
        with self.assertRaisesRegex(ValueError, "required CSV fields"):
            data_prep.prepare_data(archive([], header=HEADER[:-3]))
        with self.assertRaisesRegex(ValueError, "row width"):
            data_prep.prepare_data(archive([row(1, 1, "1.0", "500")[:-1]]))

    def test_rejects_malformed_numeric_values_without_echo(self) -> None:
        for bad in ("private-text", "NaN", "inf", "-1", " ", "1e6"):
            with (
                self.subTest(),
                self.assertRaisesRegex(ValueError, "^Invalid numeric value in SAtoS"),
            ):
                data_prep.prepare_data(archive([row(1, 1, "1.0", bad)]))

    def test_duplicate_student_time_is_normalized(self) -> None:
        earlier = row(1, 1, "1.0", "477")
        duplicate = ("01.0", *row(1, 1, "1", "478")[1:])
        with self.assertRaisesRegex(ValueError, "Duplicate student-time"):
            data_prep.prepare_data(archive([earlier, duplicate]))

    def test_nearby_time_does_not_round_to_baseline(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unsupported assessment time"):
            data_prep.prepare_data(archive([row(1, 1, "1.00000000000000001", "477")]))

    def test_rejects_inconsistent_school_assignment(self) -> None:
        with self.assertRaisesRegex(ValueError, "Inconsistent school"):
            data_prep.prepare_data(archive([row(1, 1, "1.0", "477"), row(1, 2, "2.0", "489")]))

    def test_exact_pairing_and_decimal_scale_without_rescaling(self) -> None:
        rows = [
            row(1, 1, time, value)
            for time, value in (
                ("3.0", "999"),
                ("2.0", "502.75"),
                ("1.5", "888"),
                ("1.0", "477.25"),
            )
        ]
        data = data_prep.prepare_data(archive(rows))
        (example,) = data.holdout
        self.assertEqual(example.predictors, (477.25,))
        self.assertEqual(example.target, 502.75)

    def test_missing_followup_is_excluded_and_other_times_do_not_fill_it(self) -> None:
        data = data_prep.prepare_data(
            archive([row(1, 1, "1.0", "477"), row(1, 1, "2.0", ""), row(1, 1, "3.0", "501")])
        )
        self.assertEqual(data.summary["eligible_learners"], 0)
        self.assertEqual(data.summary["missing_followup"], 1)
        self.assertEqual(data.summary["excluded_learners"], 1)
        self.assertFalse(data.holdout)
        holdout_audit = data.summary["outer_holdout"]
        assert isinstance(holdout_audit, dict)
        self.assertFalse(holdout_audit["coverage_complete"])

    def test_blank_baseline_is_excluded_but_measured_zero_is_kept(self) -> None:
        data = data_prep.prepare_data(
            archive(
                [
                    row(1, 1, "1.0", "0"),
                    row(1, 1, "2.0", "0.0"),
                    row(2, 1, "1.0", ""),
                    row(2, 1, "2.0", "501"),
                    row(3, 1, "3.0", "502"),
                ]
            )
        )
        (example,) = data.holdout
        self.assertEqual(example.predictors, (0.0,))
        self.assertEqual(example.target, 0.0)
        self.assertEqual(data.summary["missing_baseline"], 2)
        self.assertEqual(data.summary["missing_both"], 1)

    def test_exact_predictor_allowlist_contains_only_baseline_satos(self) -> None:
        self.assertEqual(data_prep.PREDICTORS, ("Time=1.0 SAtoS",))
        self.assertEqual(data_prep.TARGET, "Time=2.0 SAtoS")
        for partition in partitions(data_prep.prepare_data(archive(school_rows()))):
            for example in partition:
                self.assertEqual(len(example.predictors), 1)

    def test_school_and_learner_disjoint_holdout_and_training_folds(self) -> None:
        data = data_prep.prepare_data(archive(school_rows()))
        seen_schools: set[int] = set()
        seen_learners: set[int] = set()
        self.assertEqual(len(data.training_folds), 5)
        self.assertEqual(len(data.holdout), 6)
        for partition in partitions(data):
            self.assertTrue(partition)
            learners = {int(example.predictors[0]) for example in partition}
            schools = {learner // 10 for learner in learners}
            self.assertTrue(seen_schools.isdisjoint(schools))
            self.assertTrue(seen_learners.isdisjoint(learners))
            self.assertEqual(len(partition), 2 * len(schools))
            seen_schools.update(schools)
            seen_learners.update(learners)
        self.assertEqual(len(seen_schools), 15)
        self.assertEqual(len(seen_learners), 30)

    def test_deterministic_assignments_when_csv_order_changes(self) -> None:
        rows = school_rows()
        first = data_prep.prepare_data(archive(rows))
        second = data_prep.prepare_data(archive(rows[::-1]))
        self.assertEqual(first, second)

    def test_assignment_independent_of_scores_and_eligibility(self) -> None:
        def learners(data: data_prep.PreparedData, offset: int) -> list[list[int]]:
            return [
                [int(item.predictors[0]) - offset for item in group] for group in partitions(data)
            ]

        original = learners(data_prep.prepare_data(archive(school_rows())), 0)
        changed = data_prep.prepare_data(archive(school_rows(1000)))
        self.assertEqual(original, learners(changed, 1000))
        incomplete = data_prep.prepare_data(archive(school_rows(missing_first_school=True)))
        expected = [[student for student in group if student // 10 != 1] for group in original]
        self.assertEqual(expected, learners(incomplete, 0))

    def test_cli_aggregate_only_and_no_exports(self) -> None:
        source = archive(school_rows())
        output, errors = io.StringIO(), io.StringIO()
        outside = Path(data_prep.__file__).resolve().parents[3] / "external-fictional.zip"
        argv = ["data_prep", str(outside)]
        with (
            patch("sys.argv", argv),
            patch.object(data_prep, "_read_raw", wraps=data_prep._read_raw) as read,
            patch.object(data_prep, "ZipFile", side_effect=lambda _: ZipFile(source)),
            patch("builtins.open", side_effect=AssertionError("unexpected file access")),
            patch("io.open", side_effect=AssertionError("unexpected file access")),
            patch("os.open", side_effect=AssertionError("unexpected file access")),
            redirect_stdout(output),
            redirect_stderr(errors),
        ):
            data_prep.main()
        read.assert_called_once()
        report = json.loads(output.getvalue())
        self.assertEqual(report["eligible_learners"], 30)
        self.assertEqual(report["outer_holdout"]["eligible_learners"], 6)
        self.assertEqual(sum(report["outer_holdout"]["eligible_by_arm"].values()), 6)
        self.assertNotRegex(output.getvalue(), r"StuID|SchlID|predictors|target|\b50[1-9]\b")
        self.assertEqual(errors.getvalue(), "")

    def test_rejects_repository_local_zip_path_before_read(self) -> None:
        inside = Path(data_prep.__file__).resolve().parent / "fictional.zip"
        with self.assertRaisesRegex(ValueError, "outside the repository"):
            data_prep.prepare_data(inside)
