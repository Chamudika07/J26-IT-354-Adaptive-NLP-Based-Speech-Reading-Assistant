"""Exercise the fictional labeling workflow and its aggregate-only output."""

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from unittest.mock import call, patch

from research.adaptive_support import label_rehearsal as rehearsal
from research.adaptive_support import label_validation as labels

_EXPECTED_OUTPUT = (
    '{"abstentions": 1, "candidate_records": 5, '
    '"class_counts": {"high": 0, "low": 0, "medium": 1}, '
    '"disagreements": 1, "eligible_labels": 1, "rejected_records": 2}\n'
)


class LabelRehearsalTest(unittest.TestCase):
    def test_reports_only_expected_aggregate_counts(self) -> None:
        output, notice = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(notice):
            rehearsal.main()

        self.assertEqual(output.getvalue(), _EXPECTED_OUTPUT)
        self.assertEqual(
            notice.getvalue(),
            "All examples and approval markers are fictional. "
            "The repository contains no genuine expert support labels. "
            "Synthetic eligibility establishes neither scientific validity "
            "nor training readiness.\n",
        )

    def test_calls_committed_validator_with_explicit_fictional_approval(self) -> None:
        candidates = rehearsal._fictional_candidates()
        with (
            patch.object(rehearsal, "_fictional_candidates", return_value=candidates),
            patch.object(labels, "validate_records", wraps=labels.validate_records) as validate,
        ):
            rehearsal.run_rehearsal()

        self.assertEqual(
            validate.call_args_list,
            [
                call((record,), approved_rubric_versions={"fictional-rehearsal-rubric-v1"})
                for record in candidates
            ],
        )

    def test_abstention_and_unresolved_disagreement_have_no_targets(self) -> None:
        _, disagreement, abstention, _, _ = rehearsal._fictional_candidates()
        for record, counts in ((disagreement, (1, 0)), (abstention, (0, 1))):
            with (
                self.subTest(counts=counts),
                patch.object(rehearsal, "_fictional_candidates", return_value=(record,)),
            ):
                outcome = rehearsal.run_rehearsal()
                self.assertEqual((outcome.disagreements, outcome.abstentions), counts)
                self.assertEqual(outcome.rejected_records, 0)
                self.assertEqual(outcome.eligible_labels, 0)
                self.assertEqual(outcome.class_counts, {"low": 0, "medium": 0, "high": 0})

    def test_future_evidence_and_rule_generated_rating_are_rejected(self) -> None:
        _, _, _, future_evidence, rule_generated = rehearsal._fictional_candidates()
        at_cutoff = replace(
            future_evidence,
            prior_sessions=(
                replace(
                    future_evidence.prior_sessions[0],
                    finalized_at=future_evidence.prediction_cutoff_at,
                ),
            ),
        )
        for scenario, record in (
            ("future", future_evidence),
            ("at cutoff", at_cutoff),
            ("rule generated", rule_generated),
        ):
            with (
                self.subTest(scenario=scenario),
                patch.object(rehearsal, "_fictional_candidates", return_value=(record,)),
            ):
                outcome = rehearsal.run_rehearsal()
                self.assertEqual(outcome.rejected_records, 1)
                self.assertEqual(outcome.eligible_labels, 0)
                self.assertEqual(outcome.class_counts, {"low": 0, "medium": 0, "high": 0})

    def test_output_is_deterministic_and_does_not_open_files(self) -> None:
        first, second = io.StringIO(), io.StringIO()
        with (
            patch("builtins.open", side_effect=AssertionError("unexpected file access")),
            patch("io.open", side_effect=AssertionError("unexpected file access")),
            patch("os.open", side_effect=AssertionError("unexpected file access")),
            redirect_stderr(io.StringIO()),
        ):
            for output in (first, second):
                with redirect_stdout(output):
                    rehearsal.main()

        self.assertEqual(first.getvalue(), second.getvalue())
        self.assertEqual(first.getvalue(), _EXPECTED_OUTPUT)
