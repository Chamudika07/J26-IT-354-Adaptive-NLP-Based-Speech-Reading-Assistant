from app.modules.speech.alignment import WordTimestamp, align_reading_segment
from app.modules.speech.scaffolding import evaluate_scaffolding, split_syllable_chunks


def test_baseline_modes_do_not_emit_dynamic_actions() -> None:
    alignment = align_reading_segment("A curious puppy", "a", pause_durations_ms=[2_500])

    for mode in ("no_audio", "fixed_speed"):
        decision = evaluate_scaffolding(
            alignment,
            condition_mode=mode,
            current_speech_rate=1.0,
            replay_count=3,
        )
        assert decision.actions == ()
        assert decision.next_speech_rate == 1.0
        assert decision.encouraging_message


def test_adaptive_mode_emits_explainable_child_friendly_actions() -> None:
    alignment = align_reading_segment(
        "A curious puppy",
        "a curius",
        word_timestamps=[
            WordTimestamp("a", 0, 100),
            WordTimestamp("curius", 2_500, 2_800),
        ],
    )
    decision = evaluate_scaffolding(
        alignment,
        condition_mode="adaptive_audio",
        current_speech_rate=1.0,
        replay_count=2,
    )

    actions = {action.action for action in decision.actions}
    assert "slow_speed" in actions
    assert "replay_word" in actions
    assert "syllable_hint" in actions
    assert decision.next_speech_rate < 1.0
    assert all("diagnos" not in action.message.lower() for action in decision.actions)
    assert decision.encouraging_message


def test_syllable_chunks_are_deterministic_for_long_words() -> None:
    assert split_syllable_chunks("reading") == ("rea", "ding")


def test_adaptive_mode_segments_long_passages_with_multiple_skips() -> None:
    target = "we read a curious story beside the river after lunch today"
    alignment = align_reading_segment(target, "we read")
    decision = evaluate_scaffolding(
        alignment,
        condition_mode="adaptive_audio",
        current_speech_rate=1.0,
    )

    assert any(action.action == "segment_sentence" for action in decision.actions)
