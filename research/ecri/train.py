"""Fit two ECRI score forecasts using only the frozen outer-training folds."""

import argparse
import json
from dataclasses import asdict, dataclass
from math import fsum, isfinite, sqrt
from pathlib import Path
from statistics import fmean

from research.ecri import data_prep


@dataclass(frozen=True)
class LinearFit:
    intercept: float
    slope: float

    def predict(self, baseline_satos: float) -> float:
        return self.intercept + self.slope * baseline_satos


@dataclass(frozen=True)
class Metrics:
    mae: float
    rmse: float


@dataclass(frozen=True)
class FoldResult:
    fold: int
    fit_learners: int
    fit_schools: int
    validation_learners: int
    validation_schools: int
    mean_baseline: Metrics
    ols: Metrics


@dataclass(frozen=True)
class Improvement:
    absolute: float
    percent: float | None


@dataclass(frozen=True)
class TrainingReport:
    training_learners: int
    training_schools: int
    folds: tuple[FoldResult, ...]
    mean_baseline: Metrics
    ols: Metrics
    mae_improvement: Improvement
    rmse_improvement: Improvement
    final_ols: LinearFit


def _fit_ols(examples: tuple[data_prep.Example, ...]) -> LinearFit:
    if len(examples) < 2:
        raise ValueError("OLS requires at least two fitting examples.")
    x_mean = fmean(example.predictors[0] for example in examples)
    y_mean = fmean(example.target for example in examples)
    sxx = fsum((example.predictors[0] - x_mean) ** 2 for example in examples)
    if sxx == 0:
        raise ValueError("OLS slope is undefined for a constant baseline predictor.")
    sxy = fsum((example.predictors[0] - x_mean) * (example.target - y_mean) for example in examples)
    slope = sxy / sxx
    return LinearFit(y_mean - slope * x_mean, slope)


def _metrics(errors: list[float]) -> Metrics:
    count = len(errors)
    return Metrics(
        fsum(abs(error) for error in errors) / count,
        sqrt(fsum(error * error for error in errors) / count),
    )


def _improvement(baseline: float, ols: float) -> Improvement:
    change = baseline - ols
    return Improvement(change, (change / baseline) * 100 if baseline else None)


def cross_validate(
    folds: tuple[tuple[data_prep.Example, ...], ...], school_counts: tuple[int, ...]
) -> TrainingReport:
    """Fit only on the supplied training folds and return aggregate results."""
    if len(folds) != data_prep.FOLD_COUNT or len(school_counts) != len(folds):
        raise ValueError("Expected all five training-only folds and school counts.")
    for fold, schools in zip(folds, school_counts, strict=True):
        if not 0 < schools <= len(fold):
            raise ValueError("Each validation fold needs eligible schools and learners.")
        for example in fold:
            if len(example.predictors) != 1:
                raise ValueError("Expected exactly one baseline SAtoS predictor.")
            if not isfinite(example.predictors[0]) or not isfinite(example.target):
                raise ValueError("Expected finite baseline and outcome scores.")

    results: list[FoldResult] = []
    baseline_oof: list[float] = []
    ols_oof: list[float] = []
    training_schools = sum(school_counts)
    for index, validation in enumerate(folds):
        fit = tuple(example for i, fold in enumerate(folds) if i != index for example in fold)
        mean = fmean(example.target for example in fit)
        ols = _fit_ols(fit)
        baseline_errors = [mean - example.target for example in validation]
        ols_errors = [ols.predict(example.predictors[0]) - example.target for example in validation]
        baseline_oof.extend(baseline_errors)
        ols_oof.extend(ols_errors)
        results.append(
            FoldResult(
                fold=index + 1,
                fit_learners=len(fit),
                fit_schools=training_schools - school_counts[index],
                validation_learners=len(validation),
                validation_schools=school_counts[index],
                mean_baseline=_metrics(baseline_errors),
                ols=_metrics(ols_errors),
            )
        )

    baseline_metrics = _metrics(baseline_oof)
    ols_metrics = _metrics(ols_oof)
    return TrainingReport(
        training_learners=len(ols_oof),
        training_schools=training_schools,
        folds=tuple(results),
        mean_baseline=baseline_metrics,
        ols=ols_metrics,
        mae_improvement=_improvement(baseline_metrics.mae, ols_metrics.mae),
        rmse_improvement=_improvement(baseline_metrics.rmse, ols_metrics.rmse),
        final_ols=_fit_ols(tuple(example for fold in folds for example in fold)),
    )


def run_archive(source: Path) -> TrainingReport:
    """Reuse the preparation interface and pass only its training view to fitting."""
    prepared = data_prep.prepare_data(source)
    folds = prepared.training_folds
    coverage = prepared.summary.get("validation_folds")
    if not isinstance(coverage, list) or len(coverage) != len(folds):
        raise ValueError("Missing training fold coverage.")
    school_counts: list[int] = []
    for fold, audit in zip(folds, coverage, strict=True):
        if not isinstance(audit, dict):
            raise ValueError("Malformed training fold coverage.")
        schools = audit.get("eligible_schools")
        if type(schools) is not int or audit.get("eligible_learners") != len(fold):
            raise ValueError("Training fold counts do not match the prepared data.")
        school_counts.append(schools)
    return cross_validate(folds, tuple(school_counts))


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
