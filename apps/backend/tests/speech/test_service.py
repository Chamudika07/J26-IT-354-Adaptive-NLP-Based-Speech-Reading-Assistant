from datetime import UTC, datetime
from uuid import uuid4

from app.modules.speech import service
from app.modules.speech.alignment import AlignedWord
from app.modules.speech.models import LearnerDifficultWord


class FakeDatabase:
    def __init__(self) -> None:
        self.added: list[object] = []

    def add(self, row: object) -> None:
        self.added.append(row)


def test_single_letter_function_word_is_tracked_only_when_repeated(
    monkeypatch,
) -> None:
    database = FakeDatabase()
    session_id = uuid4()
    now = datetime.now(UTC)
    monkeypatch.setattr(service.repo, "difficult_word_by_normalized", lambda *_args: None)

    skipped_article = AlignedWord(
        position=0,
        target_word="a",
        normalized_target="a",
        spoken_word=None,
        normalized_spoken=None,
        tag="skipped",
        similarity=0.0,
        phonetic_match=False,
        is_hesitation=False,
        pause_before_ms=None,
    )
    repeated_article = AlignedWord(
        position=1,
        target_word=None,
        normalized_target=None,
        spoken_word="a",
        normalized_spoken="a",
        tag="repeated",
        similarity=0.0,
        phonetic_match=False,
        is_hesitation=False,
        pause_before_ms=None,
    )

    service._update_difficult_words(
        database,
        uuid4(),
        session_id,
        (skipped_article, repeated_article),
        replay_count=0,
        now=now,
    )

    assert len(database.added) == 1
    tracked = database.added[0]
    assert tracked.word_text == "a"
    assert tracked.error_count == 1
    assert tracked.last_error_session_id == session_id


def test_difficult_word_list_defaults_to_latest_session_and_can_show_all(
    monkeypatch,
) -> None:
    learner_id, latest_session_id = uuid4(), uuid4()
    requested_scopes: list[object] = []
    monkeypatch.setattr(service, "authorize_learner_action", lambda *_args: None)
    monkeypatch.setattr(service.repo, "latest_session_id", lambda *_args: latest_session_id)

    def difficult_words(_db, _learner_id, *, session_id=None):
        requested_scopes.append(session_id)
        return []

    monkeypatch.setattr(service.repo, "difficult_words", difficult_words)

    latest = service.list_difficult_words(object(), object(), learner_id)
    all_sessions = service.list_difficult_words(object(), object(), learner_id, all_sessions=True)

    assert latest.items == []
    assert all_sessions.items == []
    assert requested_scopes == [latest_session_id, None]


def test_difficult_word_list_hides_existing_single_letter_errors_unless_repeated(
    monkeypatch,
) -> None:
    learner_id, session_id = uuid4(), uuid4()
    rows = [
        LearnerDifficultWord(
            id=uuid4(),
            learner_id=learner_id,
            word_text="a",
            normalized_word="a",
            error_count=1,
            replay_count=0,
            hesitation_count=0,
            practice_attempt_count=0,
            last_error_type="skipped",
            is_mastered=False,
        ),
        LearnerDifficultWord(
            id=uuid4(),
            learner_id=learner_id,
            word_text="a",
            normalized_word="a",
            error_count=1,
            replay_count=0,
            hesitation_count=0,
            practice_attempt_count=0,
            last_error_type="repeated",
            is_mastered=False,
        ),
        LearnerDifficultWord(
            id=uuid4(),
            learner_id=learner_id,
            word_text="i",
            normalized_word="i",
            error_count=1,
            replay_count=0,
            hesitation_count=0,
            practice_attempt_count=0,
            last_error_type="mispronounced",
            is_mastered=False,
        ),
        LearnerDifficultWord(
            id=uuid4(),
            learner_id=learner_id,
            word_text="reading",
            normalized_word="reading",
            error_count=1,
            replay_count=0,
            hesitation_count=0,
            practice_attempt_count=0,
            last_error_type="mispronounced",
            is_mastered=False,
        ),
    ]
    monkeypatch.setattr(service, "authorize_learner_action", lambda *_args: None)
    monkeypatch.setattr(service.repo, "latest_session_id", lambda *_args: session_id)
    monkeypatch.setattr(service.repo, "difficult_words", lambda *_args, **_kwargs: rows)

    result = service.list_difficult_words(object(), object(), learner_id)
    all_sessions = service.list_difficult_words(object(), object(), learner_id, all_sessions=True)

    expected_words = ["a", "reading"]
    assert [item.word_text for item in result.items] == expected_words
    assert [item.word_text for item in all_sessions.items] == expected_words
