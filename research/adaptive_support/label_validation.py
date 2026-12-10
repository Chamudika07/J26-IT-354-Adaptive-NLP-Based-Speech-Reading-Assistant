"""Validate proposed support labels in memory without fitting or exporting data."""

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from math import isfinite
from typing import Literal

Target = Literal["low", "medium", "high"]
RatingDecision = Literal["low", "medium", "high", "insufficient_evidence"]
ReviewStatus = Literal["pending", "agreed", "adjudicated", "unresolved"]

TARGETS: tuple[Target, ...] = ("low", "medium", "high")
_INTEGER_FIELDS = (
    "words_attempted",
    "words_correct",
    "target_word_count",
    "active_duration_ms",
    "total_duration_ms",
    "hesitation_count",
    "pause_count",
    "total_pause_duration_ms",
    "replay_count",
)
PREDICTOR_FIELDS = (
    *_INTEGER_FIELDS,
    "reading_accuracy",
    "reading_fluency_wpm",
    "hesitation_rate_per_word",
)


@dataclass(frozen=True, repr=False)
class Measurement:
    value: int | float | None
    available_at: datetime


@dataclass(frozen=True, repr=False)
class PriorSession:
    finalized_at: datetime
    measurements: Mapping[str, Measurement]


@dataclass(frozen=True, repr=False)
class Rating:
    rater_pseudonym: str
    decision: RatingDecision
    rubric_version: str
    packet_version: str
    provenance: str


@dataclass(frozen=True, repr=False)
class Review:
    status: ReviewStatus
    target: Target | None = None
    adjudicator_pseudonym: str | None = None


@dataclass(frozen=True, repr=False)
class LabelingRecord:
    learner_pseudonym: str
    planned_task_id: str
    prediction_cutoff_at: datetime
    packet_version: str
    prior_sessions: tuple[PriorSession, ...]
    rubric_version: str | None
    ratings: tuple[Rating, ...]
    review: Review


@dataclass(frozen=True)
class LabelSummary:
    candidate_records: int
    distinct_learners: int
    complete_independent_reviews: int
    abstentions: int
    disagreements: int
    training_eligible_examples: int
    class_counts: dict[Target, int]
    class_learner_counts: dict[Target, int]


def _require_key(value: str | None) -> None:
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError("Required identifiers and version references must be nonblank.")


def _utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("Evidence and cutoff timestamps must be timezone-aware.")
    return value.astimezone(UTC)


def predictor_values(
    session: PriorSession, prediction_cutoff_at: datetime
) -> tuple[int | float | None, ...]:
    """Project one prior session in allowlist order, with None indicating missingness."""
    cutoff = _utc(prediction_cutoff_at)
    if _utc(session.finalized_at) >= cutoff:
        raise ValueError("Predictor session was finalized at or after the cutoff.")
    if set(session.measurements).difference(PREDICTOR_FIELDS):
        raise ValueError("Unexpected predictor field.")
    for name, observation in session.measurements.items():
        if _utc(observation.available_at) >= cutoff:
            raise ValueError("Predictor evidence was first available at or after the cutoff.")
        value = observation.value
        if value is None:
            continue
        if (
            type(value) not in (int, float)
            or value < 0
            or (isinstance(value, float) and not isfinite(value))
        ):
            raise ValueError("Predictor measurements must be finite and nonnegative.")
        if name in _INTEGER_FIELDS and type(value) is not int:
            raise ValueError("Predictor counts and millisecond durations must be integers.")
        if name == "reading_accuracy" and value > 1:
            raise ValueError("Reading accuracy must be a proportion.")
    return tuple(
        session.measurements[name].value if name in session.measurements else None
        for name in PREDICTOR_FIELDS
    )


def _validate_reviews(record: LabelingRecord) -> set[RatingDecision]:
    reviewers: set[str] = set()
    decisions: set[RatingDecision] = set()
    for rating in record.ratings:
        _require_key(rating.rater_pseudonym)
        _require_key(rating.rubric_version)
        if rating.rater_pseudonym in reviewers:
            raise ValueError("A reviewer may submit only one independent rating per unit.")
        if rating.provenance != "independent_blinded_review":
            raise ValueError("Independent ratings require blinded human-review provenance.")
        if rating.packet_version != record.packet_version:
            raise ValueError("Ratings must use the same frozen evidence packet.")
        if record.rubric_version is not None and rating.rubric_version != record.rubric_version:
            raise ValueError("Ratings must match the unit's rubric version.")
        if rating.decision not in (*TARGETS, "insufficient_evidence"):
            raise ValueError("Unsupported rating decision.")
        reviewers.add(rating.rater_pseudonym)
        decisions.add(rating.decision)

    review = record.review
    if review.status in ("pending", "unresolved"):
        if review.target is not None or review.adjudicator_pseudonym is not None:
            raise ValueError("Pending or unresolved cases cannot carry a final decision.")
    elif review.status == "agreed":
        if review.target not in TARGETS or decisions != {review.target}:
            raise ValueError("An agreed target must match the independent decisions.")
        if review.adjudicator_pseudonym is not None:
            raise ValueError("An agreed target cannot carry an adjudicator.")
    elif review.status == "adjudicated":
        _require_key(review.adjudicator_pseudonym)
        if review.target not in TARGETS or len(decisions) < 2:
            raise ValueError("Adjudication requires differing ratings and an explicit target.")
    else:
        raise ValueError("Unsupported review status.")
    return decisions


def validate_records(
    records: Iterable[LabelingRecord], *, approved_rubric_versions: Collection[str] = ()
) -> LabelSummary:
    """Report aggregate eligibility checks under caller-supplied rubric approval.

    Provenance is declared by the input. A passing check cannot verify reviewer
    independence, educational validity or readiness to train.
    """
    if isinstance(approved_rubric_versions, str):
        raise ValueError("Approved rubric versions must be supplied as a collection of versions.")
    units: set[tuple[str, str, datetime]] = set()
    learners: set[str] = set()
    class_counts = dict.fromkeys(TARGETS, 0)
    class_learners: dict[Target, set[str]] = {target: set() for target in TARGETS}
    complete = abstentions = disagreements = 0

    for record in records:
        _require_key(record.learner_pseudonym)
        _require_key(record.planned_task_id)
        _require_key(record.packet_version)
        if record.rubric_version is not None:
            _require_key(record.rubric_version)
        cutoff = _utc(record.prediction_cutoff_at)
        unit = (record.learner_pseudonym, record.planned_task_id, cutoff)
        if unit in units:
            raise ValueError("Duplicate learner, task and cutoff unit.")
        units.add(unit)
        learners.add(record.learner_pseudonym)
        has_measured_evidence = False
        for session in record.prior_sessions:
            values = predictor_values(session, cutoff)
            has_measured_evidence |= any(value is not None for value in values)
        decisions = _validate_reviews(record)
        has_full_review = len(record.ratings) >= 2
        abstained = "insufficient_evidence" in decisions
        complete += has_full_review
        abstentions += abstained
        disagreements += len(decisions) > 1
        target = record.review.target
        if (
            has_full_review
            and not abstained
            and has_measured_evidence
            and record.rubric_version in approved_rubric_versions
            and target is not None
        ):
            class_counts[target] += 1
            class_learners[target].add(record.learner_pseudonym)

    return LabelSummary(
        candidate_records=len(units),
        distinct_learners=len(learners),
        complete_independent_reviews=complete,
        abstentions=abstentions,
        disagreements=disagreements,
        training_eligible_examples=sum(class_counts.values()),
        class_counts=class_counts,
        class_learner_counts={target: len(group) for target, group in class_learners.items()},
    )
