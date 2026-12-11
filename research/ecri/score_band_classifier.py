"""Evaluate a fixed Decision Tree on the five ECRI outer-training school folds."""

import argparse
import csv
import io
import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from hashlib import sha256
from math import isfinite
from pathlib import Path
from statistics import fmean
from typing import Literal, TypedDict
from zipfile import ZipFile

from sklearn.tree import DecisionTreeClassifier  # type: ignore[import-untyped]

from research.ecri import data_prep

BANDS = ("LOWER", "MIDDLE", "UPPER")
_CLASS_IDS = tuple(range(len(BANDS)))


class _TreeParams(TypedDict):
    max_depth: int
    min_samples_leaf: int
    random_state: int
    criterion: Literal["gini"]


TREE_PARAMS: _TreeParams = {
    "max_depth": 3,
    "min_samples_leaf": 50,
    "random_state": 42,
    "criterion": "gini",
}
_ARCHIVE_SHA256 = "485a2d2954bc4bbc210b5e1ae391de2a47eb69c2906f33702088e6faffad358d"
_EXPECTED_FOLD_COUNTS = ((1000, 7), (827, 7), (855, 7), (849, 7), (929, 7))


@dataclass(frozen=True, repr=False)
class _Learner:
    learner: int
    school: int
    example: data_prep.Example


_Folds = tuple[tuple[_Learner, ...], ...]
_Matrix = tuple[tuple[int, ...], ...]


@dataclass(frozen=True)
class ClassMetrics:
    precision: float
    recall: float
    f1: float


@dataclass(frozen=True)
class Metrics:
    confusion_matrix: _Matrix
    per_class: tuple[ClassMetrics, ...]
    macro_f1: float
    balanced_accuracy: float


@dataclass(frozen=True)
class FoldReport:
    fold: int
    cut_points: tuple[float, float]
    fitting_counts: tuple[int, ...]
    validation_counts: tuple[int, ...]
    fitting_schools: int
    validation_schools: int
    majority_band: str
    majority: Metrics
    tree: Metrics
    depth: int
    leaves: int


@dataclass(frozen=True)
class Report:
    class_order: tuple[str, ...]
    tree_parameters: _TreeParams
    learners: int
    schools: int
    folds: tuple[FoldReport, ...]
    pooled_majority: Metrics
    pooled_tree: Metrics


def _training_folds(archive_bytes: bytes) -> _Folds:
    with ZipFile(io.BytesIO(archive_bytes)) as archive:
        members = [entry for entry in archive.infolist() if entry.filename == data_prep.RAW_MEMBER]
        if len(members) != 1 or members[0].file_size > 8 * 1024 * 1024:
            raise ValueError("Expected one supported raw ECRI member.")

        # Only school IDs from the complete roster determine the already frozen assignment.
        with io.TextIOWrapper(archive.open(members[0]), encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            headers = next(reader, [])
            if len(set(headers)) != len(headers) or not data_prep._REQUIRED_FIELDS.issubset(
                headers
            ):
                raise ValueError("Missing or duplicate required CSV fields.")
            school_column = headers.index("SchlID")
            schools = set()
            for row in reader:
                if len(row) != len(headers):
                    raise ValueError("CSV row width does not match its header.")
                schools.add(data_prep._identifier(row[school_column], "SchlID"))
        assignment = data_prep._school_partitions(schools)

        # Discard reserved-school rows before the committed assessment parser sees them.
        with (
            io.BytesIO() as buffer,
            io.TextIOWrapper(buffer, encoding="utf-8", newline="") as selected,
        ):
            writer = csv.writer(selected)
            writer.writerow(headers)
            with io.TextIOWrapper(
                archive.open(members[0]), encoding="utf-8-sig", newline=""
            ) as stream:
                reader = csv.reader(stream, strict=True)
                next(reader)
                for row in reader:
                    school = data_prep._identifier(row[school_column], "SchlID")
                    if assignment[school] is not None:
                        writer.writerow(row)
            selected.seek(0)
            _, students = data_prep._parse_csv(selected)

    folds: list[list[_Learner]] = [[] for _ in range(data_prep.FOLD_COUNT)]
    for learner, record in sorted(students.items()):
        fold = assignment[record.school]
        if fold is None:
            raise ValueError("Reserved school reached the assessment parser.")
        baseline, outcome = record.scores.get(1.0), record.scores.get(2.0)
        if baseline is not None and outcome is not None:
            folds[fold].append(
                _Learner(learner, record.school, data_prep.Example((baseline,), outcome))
            )
    return tuple(tuple(fold) for fold in folds)


def _cut_points(fitting_outcomes: Iterable[float]) -> tuple[float, float]:
    ordered = sorted(fitting_outcomes)
    n = len(ordered)
    if not ordered:
        raise ValueError("Missing fitting outcomes.")
    return ordered[(n + 2) // 3 - 1], ordered[(2 * n + 2) // 3 - 1]


def _band(outcome: float, cuts: tuple[float, float]) -> int:
    lower, upper = cuts
    return int(outcome > lower) + int(outcome > upper)


def _counts(labels: list[int]) -> tuple[int, ...]:
    return tuple(labels.count(label) for label in _CLASS_IDS)


def _confusion(actual: list[int], predicted: list[int]) -> _Matrix:
    matrix = [[0] * len(BANDS) for _ in BANDS]
    for truth, prediction in zip(actual, predicted, strict=True):
        matrix[truth][prediction] += 1
    return tuple(tuple(row) for row in matrix)


def _metrics(matrix: _Matrix) -> Metrics:
    per_class = []
    for label in _CLASS_IDS:
        correct = matrix[label][label]
        actual = sum(matrix[label])
        predicted = sum(row[label] for row in matrix)
        per_class.append(
            ClassMetrics(
                precision=correct / predicted if predicted else 0.0,
                recall=correct / actual if actual else 0.0,
                f1=2 * correct / (actual + predicted) if actual + predicted else 0.0,
            )
        )
    return Metrics(
        matrix,
        tuple(per_class),
        fmean(item.f1 for item in per_class),
        fmean(item.recall for item in per_class),
    )


def _pooled(metrics: Iterable[Metrics]) -> Metrics:
    matrices = [item.confusion_matrix for item in metrics]
    return _metrics(
        tuple(tuple(sum(m[i][j] for m in matrices) for j in _CLASS_IDS) for i in _CLASS_IDS)
    )


def _check_folds(folds: _Folds) -> int:
    if len(folds) != data_prep.FOLD_COUNT or not all(folds):
        raise ValueError("Expected five nonempty outer-training folds.")
    learners: set[int] = set()
    schools: set[int] = set()
    for fold in folds:
        fold_schools = {row.school for row in fold}
        if schools & fold_schools:
            raise ValueError("School overlap across validation folds.")
        schools.update(fold_schools)
        for row in fold:
            if row.learner in learners:
                raise ValueError("Learner overlap or duplicate across validation folds.")
            learners.add(row.learner)
            example = row.example
            if len(example.predictors) != 1:
                raise ValueError("Expected exactly one baseline SAtoS predictor.")
            if not isfinite(example.predictors[0]) or not isfinite(example.target):
                raise ValueError("Baseline and outcome scores must be finite.")
    return len(schools)


def cross_validate(folds: _Folds) -> Report:
    schools = _check_folds(folds)
    folds = tuple(tuple(sorted(fold, key=lambda row: row.learner)) for fold in folds)
    reports = []
    for i, validation in enumerate(folds):
        fitting = tuple(row for j, fold in enumerate(folds) if j != i for row in fold)
        cuts = _cut_points(row.example.target for row in fitting)
        fitting_labels = [_band(row.example.target, cuts) for row in fitting]
        fitting_counts = _counts(fitting_labels)
        if not all(fitting_counts):
            raise ValueError("Fitting fold lacks at least one score band.")
        majority = max(_CLASS_IDS, key=fitting_counts.__getitem__)
        tree = DecisionTreeClassifier(**TREE_PARAMS)
        tree.fit([list(row.example.predictors) for row in fitting], fitting_labels)
        predicted = tree.predict([list(row.example.predictors) for row in validation]).tolist()
        actual = [_band(row.example.target, cuts) for row in validation]
        validation_counts = _counts(actual)
        if not all(validation_counts):
            raise ValueError("Validation fold lacks at least one score band.")
        validation_schools = len({row.school for row in validation})
        reports.append(
            FoldReport(
                fold=i + 1,
                cut_points=cuts,
                fitting_counts=fitting_counts,
                validation_counts=validation_counts,
                fitting_schools=schools - validation_schools,
                validation_schools=validation_schools,
                majority_band=BANDS[majority],
                majority=_metrics(_confusion(actual, [majority] * len(actual))),
                tree=_metrics(_confusion(actual, predicted)),
                depth=int(tree.get_depth()),
                leaves=int(tree.get_n_leaves()),
            )
        )
    return Report(
        BANDS,
        TREE_PARAMS.copy(),
        sum(map(len, folds)),
        schools,
        tuple(reports),
        _pooled(report.majority for report in reports),
        _pooled(report.tree for report in reports),
    )


def run_archive(path: Path) -> Report:
    path = path.resolve()
    if path.is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("Use an external ECRI ZIP path outside the repository.")
    archive = path.read_bytes()
    if sha256(archive).hexdigest() != _ARCHIVE_SHA256:
        raise ValueError("ECRI archive checksum does not match the frozen release.")
    folds = _training_folds(archive)
    counts = tuple((len(fold), len({row.school for row in fold})) for fold in folds)
    if counts != _EXPECTED_FOLD_COUNTS:
        raise ValueError("Outer-training folds do not match the frozen counts.")
    return cross_validate(folds)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Path to the verified external ECRI ZIP")
    args = parser.parse_args()
    try:
        report = run_archive(args.archive)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(asdict(report), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
