"""Compare two models on the five NAEP training folds using NumPy.

MAE is mean absolute error and RMSE is root mean squared error, both in correct
words per minute. Pooled metrics use each out-of-fold residual once. They are
descriptive errors on the released data and carry no survey inference.
"""

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import BinaryIO

import numpy as np
from numpy.typing import NDArray

from research.naep_orf.data_prep import FOLD_COUNT, PREDICTORS, Example, prepare_data

FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class Metrics:
    mae: float
    rmse: float


@dataclass(frozen=True)
class Comparison:
    mean_baseline: Metrics
    linear_regression: Metrics


@dataclass(frozen=True)
class FoldResult:
    fold: int
    train_count: int
    validation_count: int
    metrics: Comparison


@dataclass(frozen=True)
class CrossValidationResult:
    training_count: int
    folds: tuple[FoldResult, ...]
    pooled_oof: Comparison


def _fold_arrays(fold: tuple[Example, ...]) -> tuple[FloatArray, FloatArray]:
    predictors = np.asarray([example.predictors for example in fold], dtype=np.float64)
    targets = np.asarray([example.target for example in fold], dtype=np.float64)
    if predictors.shape != (len(fold), len(PREDICTORS)) or targets.shape != (len(fold),):
        raise ValueError("Each example must have two predictor values and one target value.")
    if not (np.isfinite(predictors).all() and np.isfinite(targets).all()):
        raise ValueError("Predictors and targets must be finite.")
    if (predictors < 0).any() or (targets < 0).any():
        raise ValueError("Predictors and targets must be nonnegative.")
    return predictors, targets


def _with_intercept(predictors: FloatArray) -> FloatArray:
    return np.column_stack((np.ones(len(predictors)), predictors))


def _fit_linear_regression(predictors: FloatArray, targets: FloatArray) -> FloatArray:
    design = _with_intercept(predictors)
    coefficients, _, rank, _ = np.linalg.lstsq(design, targets, rcond=None)
    if rank != design.shape[1]:
        raise ValueError("Each training split must identify the intercept and both OLS slopes.")
    return np.asarray(coefficients, dtype=np.float64)


def _metrics(errors: FloatArray) -> Metrics:
    return Metrics(mae=float(np.abs(errors).mean()), rmse=float(np.sqrt(np.square(errors).mean())))


def evaluate_training_folds(
    training_folds: tuple[tuple[Example, ...], ...],
) -> CrossValidationResult:
    """Fit on four folds at a time and pool residuals over the five validation folds."""
    if len(training_folds) != FOLD_COUNT or not all(training_folds):
        raise ValueError(f"Expected exactly {FOLD_COUNT} nonempty training folds.")

    arrays = tuple(_fold_arrays(fold) for fold in training_folds)
    results: list[FoldResult] = []
    baseline_oof: list[FloatArray] = []
    regression_oof: list[FloatArray] = []
    for fold, (validation_x, validation_y) in enumerate(arrays):
        train = arrays[:fold] + arrays[fold + 1 :]
        train_x = np.concatenate([predictors for predictors, _ in train])
        train_y = np.concatenate([targets for _, targets in train])
        baseline_errors = validation_y - train_y.mean()
        coefficients = _fit_linear_regression(train_x, train_y)
        regression_errors = validation_y - _with_intercept(validation_x) @ coefficients

        results.append(
            FoldResult(
                fold=fold,
                train_count=len(train_y),
                validation_count=len(validation_y),
                metrics=Comparison(_metrics(baseline_errors), _metrics(regression_errors)),
            )
        )
        baseline_oof.append(baseline_errors)
        regression_oof.append(regression_errors)

    return CrossValidationResult(
        training_count=sum(result.validation_count for result in results),
        folds=tuple(results),
        pooled_oof=Comparison(
            _metrics(np.concatenate(baseline_oof)),
            _metrics(np.concatenate(regression_oof)),
        ),
    )


def run_archive(source: Path | BinaryIO) -> CrossValidationResult:
    """Use the committed preparation pipeline and pass only its training folds to CV."""
    return evaluate_training_folds(prepare_data(source).training_folds)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Path to the external y49orfp.zip archive")
    args = parser.parse_args()
    try:
        result = run_archive(args.archive)
        summary = json.dumps(asdict(result), indent=2, allow_nan=False)
    except (ValueError, np.linalg.LinAlgError) as exc:
        parser.error(str(exc))
    print(summary)


if __name__ == "__main__":
    main()
