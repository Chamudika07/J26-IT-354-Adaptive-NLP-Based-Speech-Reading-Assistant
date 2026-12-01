"""Explainable rule-based adaptive scaffolding engine for oral reading."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from app.modules.speech.alignment import AlignmentSummary

ConditionMode = Literal["no_audio", "fixed_speed", "adaptive_audio"]
ScaffoldingActionType = Literal["slow_speed", "replay_word", "segment_sentence", "syllable_hint"]

_VOWEL_GROUP_RE = re.compile(r"[^aeiouy]*[aeiouy]+(?:[^aeiouy](?=[^aeiouy]))?", re.IGNORECASE)


@dataclass(frozen=True)
class ScaffoldingAction:
    """Explainable reading support cue emitted by the adaptive engine."""

    action: ScaffoldingActionType
    reason: str
    message: str
    target_word: str | None = None
    target_rate: float | None = None
    syllable_chunks: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "action": self.action,
            "reason": self.reason,
            "message": self.message,
        }
        if self.target_word is not None:
            payload["target_word"] = self.target_word
        if self.target_rate is not None:
            payload["target_rate"] = self.target_rate
        if self.syllable_chunks:
            payload["syllable_chunks"] = list(self.syllable_chunks)
        return payload


@dataclass(frozen=True)
class ScaffoldingDecision:
    """Result of evaluating a reading segment attempt."""

    actions: tuple[ScaffoldingAction, ...]
    next_speech_rate: float
    encouraging_message: str


def split_syllable_chunks(word: str) -> tuple[str, ...]:
    """Simple deterministic vowel-cluster chunking for visual syllable support."""
    cleaned = re.sub(r"[^A-Za-z]", "", word)
    if len(cleaned) <= 3:
        return (word,) if word else ()
    chunks = _VOWEL_GROUP_RE.findall(cleaned)
    if not chunks:
        return (cleaned,)
    joined_len = sum(len(c) for c in chunks)
    if joined_len < len(cleaned):
        chunks[-1] += cleaned[joined_len:]
    if len(chunks) == 1 and len(cleaned) >= 5:
        mid = len(cleaned) // 2
        return (cleaned[:mid], cleaned[mid:])
    return tuple(chunks)


def _baseline_message(accuracy: float) -> str:
    if accuracy >= 0.9:
        return "Great reading! You stayed steady through this part."
    if accuracy >= 0.7:
        return "Good effort! Keep going at a pace that feels comfortable."
    return "Nice try! Take a breath and keep practicing one step at a time."


def evaluate_scaffolding(
    alignment: AlignmentSummary,
    *,
    condition_mode: ConditionMode,
    current_speech_rate: float,
    replay_count: int = 0,
    min_speech_rate: float = 0.5,
    rate_step: float = 0.15,
) -> ScaffoldingDecision:
    """Evaluate alignment and telemetry to choose adaptive cues without clinical labels."""
    if condition_mode in {"no_audio", "fixed_speed"}:
        return ScaffoldingDecision(
            actions=(),
            next_speech_rate=current_speech_rate,
            encouraging_message=_baseline_message(alignment.accuracy_score),
        )

    actions: list[ScaffoldingAction] = []
    next_rate = current_speech_rate

    mispronounced = [w for w in alignment.aligned_words if w.tag == "mispronounced"]
    skipped = [w for w in alignment.aligned_words if w.tag == "skipped"]
    hesitated = [w for w in alignment.aligned_words if w.is_hesitation]

    error_count = alignment.substitutions + alignment.deletions + alignment.insertions
    error_ratio = (
        error_count / alignment.target_word_count if alignment.target_word_count > 0 else 0.0
    )

    # Rule 1: Slow speech rate when errors, hesitations, or repeated replays indicate overload.
    if (
        error_ratio >= 0.25 or alignment.hesitation_count >= 2 or replay_count >= 2
    ) and current_speech_rate > min_speech_rate:
        next_rate = max(min_speech_rate, round(current_speech_rate - rate_step, 2))
        actions.append(
            ScaffoldingAction(
                action="slow_speed",
                reason="Elevated error ratio, hesitations, or repeated replays detected",
                message="Let's slow the voice guide down a little so every word feels clear.",
                target_rate=next_rate,
            )
        )

    # Rule 2: Replay tricky mispronounced or hesitated words.
    seen_replay_words: set[str] = set()
    for word in [*mispronounced, *hesitated]:
        if word.target_word and word.normalized_target not in seen_replay_words:
            seen_replay_words.add(word.normalized_target or word.target_word.lower())
            actions.append(
                ScaffoldingAction(
                    action="replay_word",
                    reason=f"Word tagged as '{word.tag}' during segment reading",
                    message=f"Tap '{word.target_word}' to hear it clearly and try it again.",
                    target_word=word.target_word,
                )
            )
            if len(seen_replay_words) >= 3:
                break

    # Rule 3: Syllable hints for longer mispronounced or replayed words.
    for word in mispronounced:
        if word.target_word and (len(word.normalized_target or "") >= 5 or replay_count >= 1):
            chunks = split_syllable_chunks(word.target_word)
            if len(chunks) > 1:
                actions.append(
                    ScaffoldingAction(
                        action="syllable_hint",
                        reason="Longer or replayed word needs chunked visual support",
                        message=f"Try '{word.target_word}' in smaller parts: {' - '.join(chunks)}.",
                        target_word=word.target_word,
                        syllable_chunks=chunks,
                    )
                )
                break

    # Rule 4: Segment long or high-skip sentences into smaller phrase chunks.
    if (
        len(skipped) >= 2
        or alignment.pause_count >= 3
        or (alignment.target_word_count >= 10 and alignment.accuracy_score < 0.75)
    ):
        actions.append(
            ScaffoldingAction(
                action="segment_sentence",
                reason="Multiple skipped words or frequent pauses on longer passage",
                message="Let's break this sentence into shorter pieces to read together.",
            )
        )

    if not actions:
        message = "Awesome reading! You read smoothly and stayed right on track."
    elif alignment.accuracy_score >= 0.75:
        message = "Great job! Let's practice one or two tricky words together."
    else:
        message = "You're doing great! Let's take the tricky parts slowly together."

    return ScaffoldingDecision(
        actions=tuple(actions),
        next_speech_rate=next_rate,
        encouraging_message=message,
    )
