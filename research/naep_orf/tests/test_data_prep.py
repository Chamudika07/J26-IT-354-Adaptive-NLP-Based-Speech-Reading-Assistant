import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from research.naep_orf import data_prep

SAS_LAYOUT = b"""INPUT
CASEID 1-4
WLISTCPM 698-706 .4
PLISTCPM 707-715 .4
PACC 725-733 .4
PWCPM 734-742 .4;
"""
STATA_LAYOUT = b"""dictionary using \"OF49NT1ATP.dat\" {
_column(1) float CASEID %4f
_column(698) float WLISTCPM %9.4g
_column(707) float PLISTCPM %9.4g
_column(725) float PACC %9.4g
_column(734) float PWCPM %9.4g
}
"""


def record(
    case_id: bytes,
    word: bytes = b"123456",
    pseudoword: bytes = b"73210",
    target: bytes = b"987654",
) -> bytes:
    row = bytearray(b" " * 746)
    row[:4] = case_id.rjust(4)
    row[697:706] = word.rjust(9)
    row[706:715] = pseudoword.rjust(9)
    row[733:742] = target.rjust(9)
    return bytes(row)


def archive_with(rows: list[bytes], overrides: dict[str, bytes | None] | None = None) -> io.BytesIO:
    members = {
        data_prep.DATA_MEMBER: b"\r\n".join(rows),
        data_prep.SAS_MEMBER: SAS_LAYOUT,
        data_prep.STATA_MEMBER: STATA_LAYOUT,
    }
    source = io.BytesIO()
    with ZipFile(source, "w") as archive:
        for name, content in (members | (overrides or {})).items():
            if content is not None:
                archive.writestr(name, content)
    source.seek(0)
    return source


def indexed_records(word_shift: int = 0, target_shift: int = 0) -> list[bytes]:
    return [
        record(
            str(i).encode("ascii"),
            str((i + word_shift) * 10_000).encode("ascii"),
            target=str((70 + i + target_shift) * 10_000).encode("ascii"),
        )
        for i in range(1, 26)
    ]


def partitions(data: data_prep.PreparedData, word_shift: int = 0) -> list[list[int]]:
    return [
        [int(example.predictors[0]) - word_shift for example in partition]
        for partition in (*data.training_folds, data.test)
    ]


class DataPrepTest(unittest.TestCase):
    def test_decodes_exact_positions_and_implied_decimals(self):
        sample = bytearray(record(b"7"))
        sample[696] = ord("9")
        sample[715:733] = b"9" * 18
        sample[742:746] = b"9999"

        prepared = data_prep.prepare_data(archive_with([bytes(sample)]))

        self.assertEqual(
            prepared.training_folds[0], (data_prep.Example((12.3456, 7.321), 98.7654),)
        )

    def test_excludes_nonallowlisted_columns_even_when_they_change(self):
        sample = bytearray(record(b"9012"))
        sample[4:697] = b"9" * 693  # Demographics, weights, plausible values, and categories.
        sample[715:733] = b"9" * 18  # Passage rate and accuracy.
        sample[742:746] = b"9999"  # Passage expression.

        self.assertEqual(data_prep.PREDICTORS, ("WLISTCPM", "PLISTCPM"))
        self.assertEqual(data_prep.TARGET, "PWCPM")
        self.assertEqual(
            data_prep.prepare_data(archive_with([bytes(sample)])),
            data_prep.prepare_data(archive_with([record(b"9012")])),
        )

    def test_requires_data_and_both_layout_members(self):
        for member in (data_prep.DATA_MEMBER, data_prep.SAS_MEMBER, data_prep.STATA_MEMBER):
            with self.subTest(member=member), self.assertRaisesRegex(ValueError, "archive member"):
                data_prep.prepare_data(archive_with([record(b"7")], {member: None}))

    def test_rejects_duplicate_required_member(self):
        source = archive_with([record(b"7")])
        with ZipFile(source, "a") as archive, self.assertWarnsRegex(UserWarning, "Duplicate name"):
            archive.writestr(data_prep.DATA_MEMBER, record(b"8"))
        with self.assertRaisesRegex(ValueError, "exactly one NAEP archive member"):
            data_prep.prepare_data(source)

    def test_requires_matching_positions_and_decimal_layout(self):
        for member, layout, missing_field in (
            (data_prep.SAS_MEMBER, SAS_LAYOUT.replace(b"PLISTCPM 707-715 .4\n", b""), "PLISTCPM"),
            (data_prep.SAS_MEMBER, SAS_LAYOUT.replace(b"734-742 .4", b"734-742 .2"), "PWCPM"),
            (data_prep.STATA_MEMBER, STATA_LAYOUT.replace(b"column(1)", b"column(2)"), "CASEID"),
        ):
            with (
                self.subTest(field=missing_field),
                self.assertRaisesRegex(ValueError, missing_field),
            ):
                data_prep.prepare_data(archive_with([record(b"7")], {member: layout}))

    def test_rejects_invalid_zip_and_record_width(self):
        with self.assertRaisesRegex(ValueError, "NAEP ZIP"):
            data_prep.prepare_data(io.BytesIO(b"Invalid archive"))
        with self.assertRaisesRegex(ValueError, "746 bytes"):
            data_prep.prepare_data(archive_with([record(b"7")[:-1]]))

    def test_rejects_blank_malformed_and_duplicate_case_ids(self):
        with self.assertRaisesRegex(ValueError, "unavailable CASEID"):
            data_prep.prepare_data(archive_with([record(b"")]))
        with self.assertRaisesRegex(ValueError, "invalid CASEID"):
            data_prep.prepare_data(archive_with([record(b"abcd")]))
        with self.assertRaisesRegex(ValueError, "repeats a CASEID") as error:
            data_prep.prepare_data(archive_with([record(b"91"), record(b"0091")]))
        self.assertNotIn("0091", str(error.exception))

    def test_counts_blank_fields_by_row_and_preserves_zero(self):
        prepared = data_prep.prepare_data(
            archive_with(
                [
                    record(b"1", word=b"0", pseudoword=b"0", target=b"0"),
                    record(b"2", word=b""),
                    record(b"3", target=b""),
                    record(b"4", pseudoword=b"", target=b""),
                ]
            )
        )

        self.assertEqual(
            prepared.summary(),
            {
                "rows": 4,
                "eligible": 1,
                "ineligible": 3,
                "missing_predictor_rows": 2,
                "missing_target_rows": 2,
                "train": 1,
                "test": 0,
                "folds": [0, 0, 0, 1, 0],
            },
        )
        self.assertEqual(
            [example for fold in prepared.training_folds for example in fold],
            [data_prep.Example((0, 0), 0)],
        )

    def test_rejects_invalid_nonfinite_and_negative_numeric_fields(self):
        for field, column in (
            ("word", "WLISTCPM"),
            ("pseudoword", "PLISTCPM"),
            ("target", "PWCPM"),
        ):
            for value in (b"corrupt", b"NaN", b"Infinity", b"-10000", b"1.25"):
                with (
                    self.subTest(field=field, value=value),
                    self.assertRaisesRegex(ValueError, column),
                ):
                    data_prep.prepare_data(archive_with([record(b"1", **{field: value})]))

    def test_hash_split_has_exact_holdout_and_disjoint_folds(self):
        data = data_prep.prepare_data(archive_with(indexed_records()))
        groups = partitions(data)

        self.assertEqual(
            groups,
            [
                [3, 5, 9, 18],
                [4, 6, 12, 25],
                [1, 7, 20, 21],
                [8, 10, 13, 24],
                [2, 14, 19, 22],
                [11, 15, 16, 17, 23],
            ],
        )
        # Each synthetic marker occurs exactly once across the holdout and CV folds.
        self.assertEqual(sorted(marker for group in groups for marker in group), list(range(1, 26)))

    def test_repeated_loads_and_file_reordering_preserve_membership(self):
        rows = indexed_records()
        original = data_prep.prepare_data(archive_with(rows))

        self.assertEqual(original, data_prep.prepare_data(archive_with(rows)))
        self.assertEqual(original, data_prep.prepare_data(archive_with(rows[::-1])))

    def test_feature_and_target_changes_preserve_membership(self):
        original = data_prep.prepare_data(archive_with(indexed_records()))
        changed = data_prep.prepare_data(
            archive_with(indexed_records(word_shift=25, target_shift=30))
        )

        self.assertNotEqual(original, changed)
        self.assertEqual(partitions(original), partitions(changed, word_shift=25))

    def test_assigns_all_identities_before_filtering_ineligible_rows(self):
        rows = indexed_records()
        original = partitions(data_prep.prepare_data(archive_with(rows)))
        rows[10] = record(b"11", word=b"110000", target=b"")  # Ineligible holdout case.
        rows[2] = record(b"3", word=b"30000", pseudoword=b"")  # Ineligible training case.

        filtered = partitions(data_prep.prepare_data(archive_with(rows)))

        self.assertEqual(filtered, [[i for i in group if i not in (3, 11)] for group in original])

    def test_in_memory_load_never_extracts_or_writes_files(self):
        source = archive_with(
            [record(b"9012")], {"../unexpected-record.dat": b"unused synthetic data"}
        )
        with (
            patch.object(ZipFile, "extract", side_effect=AssertionError("Unexpected extraction")),
            patch.object(
                ZipFile, "extractall", side_effect=AssertionError("Unexpected extraction")
            ),
            patch("builtins.open", side_effect=AssertionError("Unexpected disk I/O")),
            patch("io.open", side_effect=AssertionError("Unexpected disk I/O")),
        ):
            prepared = data_prep.prepare_data(source)

        self.assertEqual(prepared.summary()["eligible"], 1)
        self.assertNotIn("9012", repr(prepared))

    def test_cli_accepts_explicit_path_and_prints_only_aggregate_counts(self):
        prepared = data_prep.prepare_data(archive_with([record(b"9012")]))
        output = io.StringIO()
        with (
            patch("sys.argv", ["data_prep.py", "example.zip"]),
            patch.object(data_prep, "prepare_data", return_value=prepared) as load,
            redirect_stdout(output),
        ):
            data_prep.main()

        load.assert_called_once_with(Path("example.zip"))
        self.assertEqual(json.loads(output.getvalue()), prepared.summary())
