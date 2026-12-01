from app.modules.speech.alignment import (
    WordTimestamp,
    align_reading_segment,
)


def test_alignment_tags_exact_missing_and_mispronounced_words() -> None:
    result = align_reading_segment(
        "The quick brown fox",
        "the quik fox",
        duration_ms=30_000,
    )

    assert [word.tag for word in result.aligned_words] == [
        "correct",
        "mispronounced",
        "skipped",
        "correct",
    ]
    assert result.words_attempted == 3
    assert result.words_correct == 2
    assert result.target_word_count == 4
    assert result.accuracy_score == 0.5
    assert result.wer_score == 0.5
    assert result.wcpm == 4.0


def test_alignment_marks_inserted_repetition_and_preserves_hesitation() -> None:
    result = align_reading_segment(
        "we go",
        "we we go",
        word_timestamps=[
            WordTimestamp("we", 0, 200),
            WordTimestamp("we", 2_500, 2_700),
            WordTimestamp("go", 2_800, 3_000),
        ],
    )

    assert any(word.tag == "repeated" for word in result.aligned_words)
    hesitant = [word for word in result.aligned_words if word.is_hesitation]
    assert len(hesitant) == 1
    assert hesitant[0].tag == "correct"
    assert result.hesitation_count == 1
    assert result.pause_count == 1
    assert result.total_pause_duration_ms == 2_400


def test_alignment_counts_client_pauses_without_transcript_words() -> None:
    result = align_reading_segment(
        "hello there",
        "",
        pause_durations_ms=[2_500, 200],
    )

    assert result.hesitation_count == 1
    assert result.pause_count == 2
    assert result.total_pause_duration_ms == 2_700
    assert [word.tag for word in result.aligned_words] == ["skipped", "skipped"]
