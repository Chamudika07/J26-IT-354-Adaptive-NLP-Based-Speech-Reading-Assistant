"""Prepare ECRI longitudinal examples in memory and report aggregate counts."""

import argparse
import csv
import io
import json
import re
from dataclasses import dataclass, field
from decimal import Decimal
from hashlib import sha256
from math import isfinite
from pathlib import Path
from typing import BinaryIO
from zipfile import BadZipFile, ZipFile
from zlib import error as ZipDecodeError

RAW_MEMBER = "data/ECRIRawData.csv"
PREDICTORS = ("Time=1.0 SAtoS",)
TARGET = "Time=2.0 SAtoS"
FOLD_COUNT = 5
HOLDOUT_PREFIX = b"ecri-satos-holdout-v1:"
CV_PREFIX = b"ecri-satos-cv-v1:"
_REQUIRED_FIELDS = {"StuID", "SchlID", "Time", "SAtoS", "Tx", "Wave"}
_TIME_POINTS = (1.0, 1.5, 2.0, 3.0)
_ARMS = ("0:C", "1:I")
_WAVES = ("Wave 1", "Wave 2")
_NUMBER = re.compile(r"[0-9]+(?:\.[0-9]+)?")


@dataclass(frozen=True, repr=False)
class Example:
    predictors: tuple[float]
    target: float


@dataclass
class _Coverage:
    schools: int = 0
    eligible_schools: set[int] = field(default_factory=set)
    arms: dict[str, int] = field(default_factory=lambda: dict.fromkeys(_ARMS, 0))
    waves: dict[str, int] = field(default_factory=lambda: dict.fromkeys(_WAVES, 0))

    def record(self, school: int, arm: str, wave: str) -> None:
        self.eligible_schools.add(school)
        self.arms[arm] += 1
        self.waves[wave] += 1

    def summary(self) -> dict[str, object]:
        return {
            "assigned_schools": self.schools,
            "eligible_schools": len(self.eligible_schools),
            "eligible_learners": sum(self.arms.values()),
            "eligible_by_arm": self.arms,
            "eligible_by_wave": self.waves,
            "coverage_complete": all(self.arms.values()) and all(self.waves.values()),
        }


@dataclass(frozen=True)
class PreparedData:
    training_folds: tuple[tuple[Example, ...], ...] = field(repr=False)
    holdout: tuple[Example, ...] = field(repr=False)
    summary: dict[str, object]


@dataclass(repr=False)
class _Student:
    school: int
    arm: str
    wave: str
    scores: dict[float, float | None] = field(default_factory=dict)


def _number(value: str, name: str) -> float:
    if _NUMBER.fullmatch(value):
        number = float(value)
        if isfinite(number):
            return number
    raise ValueError(f"Invalid numeric value in {name}.")


def _identifier(value: str, name: str) -> int:
    if re.fullmatch(r"[0-9]{1,12}(?:\.0+)?", value):
        identifier = int(value.split(".")[0])
        if identifier > 0:
            return identifier
    raise ValueError(f"Invalid identifier in {name}.")


def _parse_csv(stream: io.TextIOWrapper) -> tuple[int, dict[int, _Student]]:
    rows = csv.DictReader(stream, strict=True)
    headers = rows.fieldnames or []
    if len(set(headers)) != len(headers) or not _REQUIRED_FIELDS.issubset(headers):
        raise ValueError("Missing or duplicate required CSV fields.")
    students: dict[int, _Student] = {}
    count = 0
    for row in rows:
        count += 1
        if None in row or None in row.values():
            raise ValueError("CSV row width does not match its header.")
        learner = _identifier(row["StuID"], "StuID")
        school = _identifier(row["SchlID"], "SchlID")
        raw_time = row["Time"]
        if not _NUMBER.fullmatch(raw_time) or Decimal(raw_time) not in _TIME_POINTS:
            raise ValueError("Unsupported assessment time.")
        time = float(raw_time)
        arm, wave = row["Tx"], row["Wave"]
        if arm not in _ARMS or wave not in _WAVES:
            raise ValueError("Unsupported study arm or wave.")
        student = students.setdefault(learner, _Student(school, arm, wave))
        if student.school != school:
            raise ValueError("Inconsistent school assignment for a learner.")
        if (student.arm, student.wave) != (arm, wave):
            raise ValueError("Inconsistent study arm or wave for a learner.")
        if time in student.scores:
            raise ValueError("Duplicate student-time pair.")
        score = row["SAtoS"]
        student.scores[time] = _number(score, "SAtoS") if score != "" else None
    if not students:
        raise ValueError("The raw ECRI member contains no records.")
    return count, students


def _read_raw(source: Path | BinaryIO) -> tuple[int, dict[int, _Student]]:
    try:
        with ZipFile(source) as archive:
            members = [member for member in archive.infolist() if member.filename == RAW_MEMBER]
            if len(members) != 1:
                raise ValueError(f"Expected exactly one archive member named {RAW_MEMBER}.")
            if members[0].file_size > 8 * 1024 * 1024:
                raise ValueError("Raw ECRI member exceeds the supported size.")
            with (
                archive.open(members[0]) as member,
                io.TextIOWrapper(member, encoding="utf-8-sig", newline="") as stream,
            ):
                return _parse_csv(stream)
    except (BadZipFile, OSError, UnicodeError, RuntimeError, EOFError, ZipDecodeError, csv.Error):
        raise ValueError("Could not read the required ECRI ZIP member.") from None


def _school_partitions(schools: set[int]) -> dict[int, int | None]:
    def rank(school: int, prefix: bytes) -> tuple[bytes, int]:
        return sha256(prefix + str(school).encode("ascii")).digest(), school

    ranked = sorted(schools, key=lambda school: rank(school, HOLDOUT_PREFIX))
    cutoff = (len(ranked) + 4) // 5
    training = sorted(ranked[cutoff:], key=lambda school: rank(school, CV_PREFIX))
    return {
        **dict.fromkeys(ranked[:cutoff]),
        **{school: index % FOLD_COUNT for index, school in enumerate(training)},
    }


def prepare_data(source: Path | BinaryIO) -> PreparedData:
    """Read the archive, pair observed scores and freeze school membership in memory."""
    if isinstance(source, Path):
        source = source.resolve()
        if source.is_relative_to(Path(__file__).resolve().parents[2]):
            raise ValueError("Use an external ECRI ZIP path outside the repository.")
    row_count, students = _read_raw(source)
    assignments = _school_partitions({student.school for student in students.values()})
    training_folds: list[list[Example]] = [[] for _ in range(FOLD_COUNT)]
    holdout: list[Example] = []
    train_audit = _Coverage(sum(fold is not None for fold in assignments.values()))
    holdout_audit = _Coverage(len(assignments) - train_audit.schools)
    fold_audits = [
        _Coverage(sum(value == fold for value in assignments.values()))
        for fold in range(FOLD_COUNT)
    ]
    missing_baseline = missing_followup = missing_both = 0
    for _, student in sorted(students.items()):
        before = student.scores.get(1.0)
        after = student.scores.get(2.0)
        missing_baseline += before is None
        missing_followup += after is None
        missing_both += before is None and after is None
        if before is None or after is None:
            continue
        example = Example((before,), after)
        fold = assignments[student.school]
        if fold is None:
            holdout.append(example)
            holdout_audit.record(student.school, student.arm, student.wave)
        else:
            training_folds[fold].append(example)
            train_audit.record(student.school, student.arm, student.wave)
            fold_audits[fold].record(student.school, student.arm, student.wave)

    eligible = len(holdout) + sum(map(len, training_folds))
    return PreparedData(
        training_folds=tuple(tuple(fold) for fold in training_folds),
        holdout=tuple(holdout),
        summary={
            "raw_rows": row_count,
            "learners": len(students),
            "schools": len(assignments),
            "eligible_learners": eligible,
            "excluded_learners": len(students) - eligible,
            "missing_baseline": missing_baseline,
            "missing_followup": missing_followup,
            "missing_both": missing_both,
            "outer_training": train_audit.summary(),
            "outer_holdout": holdout_audit.summary(),
            "validation_folds": [audit.summary() for audit in fold_audits],
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Path to the external ECRI ZIP archive")
    args = parser.parse_args()
    try:
        data = prepare_data(args.archive)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(data.summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
