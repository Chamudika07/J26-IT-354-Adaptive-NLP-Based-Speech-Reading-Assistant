"""Evaluate the frozen ECRI mean baseline and OLS on the reserved schools."""

import argparse
import io
import json
from dataclasses import asdict, dataclass
from hashlib import sha256
from math import isclose, isfinite
from pathlib import Path
from statistics import fmean

from research.ecri import data_prep, train

_ARCHIVE_SHA256 = "485a2d2954bc4bbc210b5e1ae391de2a47eb69c2906f33702088e6faffad358d"
_FROZEN_OLS = train.LinearFit(278.67577446, 0.56732802)
_TRAINING_COUNTS = (4460, 35)
_HOLDOUT_COUNTS = (1258, 9)


@dataclass(repr=False)
class _Membership:
    learners: set[int]
    schools: set[int]


@dataclass(frozen=True)
class HoldoutReport:
    training_learners: int
    training_schools: int
    holdout_learners: int
    holdout_schools: int
    learner_overlap: int
    school_overlap: int
    mean_baseline: train.Metrics
    ols: train.Metrics
    mae_improvement: train.Improvement
    rmse_improvement: train.Improvement
    final_ols: train.LinearFit


def _audit_membership(archive: bytes) -> tuple[_Membership, _Membership]:
    # The committed prepared examples intentionally omit identities. Reuse the
    # same reader and frozen assignment to check groups before fitting.
    _, students = data_prep._read_raw(io.BytesIO(archive))
    assignments = data_prep._school_partitions({student.school for student in students.values()})
    training = _Membership(set(), set())
    holdout = _Membership(set(), set())
    for learner, student in students.items():
        if student.scores.get(1.0) is None or student.scores.get(2.0) is None:
            continue
        group = holdout if assignments[student.school] is None else training
        group.learners.add(learner)
        group.schools.add(student.school)
    return training, holdout


def _predictor(example: data_prep.Example) -> float:
    if len(example.predictors) != 1:
        raise ValueError("Expected exactly one baseline SAtoS predictor.")
    (value,) = example.predictors
    if not isfinite(value) or not isfinite(example.target):
        raise ValueError("Expected finite baseline and outcome scores.")
    return value


def _evaluate(
    training: tuple[data_prep.Example, ...],
    holdout: tuple[data_prep.Example, ...],
    training_membership: _Membership,
    holdout_membership: _Membership,
    *,
    expected_fit: train.LinearFit | None = None,
) -> HoldoutReport:
    for examples, membership in ((training, training_membership), (holdout, holdout_membership)):
        if len(examples) != len(membership.learners) or not 0 < len(membership.schools) <= len(
            examples
        ):
            raise ValueError("Evaluation partition counts do not match eligible membership.")
    if training_membership.learners & holdout_membership.learners:
        raise ValueError("Learner overlap across the outer split.")
    if training_membership.schools & holdout_membership.schools:
        raise ValueError("School overlap across the outer split.")

    for example in training:
        _predictor(example)
    mean = fmean(example.target for example in training)
    fit = train._fit_ols(training)
    if expected_fit is not None and not (
        isclose(fit.intercept, expected_fit.intercept, rel_tol=0.0, abs_tol=5e-9)
        and isclose(fit.slope, expected_fit.slope, rel_tol=0.0, abs_tol=5e-9)
    ):
        raise ValueError("Training-only OLS coefficients do not match the frozen specification.")

    mean_errors: list[float] = []
    ols_errors: list[float] = []
    for example in holdout:
        predicted = fit.predict(_predictor(example))
        mean_errors.append(mean - example.target)
        ols_errors.append(predicted - example.target)

    baseline = train._metrics(mean_errors)
    ols = train._metrics(ols_errors)
    return HoldoutReport(
        training_learners=len(training),
        training_schools=len(training_membership.schools),
        holdout_learners=len(holdout),
        holdout_schools=len(holdout_membership.schools),
        learner_overlap=0,
        school_overlap=0,
        mean_baseline=baseline,
        ols=ols,
        mae_improvement=train._improvement(baseline.mae, ols.mae),
        rmse_improvement=train._improvement(baseline.rmse, ols.rmse),
        final_ols=fit,
    )


def run_archive(source: Path) -> HoldoutReport:
    source = source.resolve()
    if source.is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("Use an external ECRI ZIP path outside the repository.")
    try:
        archive = source.read_bytes()
    except OSError:
        raise ValueError("Could not read the external ECRI ZIP.") from None
    if sha256(archive).hexdigest() != _ARCHIVE_SHA256:
        raise ValueError("ECRI archive checksum does not match the frozen release.")
    prepared = data_prep.prepare_data(io.BytesIO(archive))
    training, holdout = _audit_membership(archive)
    if (
        len(prepared.training_folds) != data_prep.FOLD_COUNT
        or (len(training.learners), len(training.schools)) != _TRAINING_COUNTS
        or (len(holdout.learners), len(holdout.schools)) != _HOLDOUT_COUNTS
    ):
        raise ValueError("The prepared data does not match the frozen outer split.")
    return _evaluate(
        tuple(example for fold in prepared.training_folds for example in fold),
        prepared.holdout,
        training,
        holdout,
        expected_fit=_FROZEN_OLS,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Path to the verified external ECRI ZIP")
    args = parser.parse_args()
    try:
        report = run_archive(args.archive)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(asdict(report), indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
