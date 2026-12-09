"""Evaluate the frozen NAEP mean baseline and OLS once on the outer holdout.

Use one invocation for the audited release. Output consists of aggregate counts
and MAE and RMSE rounded to two decimal places in correct words per minute.
NCES imputation preceded splitting. These retrospective errors on the released
file provide no prospective, survey, or adaptive-support effectiveness estimate.
"""

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import BinaryIO

import numpy as np

from research.naep_orf.data_prep import PREDICTORS, Example, PreparedData, prepare_data
from research.naep_orf.experiment import (
    Comparison,
    FloatArray,
    Metrics,
    _fit_linear_regression,
    _fold_arrays,
    _metrics,
    _with_intercept,
)

# Published Step 5.8 training-only pooled errors, fixed before holdout scoring.
FROZEN_TRAINING_CV = Comparison(Metrics(28.87, 35.66), Metrics(18.44, 23.38))
REPORT_DECIMALS = 2


@dataclass(frozen=True)
class HoldoutResult:
    training_count: int
    holdout_count: int
    holdout: Comparison
    training_cv_pooled_oof: Comparison = FROZEN_TRAINING_CV


def _rounded_errors(errors: FloatArray) -> Metrics:
    scores = _metrics(errors)
    return Metrics(round(scores.mae, REPORT_DECIMALS), round(scores.rmse, REPORT_DECIMALS))


def _score_holdout(
    holdout: tuple[Example, ...], baseline: float, ols_predictions: FloatArray
) -> Comparison:
    targets = np.asarray([example.target for example in holdout], dtype=np.float64)
    if targets.shape != (len(holdout),) or not np.isfinite(targets).all() or (targets < 0).any():
        raise ValueError("Holdout targets must be finite nonnegative scalars.")
    return Comparison(
        _rounded_errors(targets - baseline), _rounded_errors(targets - ols_predictions)
    )


def evaluate_holdout(data: PreparedData) -> HoldoutResult:
    """Fit on all eligible training cases, then predict and score the fixed holdout."""
    training = tuple(example for fold in data.training_folds for example in fold)
    if len(training) < len(PREDICTORS) + 1 or not data.test:
        raise ValueError("Expected at least three eligible training cases and a nonempty holdout.")

    train_x, train_y = _fold_arrays(training)
    baseline = float(train_y.mean())
    coefficients = _fit_linear_regression(train_x, train_y)

    holdout_x = np.asarray([example.predictors for example in data.test], dtype=np.float64)
    if holdout_x.shape != (len(data.test), len(PREDICTORS)):
        raise ValueError("Each holdout case must have exactly two predictor values.")
    if not np.isfinite(holdout_x).all() or (holdout_x < 0).any():
        raise ValueError("Holdout predictors must be finite and nonnegative.")
    ols_predictions = _with_intercept(holdout_x) @ coefficients

    return HoldoutResult(
        training_count=len(training),
        holdout_count=len(data.test),
        holdout=_score_holdout(data.test, baseline, ols_predictions),
    )


def run_archive(source: Path | BinaryIO) -> HoldoutResult:
    return evaluate_holdout(prepare_data(source))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Path to the external y49orfp.zip archive")
    args = parser.parse_args()
    try:
        report = json.dumps(asdict(run_archive(args.archive)), indent=2, allow_nan=False)
    except (ValueError, np.linalg.LinAlgError) as exc:
        parser.error(str(exc))
    print(report)


if __name__ == "__main__":
    main()
