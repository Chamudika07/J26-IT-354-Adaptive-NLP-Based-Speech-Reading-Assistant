"""Deterministic word alignment, phonetic similarity, hesitation detection, and metrics."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

WordTag = Literal["correct", "skipped", "repeated", "mispronounced", "hesitation"]

_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z0-9]+)?")
_SOUNDEX_MAP = {
    "b": "1",
    "f": "1",
    "p": "1",
    "v": "1",
    "c": "2",
    "g": "2",
    "j": "2",
    "k": "2",
    "q": "2",
    "s": "2",
    "x": "2",
    "z": "2",
    "d": "3",
    "t": "3",
    "l": "4",
    "m": "5",
    "n": "5",
    "r": "6",
}


@dataclass(frozen=True)
class WordToken:
    """Normalized lexical token preserving its display surface form."""

    raw: str
    normalized: str
    index: int


@dataclass(frozen=True)
class WordTimestamp:
    """Timed spoken word emitted by ASR or browser Web Speech fallback."""

    word: str
    start_ms: int
    end_ms: int


@dataclass(frozen=True)
class AlignedWord:
    """Word-level alignment outcome between target text and spoken transcript."""

    position: int
    target_word: str | None
    normalized_target: str | None
    spoken_word: str | None
    normalized_spoken: str | None
    tag: WordTag
    similarity: float
    phonetic_match: bool
    is_hesitation: bool
    pause_before_ms: int | None


@dataclass(frozen=True)
class AlignmentSummary:
    """Deterministic alignment result and aggregate reading metrics."""

    aligned_words: tuple[AlignedWord, ...]
    words_attempted: int
    words_correct: int
    target_word_count: int
    substitutions: int
    deletions: int
    insertions: int
    hesitation_count: int
    pause_count: int
    total_pause_duration_ms: int
    accuracy_score: float
    wer_score: float
    wcpm: float


@dataclass(frozen=True)
class SingleWordPracticeResult:
    """Outcome of practicing an individual difficult word."""

    target_word: str
    spoken_word: str | None
    accurate: bool
    similarity: float
    phonetic_match: bool
    is_hesitation: bool
    error_type: Literal["skipped", "mispronounced", "hesitation"] | None


def normalize_word(word: str) -> str:
    """Lowercase and strip non-alphanumeric edges while keeping internal apostrophes."""
    match = _WORD_RE.search(word.strip().lower())
    return match.group(0) if match is not None else ""


def tokenize_words(text: str) -> list[WordToken]:
    """Extract lexical word tokens in order."""
    tokens: list[WordToken] = []
    for index, match in enumerate(_WORD_RE.finditer(text)):
        raw = match.group(0)
        tokens.append(WordToken(raw=raw, normalized=raw.lower(), index=index))
    return tokens


def soundex(word: str) -> str:
    """Compute 4-character American Soundex code for phonetic similarity checks."""
    cleaned = re.sub(r"[^a-z]", "", word.lower())
    if not cleaned:
        return ""
    first = cleaned[0].upper()
    encoded: list[str] = []
    prev_digit = _SOUNDEX_MAP.get(cleaned[0], "")
    for ch in cleaned[1:]:
        digit = _SOUNDEX_MAP.get(ch, "")
        if digit and digit != prev_digit:
            encoded.append(digit)
        if digit or ch not in {"h", "w"}:
            prev_digit = digit
        if len(encoded) == 3:
            break
    return (first + "".join(encoded)).ljust(4, "0")


def levenshtein_ratio(left: str, right: str) -> float:
    """Normalized Levenshtein similarity in [0.0, 1.0]."""
    if left == right:
        return 1.0
    if not left or not right:
        return 0.0
    rows, cols = len(left), len(right)
    prev = list(range(cols + 1))
    for i, ch_l in enumerate(left, start=1):
        curr = [i]
        for j, ch_r in enumerate(right, start=1):
            cost = 0 if ch_l == ch_r else 1
            curr.append(min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost))
        prev = curr
    distance = prev[cols]
    return max(0.0, 1.0 - (distance / max(rows, cols)))


def _spoken_pauses(
    spoken_count: int,
    word_timestamps: list[WordTimestamp] | None,
    pause_durations_ms: list[int] | None,
    hesitation_threshold_ms: int,
) -> tuple[list[int | None], int, int, int]:
    """Map inter-word gaps to spoken indices and summarize pause/hesitation counts."""
    per_spoken: list[int | None] = [None] * spoken_count
    extra_pauses = 0
    extra_hesitations = 0
    total_pause_ms = 0

    if word_timestamps and spoken_count > 0:
        mapped_gaps: list[int | None] = [None]
        for idx in range(1, min(len(word_timestamps), spoken_count)):
            gap = max(0, word_timestamps[idx].start_ms - word_timestamps[idx - 1].end_ms)
            mapped_gaps.append(gap)
            if gap > 0:
                total_pause_ms += gap
                if gap >= 300:
                    extra_pauses += 1
            if gap >= hesitation_threshold_ms:
                extra_hesitations += 1
        for idx, mapped_gap in enumerate(mapped_gaps):
            per_spoken[idx] = mapped_gap

    elif pause_durations_ms:
        for gap in pause_durations_ms:
            if gap > 0:
                total_pause_ms += gap
                extra_pauses += 1
                if gap >= hesitation_threshold_ms:
                    extra_hesitations += 1

    return per_spoken, extra_pauses, extra_hesitations, total_pause_ms


def _substitution_cost(target: str, spoken: str) -> tuple[float, float, bool]:
    """Lower substitution cost for phonetically or orthographically close words."""
    if target == spoken:
        return 0.0, 1.0, True
    sim = levenshtein_ratio(target, spoken)
    s_t, s_s = soundex(target), soundex(spoken)
    phonetic = bool(s_t and s_t == s_s)
    # Prefer substitution over delete+insert when words share characters or sounds.
    cost = 1.0 - (0.4 * sim) - (0.2 if phonetic else 0.0)
    return max(0.25, cost), sim, phonetic


def align_reading_segment(
    target_text: str,
    asr_transcript: str,
    *,
    duration_ms: int = 0,
    word_timestamps: list[WordTimestamp] | None = None,
    pause_durations_ms: list[int] | None = None,
    hesitation_threshold_ms: int = 2000,
) -> AlignmentSummary:
    """Align target passage tokens against ASR transcript tokens deterministically."""
    targets = tokenize_words(target_text)
    spoken = tokenize_words(asr_transcript)
    n, m = len(targets), len(spoken)

    per_spoken_pause, ts_pause_count, extra_hesitations, total_pause_ms = _spoken_pauses(
        m, word_timestamps, pause_durations_ms, hesitation_threshold_ms
    )

    # DP table: (cost, operation) where op in {'match', 'sub', 'del', 'ins'}
    dp: list[list[float]] = [[0.0] * (m + 1) for _ in range(n + 1)]
    back: list[list[str]] = [[""] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        dp[i][0] = float(i)
        back[i][0] = "del"
    for j in range(1, m + 1):
        dp[0][j] = float(j)
        back[0][j] = "ins"

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            sub_cost, _, _ = _substitution_cost(targets[i - 1].normalized, spoken[j - 1].normalized)
            cand_sub = dp[i - 1][j - 1] + sub_cost
            cand_del = dp[i - 1][j] + 1.0
            cand_ins = dp[i][j - 1] + 1.0
            best = min(cand_sub, cand_del, cand_ins)
            dp[i][j] = best
            if best == cand_sub:
                back[i][j] = "match" if sub_cost == 0.0 else "sub"
            elif best == cand_del:
                back[i][j] = "del"
            else:
                back[i][j] = "ins"

    ops: list[tuple[str, int | None, int | None]] = []
    i, j = n, m
    while i > 0 or j > 0:
        op = back[i][j]
        if op in {"match", "sub"}:
            ops.append((op, i - 1, j - 1))
            i -= 1
            j -= 1
        elif op == "del":
            ops.append(("del", i - 1, None))
            i -= 1
        else:
            ops.append(("ins", None, j - 1))
            j -= 1
    ops.reverse()

    aligned: list[AlignedWord] = []
    words_correct = 0
    substitutions = 0
    deletions = 0
    insertions = 0
    hesitation_count = 0

    for pos, (op, t_idx, s_idx) in enumerate(ops):
        pause_ms = per_spoken_pause[s_idx] if s_idx is not None else None
        is_hesitation = pause_ms is not None and pause_ms >= hesitation_threshold_ms
        if is_hesitation:
            hesitation_count += 1

        if op == "match" and t_idx is not None and s_idx is not None:
            words_correct += 1
            tag: WordTag = "correct"
            aligned.append(
                AlignedWord(
                    position=pos,
                    target_word=targets[t_idx].raw,
                    normalized_target=targets[t_idx].normalized,
                    spoken_word=spoken[s_idx].raw,
                    normalized_spoken=spoken[s_idx].normalized,
                    tag=tag,
                    similarity=1.0,
                    phonetic_match=True,
                    is_hesitation=is_hesitation,
                    pause_before_ms=pause_ms,
                )
            )
        elif op == "sub" and t_idx is not None and s_idx is not None:
            substitutions += 1
            _, sim, phonetic = _substitution_cost(
                targets[t_idx].normalized, spoken[s_idx].normalized
            )
            aligned.append(
                AlignedWord(
                    position=pos,
                    target_word=targets[t_idx].raw,
                    normalized_target=targets[t_idx].normalized,
                    spoken_word=spoken[s_idx].raw,
                    normalized_spoken=spoken[s_idx].normalized,
                    tag="mispronounced",
                    similarity=round(sim, 4),
                    phonetic_match=phonetic,
                    is_hesitation=is_hesitation,
                    pause_before_ms=pause_ms,
                )
            )
        elif op == "del" and t_idx is not None:
            deletions += 1
            aligned.append(
                AlignedWord(
                    position=pos,
                    target_word=targets[t_idx].raw,
                    normalized_target=targets[t_idx].normalized,
                    spoken_word=None,
                    normalized_spoken=None,
                    tag="skipped",
                    similarity=0.0,
                    phonetic_match=False,
                    is_hesitation=False,
                    pause_before_ms=None,
                )
            )
        elif s_idx is not None:
            insertions += 1
            aligned.append(
                AlignedWord(
                    position=pos,
                    target_word=None,
                    normalized_target=None,
                    spoken_word=spoken[s_idx].raw,
                    normalized_spoken=spoken[s_idx].normalized,
                    tag="repeated",
                    similarity=0.0,
                    phonetic_match=False,
                    is_hesitation=is_hesitation,
                    pause_before_ms=pause_ms,
                )
            )

    if not word_timestamps:
        hesitation_count += extra_hesitations

    words_attempted = m
    target_word_count = n
    accuracy_score = round(min(1.0, words_correct / target_word_count), 4) if n > 0 else 0.0
    wer_score = (
        round((substitutions + deletions + insertions) / target_word_count, 4) if n > 0 else 0.0
    )
    wcpm = round(words_correct / (duration_ms / 60_000.0), 2) if duration_ms > 0 else 0.0

    return AlignmentSummary(
        aligned_words=tuple(aligned),
        words_attempted=words_attempted,
        words_correct=words_correct,
        target_word_count=target_word_count,
        substitutions=substitutions,
        deletions=deletions,
        insertions=insertions,
        hesitation_count=hesitation_count,
        pause_count=ts_pause_count,
        total_pause_duration_ms=total_pause_ms,
        accuracy_score=accuracy_score,
        wer_score=wer_score,
        wcpm=wcpm,
    )


def evaluate_single_word_practice(
    target_word: str,
    spoken_transcript: str,
    *,
    hesitation_ms: int | None = None,
    hesitation_threshold_ms: int = 2000,
) -> SingleWordPracticeResult:
    """Evaluate a focused difficult-word pronunciation practice attempt."""
    target_norm = normalize_word(target_word)
    spoken_tokens = tokenize_words(spoken_transcript)
    is_hesitation = hesitation_ms is not None and hesitation_ms >= hesitation_threshold_ms
    if not spoken_tokens:
        return SingleWordPracticeResult(
            target_word=target_word,
            spoken_word=None,
            accurate=False,
            similarity=0.0,
            phonetic_match=False,
            is_hesitation=is_hesitation,
            error_type="skipped",
        )

    best_token = spoken_tokens[0]
    best_sim = -1.0
    best_phonetic = False
    for token in spoken_tokens:
        sim = levenshtein_ratio(target_norm, token.normalized)
        phonetic = bool(target_norm and soundex(target_norm) == soundex(token.normalized))
        if token.normalized == target_norm:
            best_token = token
            best_sim = 1.0
            best_phonetic = True
            break
        if sim > best_sim:
            best_token = token
            best_sim = sim
            best_phonetic = phonetic

    accurate = best_token.normalized == target_norm
    error_type: Literal["skipped", "mispronounced", "hesitation"] | None = None
    if not accurate:
        error_type = "mispronounced"
    elif is_hesitation:
        error_type = "hesitation"

    return SingleWordPracticeResult(
        target_word=target_word,
        spoken_word=best_token.raw,
        accurate=accurate,
        similarity=round(best_sim, 4),
        phonetic_match=best_phonetic,
        is_hesitation=is_hesitation,
        error_type=error_type,
    )
