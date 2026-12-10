"""Rehearse the adaptive-support labeling workflow using fictional inputs only.

Run from the repository root with `python -B -m research.adaptive_support.label_rehearsal`.
"""

import json
import sys
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime, timedelta

from research.adaptive_support import label_validation as labels

_SYNTHETIC_APPROVAL = "fictional-rehearsal-rubric-v1"


@dataclass(frozen=True)
class RehearsalSummary:
    candidate_records: int
    eligible_labels: int
    disagreements: int
    abstentions: int
    rejected_records: int
    class_counts: dict[labels.Target, int]


def _fictional_candidates() -> tuple[labels.LabelingRecord, ...]:
    cutoff = datetime(2030, 1, 2, tzinfo=UTC)
    prior = cutoff - timedelta(days=1)
    packet = "fictional-rehearsal-packet-v1"
    reviewers = tuple(
        labels.Rating(reviewer, "medium", _SYNTHETIC_APPROVAL, packet, "independent_blinded_review")
        for reviewer in ("fictional-reviewer-a", "fictional-reviewer-b")
    )
    first, second = reviewers
    session = labels.PriorSession(prior, {"words_attempted": labels.Measurement(20, prior)})
    agreed = labels.LabelingRecord(
        learner_pseudonym="fictional-learner",
        planned_task_id="fictional-task-agreement",
        prediction_cutoff_at=cutoff,
        packet_version=packet,
        prior_sessions=(session,),
        rubric_version=_SYNTHETIC_APPROVAL,
        ratings=reviewers,
        review=labels.Review("agreed", "medium"),
    )
    disagreement = replace(
        agreed,
        planned_task_id="fictional-task-disagreement",
        ratings=(first, replace(second, decision="high")),
        review=labels.Review("unresolved"),
    )
    abstention = replace(
        agreed,
        planned_task_id="fictional-task-abstention",
        prior_sessions=(),
        ratings=tuple(replace(rating, decision="insufficient_evidence") for rating in reviewers),
        review=labels.Review("unresolved"),
    )
    future_evidence = replace(
        agreed,
        planned_task_id="fictional-task-future-evidence",
        prior_sessions=(replace(session, finalized_at=cutoff + timedelta(seconds=1)),),
    )
    rule_generated = replace(
        agreed,
        planned_task_id="fictional-task-rule-generated",
        ratings=(replace(first, provenance="rule_generated"), second),
    )
    return agreed, disagreement, abstention, future_evidence, rule_generated


def run_rehearsal() -> RehearsalSummary:
    """Return only aggregate counts for the built-in fictional candidates."""
    candidates = _fictional_candidates()
    eligible = disagreements = abstentions = rejected = 0
    class_counts = dict.fromkeys(labels.TARGETS, 0)
    for record in candidates:
        # A rejected record should not prevent the remaining scenarios from running.
        try:
            result = labels.validate_records(
                (record,), approved_rubric_versions={_SYNTHETIC_APPROVAL}
            )
        except ValueError:
            rejected += 1
            continue
        eligible += result.training_eligible_examples
        disagreements += result.disagreements
        abstentions += result.abstentions
        for target in labels.TARGETS:
            class_counts[target] += result.class_counts[target]

    return RehearsalSummary(
        candidate_records=len(candidates),
        eligible_labels=eligible,
        disagreements=disagreements,
        abstentions=abstentions,
        rejected_records=rejected,
        class_counts=class_counts,
    )


def main() -> None:
    print(
        "All examples and approval markers are fictional. "
        "The repository contains no genuine expert support labels. "
        "Synthetic eligibility establishes neither scientific validity nor training readiness.",
        file=sys.stderr,
    )
    print(json.dumps(asdict(run_rehearsal()), sort_keys=True))


if __name__ == "__main__":
    main()
