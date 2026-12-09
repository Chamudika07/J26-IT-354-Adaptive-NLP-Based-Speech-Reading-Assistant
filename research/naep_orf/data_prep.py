"""Prepare the public NAEP ORF release in memory and report aggregate counts."""

import argparse
import json
import re
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from typing import BinaryIO
from zipfile import BadZipFile, ZipFile
from zlib import error as ZipDecodeError

DATA_MEMBER = "Y49ORFP/Data/OF49NT1ATP.dat"
SAS_MEMBER = "Y49ORFP/SAS/OF49NT1ATP.sas"
STATA_MEMBER = "Y49ORFP/Stata/OF49NT1ATP.dct"
RECORD_WIDTH = 746
CASE_ID_WIDTH = 4
FOLD_COUNT = 5
HOLDOUT_PREFIX = b"naep-orf55-holdout-v1:"
CV_PREFIX = b"naep-orf55-cv-v1:"

PREDICTORS = ("WLISTCPM", "PLISTCPM")
TARGET = "PWCPM"
# Each layout entry is (first byte, last byte, implied decimal places).
_FIELDS = {
    "CASEID": (1, 4, 0),
    "WLISTCPM": (698, 706, 4),
    "PLISTCPM": (707, 715, 4),
    "PWCPM": (734, 742, 4),
}


@dataclass(frozen=True)
class Example:
    predictors: tuple[float, float] = field(repr=False)
    target: float = field(repr=False)


@dataclass(frozen=True)
class PreparedData:
    row_count: int
    missing_predictor_rows: int
    missing_target_rows: int
    training_folds: tuple[tuple[Example, ...], ...] = field(repr=False)
    test: tuple[Example, ...] = field(repr=False)

    def summary(self) -> dict[str, int | list[int]]:
        fold_counts = [len(fold) for fold in self.training_folds]
        train_count = sum(fold_counts)
        test_count = len(self.test)
        eligible = train_count + test_count
        return {
            "rows": self.row_count,
            "eligible": eligible,
            "ineligible": self.row_count - eligible,
            "missing_predictor_rows": self.missing_predictor_rows,
            "missing_target_rows": self.missing_target_rows,
            "train": train_count,
            "test": test_count,
            "folds": fold_counts,
        }


def _read_member(archive: ZipFile, name: str, max_bytes: int) -> bytes:
    matches = [entry for entry in archive.infolist() if entry.filename == name]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one NAEP archive member at {name}.")
    entry = matches[0]
    if entry.file_size > max_bytes:
        raise ValueError(f"NAEP archive member {name} exceeds the supported size.")
    return archive.read(entry)


def _check_layout(sas: str, stata: str) -> None:
    sas_input = re.search(r"^\s*INPUT\b([^;]+);", sas, re.IGNORECASE | re.MULTILINE)
    if sas_input is None:
        raise ValueError("The NAEP SAS layout has no INPUT declaration.")

    for name, (first, last, places) in _FIELDS.items():
        sas_matches = re.findall(
            rf"\b{name}[ \t]+(\d+)\s*-\s*(\d+)(?:[ \t]+\.(\d+))?",
            sas_input[1],
            re.IGNORECASE,
        )
        stata_matches = re.findall(
            rf"^[ \t]*_column\([ \t]*(\d+)\)[ \t]+\w+[ \t]+{name}[ \t]+"
            r"%(\d+)(?:\.\d+)?[fg]\b",
            stata,
            re.IGNORECASE | re.MULTILINE,
        )
        sas_positions = [
            (int(start), int(end), int(scale or 0)) for start, end, scale in sas_matches
        ]
        stata_positions = [(int(start), int(width)) for start, width in stata_matches]
        expected_width = last - first + 1
        if sas_positions != [(first, last, places)] or stata_positions != [(first, expected_width)]:
            raise ValueError(f"The NAEP layouts do not match the required {name} definition.")


def _read_records(source: Path | BinaryIO) -> list[bytes]:
    try:
        with ZipFile(source, "r") as archive:
            sas = _read_member(archive, SAS_MEMBER, 64 * 1024).decode("ascii")
            stata = _read_member(archive, STATA_MEMBER, 64 * 1024).decode("ascii")
            _check_layout(sas, stata)
            # At most 10,000 distinct four-digit identities, allowing CRLF.
            max_data_bytes = 10**CASE_ID_WIDTH * (RECORD_WIDTH + 2)
            return _read_member(archive, DATA_MEMBER, max_data_bytes).splitlines()
    except (BadZipFile, OSError, UnicodeError, RuntimeError, EOFError, ZipDecodeError):
        raise ValueError("Could not read the required members of the NAEP ZIP.") from None


def _read_digits(record: bytes, name: str, number: int) -> bytes:
    first, last, _ = _FIELDS[name]
    value = record[first - 1 : last].strip(b" ")
    if value and not value.isdigit():
        raise ValueError(f"Record {number} has an invalid {name} field.")
    return value


def _read_rate(record: bytes, name: str, number: int) -> float | None:
    digits = _read_digits(record, name, number)
    return int(digits) / 10 ** _FIELDS[name][2] if digits else None


def _rank_key(case_id: str, prefix: bytes) -> tuple[bytes, str]:
    return sha256(prefix + case_id.encode("ascii")).digest(), case_id


def prepare_data(source: Path | BinaryIO) -> PreparedData:
    """Read the expected ZIP members and partition complete examples without exporting IDs."""
    records = _read_records(source)
    if not records:
        raise ValueError("The NAEP data member has no records.")

    by_id: dict[str, tuple[int, bytes]] = {}
    for number, record in enumerate(records, start=1):
        if len(record) != RECORD_WIDTH:
            raise ValueError(f"Record {number} must be {RECORD_WIDTH} bytes wide.")
        digits = _read_digits(record, "CASEID", number)
        if not digits:
            raise ValueError(f"Record {number} has an unavailable CASEID.")
        case_id = digits.decode("ascii").zfill(CASE_ID_WIDTH)
        if case_id in by_id:
            raise ValueError(f"Record {number} repeats a CASEID.")
        by_id[case_id] = number, record

    holdout_rank = sorted(by_id, key=lambda case_id: _rank_key(case_id, HOLDOUT_PREFIX))
    cutoff = len(holdout_rank) // 5
    training_rank = sorted(holdout_rank[cutoff:], key=lambda case_id: _rank_key(case_id, CV_PREFIX))
    fold_by_id = {case_id: rank % FOLD_COUNT for rank, case_id in enumerate(training_rank)}

    training_folds: list[list[Example]] = [[] for _ in range(FOLD_COUNT)]
    test: list[Example] = []
    missing_predictor_rows = missing_target_rows = 0
    for case_id in sorted(by_id):
        number, record = by_id[case_id]
        word = _read_rate(record, PREDICTORS[0], number)
        pseudoword = _read_rate(record, PREDICTORS[1], number)
        target = _read_rate(record, TARGET, number)
        missing_predictor_rows += word is None or pseudoword is None
        missing_target_rows += target is None
        if word is None or pseudoword is None or target is None:
            continue

        example = Example((word, pseudoword), target)
        fold = fold_by_id.get(case_id)
        if fold is None:
            test.append(example)
        else:
            training_folds[fold].append(example)

    return PreparedData(
        row_count=len(records),
        missing_predictor_rows=missing_predictor_rows,
        missing_target_rows=missing_target_rows,
        training_folds=tuple(tuple(fold) for fold in training_folds),
        test=tuple(test),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Path to the external y49orfp.zip archive")
    args = parser.parse_args()
    try:
        data = prepare_data(args.archive)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(data.summary(), indent=2))


if __name__ == "__main__":
    main()
