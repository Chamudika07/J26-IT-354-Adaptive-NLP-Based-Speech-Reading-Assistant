"""Fictional contract checks. Ratings here are software test inputs only."""

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta, timezone
from typing import cast
from unittest.mock import patch

from research.adaptive_support import label_validation as labels

CUTOFF = datetime(2030, 1, 2, tzinfo=UTC)
PRIOR = CUTOFF - timedelta(days=1)
FUTURE = CUTOFF + timedelta(seconds=1)
RUBRIC = "fictional-rubric-v1"
PACKET = "fictional-packet-v1"


def rating(reviewer: str, decision: labels.RatingDecision) -> labels.Rating:
    return labels.Rating(reviewer, decision, RUBRIC, PACKET, "independent_blinded_review")


def example(
    target: labels.Target = "medium", *, learner: str = "fictional-learner", task: str = "sample"
) -> labels.LabelingRecord:
    return labels.LabelingRecord(
        learner_pseudonym=learner,
        planned_task_id=task,
        prediction_cutoff_at=CUTOFF,
        packet_version=PACKET,
        prior_sessions=(
            labels.PriorSession(
                PRIOR,
                {
                    "words_attempted": labels.Measurement(20, PRIOR),
                    "reading_accuracy": labels.Measurement(0.8, PRIOR),
                    "replay_count": labels.Measurement(0, PRIOR),
                    "pause_count": labels.Measurement(None, PRIOR),
                },
            ),
        ),
        rubric_version=RUBRIC,
        ratings=(rating("fictional-reviewer-a", target), rating("fictional-reviewer-b", target)),
        review=labels.Review("agreed", target),
    )


def validate(*records: labels.LabelingRecord) -> labels.LabelSummary:
    return labels.validate_records(records, approved_rubric_versions={RUBRIC})


class LabelValidationTest(unittest.TestCase):
    def test_fictional_double_review_is_eligible(self):
        summary = validate(example())
        self.assertEqual(summary.complete_independent_reviews, 1)
        self.assertEqual(summary.training_eligible_examples, 1)

    def test_duplicate_unit_rejected_even_with_an_equivalent_offset(self):
        record = example()
        equivalent = CUTOFF.astimezone(timezone(timedelta(hours=2)))
        with self.assertRaisesRegex(ValueError, "Duplicate learner"):
            validate(record, replace(record, prediction_cutoff_at=equivalent))

    def test_required_ids_and_aware_cutoff(self):
        record = example()
        for bad in (
            replace(record, learner_pseudonym=""),
            replace(record, planned_task_id=" "),
            replace(record, packet_version=""),
            replace(record, prediction_cutoff_at=cast(datetime, None)),
            replace(record, prediction_cutoff_at=CUTOFF.replace(tzinfo=None)),
        ):
            with self.subTest(), self.assertRaises(ValueError):
                validate(bad)

    def test_one_reviewer_ineligible_and_repeated_reviewer_rejected(self):
        record = example()
        single = replace(record, ratings=record.ratings[:1], review=labels.Review("pending"))
        self.assertEqual(validate(single).training_eligible_examples, 0)
        with self.assertRaisesRegex(ValueError, "one independent rating"):
            validate(replace(record, ratings=(record.ratings[0], record.ratings[0])))

    def test_missing_predictors_distinct_from_measured_zero(self):
        values = dict(
            zip(
                labels.PREDICTOR_FIELDS,
                labels.predictor_values(example().prior_sessions[0], CUTOFF),
                strict=True,
            )
        )
        self.assertEqual(values["replay_count"], 0)
        self.assertIsNone(values["pause_count"])
        self.assertIsNone(values["hesitation_count"])

    def test_future_session_and_late_evidence_rejected(self):
        record = example()
        for session in (
            replace(record.prior_sessions[0], finalized_at=FUTURE),
            labels.PriorSession(PRIOR, {"reading_accuracy": labels.Measurement(0.8, FUTURE)}),
        ):
            with self.subTest(), self.assertRaisesRegex(ValueError, "after the cutoff"):
                validate(replace(record, prior_sessions=(session,)))

    def test_finalization_at_cutoff_is_rejected_across_offsets(self):
        record = example()
        for instant in (CUTOFF, CUTOFF.astimezone(timezone(timedelta(hours=2)))):
            session = replace(record.prior_sessions[0], finalized_at=instant)
            with (
                self.subTest(instant=instant),
                self.assertRaisesRegex(ValueError, "session was finalized at or after the cutoff"),
            ):
                validate(replace(record, prior_sessions=(session,)))

    def test_measurement_availability_at_cutoff_is_rejected_across_offsets(self):
        record = example()
        for instant in (CUTOFF, CUTOFF.astimezone(timezone(timedelta(hours=-4)))):
            session = labels.PriorSession(PRIOR, {"replay_count": labels.Measurement(0, instant)})
            with (
                self.subTest(instant=instant),
                self.assertRaisesRegex(
                    ValueError, "evidence was first available at or after the cutoff"
                ),
            ):
                validate(replace(record, prior_sessions=(session,)))

    def test_evidence_strictly_before_cutoff_is_eligible(self):
        record = example()
        before = CUTOFF - timedelta(microseconds=1)
        session = labels.PriorSession(before, {"replay_count": labels.Measurement(0, before)})
        summary = validate(replace(record, prior_sessions=(session,)))
        self.assertEqual(summary.training_eligible_examples, 1)

    def test_unknown_and_disallowed_predictor_keys_rejected(self):
        for key in (
            "learner_pseudonym",
            "rater_pseudonym",
            "rubric_version",
            "adjudicated_target",
            "support_mode",
            "rule_recommendation",
            "future_outcome",
            "unknown",
        ):
            session = labels.PriorSession(PRIOR, {key: labels.Measurement(1, PRIOR)})
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "Unexpected predictor"):
                labels.predictor_values(session, CUTOFF)

    def test_only_prior_measurements_in_predictor_projection(self):
        record = example()
        values = labels.predictor_values(record.prior_sessions[0], record.prediction_cutoff_at)
        self.assertEqual(len(values), len(labels.PREDICTOR_FIELDS))
        self.assertEqual([value for value in values if value is not None], [20, 0, 0.8])

    def test_class_and_learner_coverage(self):
        summary = validate(
            example("low"),
            example("low", task="other-sample"),
            example("medium", task="third-sample"),
            example("high", learner="fictional-learner-b"),
        )
        self.assertEqual(summary.class_counts, {"low": 2, "medium": 1, "high": 1})
        self.assertEqual(summary.class_learner_counts, {"low": 1, "medium": 1, "high": 1})
        self.assertEqual(summary.distinct_learners, 2)

    def test_abstention_is_not_an_eligible_target(self):
        record = replace(
            example(),
            ratings=(
                rating("fictional-reviewer-a", "insufficient_evidence"),
                rating("fictional-reviewer-b", "insufficient_evidence"),
            ),
            review=labels.Review("unresolved"),
        )
        summary = validate(record)
        self.assertEqual(summary.abstentions, 1)
        self.assertEqual(summary.training_eligible_examples, 0)
        self.assertNotIn("insufficient_evidence", summary.class_counts)
        with self.assertRaisesRegex(ValueError, "agreed target"):
            validate(
                replace(
                    record,
                    review=labels.Review("agreed", cast(labels.Target, "insufficient_evidence")),
                )
            )

    def test_disagreement_requires_explicit_adjudication(self):
        record = replace(
            example(),
            ratings=(rating("fictional-reviewer-a", "low"), rating("fictional-reviewer-b", "high")),
            review=labels.Review("unresolved"),
        )
        summary = validate(record)
        self.assertEqual(summary.disagreements, 1)
        self.assertEqual(summary.training_eligible_examples, 0)
        with self.assertRaises(ValueError):
            validate(replace(record, review=labels.Review("adjudicated", "high")))
        adjudicated = replace(
            record, review=labels.Review("adjudicated", "high", "fictional-adjudicator")
        )
        self.assertEqual(validate(adjudicated).class_counts["high"], 1)

    def test_abstention_cannot_be_promoted_by_adjudication(self):
        record = example()
        record = replace(
            record,
            ratings=(record.ratings[0], rating("fictional-reviewer-b", "insufficient_evidence")),
            review=labels.Review("adjudicated", "medium", "fictional-adjudicator"),
        )
        summary = validate(record)
        self.assertEqual(summary.abstentions, 1)
        self.assertEqual(summary.training_eligible_examples, 0)

    def test_invalid_measurement_values_rejected(self):
        for key, value in (
            ("reading_accuracy", 1.2),
            ("reading_fluency_wpm", float("nan")),
            ("words_correct", -1),
            ("pause_count", 0.5),
            ("replay_count", True),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                labels.predictor_values(
                    labels.PriorSession(PRIOR, {key: labels.Measurement(value, PRIOR)}), CUTOFF
                )

    def test_missing_or_unapproved_rubric_cannot_qualify(self):
        record = example()
        self.assertEqual(
            validate(replace(record, rubric_version=None)).training_eligible_examples, 0
        )
        self.assertEqual(labels.validate_records([record]).training_eligible_examples, 0)
        with self.assertRaises(ValueError):
            validate(replace(record, rubric_version=""))
        with self.assertRaisesRegex(ValueError, "match the unit"):
            validate(replace(record, rubric_version="other-fictional-version"))

    def test_approval_requires_a_collection_of_versions(self):
        with self.assertRaisesRegex(ValueError, "collection of versions"):
            labels.validate_records([example()], approved_rubric_versions=RUBRIC)

    def test_all_missing_evidence_is_ineligible_but_measured_zero_is_present(self):
        record = example()
        missing = labels.PriorSession(PRIOR, {"replay_count": labels.Measurement(None, PRIOR)})
        zero = labels.PriorSession(PRIOR, {"replay_count": labels.Measurement(0, PRIOR)})
        self.assertEqual(
            validate(replace(record, prior_sessions=(missing,))).training_eligible_examples, 0
        )
        self.assertEqual(
            validate(replace(record, prior_sessions=(zero,))).training_eligible_examples, 1
        )

    def test_rating_must_match_frozen_packet_and_have_independent_provenance(self):
        record = example()
        for bad_rating in (
            replace(record.ratings[0], provenance="rule_generated"),
            replace(record.ratings[0], packet_version="other-fictional-packet"),
        ):
            with self.subTest(), self.assertRaises(ValueError):
                validate(replace(record, ratings=(bad_rating, record.ratings[1])))

    def test_aggregate_only_and_no_file_artifacts(self):
        record = example()
        out, err = io.StringIO(), io.StringIO()
        with (
            patch("builtins.open", side_effect=AssertionError("unexpected file access")),
            patch("io.open", side_effect=AssertionError("unexpected file access")),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            summary = validate(record)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(err.getvalue(), "")
        self.assertNotIn(record.learner_pseudonym, repr(record))
        self.assertNotIn(record.learner_pseudonym, repr(asdict(summary)))
        self.assertEqual(
            asdict(summary),
            {
                "candidate_records": 1,
                "distinct_learners": 1,
                "complete_independent_reviews": 1,
                "abstentions": 0,
                "disagreements": 0,
                "training_eligible_examples": 1,
                "class_counts": {"low": 0, "medium": 1, "high": 0},
                "class_learner_counts": {"low": 0, "medium": 1, "high": 0},
            },
        )
