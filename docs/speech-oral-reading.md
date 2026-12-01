# Guided oral reading

The Component 3 API is mounted at `/api/v1/speech`. Every learner route requires
`Authenticated` and the learner's `learning.interact` authorization.

## Endpoints

- `POST /learners/{learner_id}/sessions` starts a session with target text and a
  `condition_mode` of `no_audio`, `fixed_speed`, or `adaptive_audio`.
- `POST /learners/{learner_id}/sessions/{session_id}/attempts` accepts JSON containing
  a transcript and optional word timestamps, or multipart form data containing an
  uploaded WAV/WebM file. A segment must be a contiguous part of the session text.
- `POST /learners/{learner_id}/sessions/{session_id}/complete` finalizes the metrics
  using the supplied `total_duration_ms` and returns a
  `reading_session_ingest_payload` for Component 4.
- `GET /learners/{learner_id}/difficult-words` lists unmastered words.
- `POST /learners/{learner_id}/difficult-words/{word_id}/practice` records a
  transcript-based pronunciation practice attempt.

Attempt responses align each target word deterministically, detect inter-word
hesitations of at least 2,000 ms, and report accuracy, WER, and correct words per
minute. Adaptive mode may emit `slow_speed`, `replay_word`, `segment_sentence`, and
`syllable_hint` actions. The baseline modes emit no dynamic actions. Feedback is
encouraging and is not diagnostic.

Set `OPENAI_API_KEY` to use the OpenAI Whisper transcription API. If it is unset,
an installed `faster-whisper` package is used for uploaded audio; otherwise, submit
the browser's Web Speech transcript (and optional word timestamps) instead. Raw
audio is not stored in the database; a local transcription uses a temporary file
that is removed after processing. Transcripts and word-level alignment results are
stored with each attempt.

Learner authorization is checked separately from consent. This prototype does not
evaluate consent/assent for speech processing; obtain and implement the applicable
approved policy before using it with real learners. Avoid sending real learner
recordings or transcripts to external ASR providers until that policy and provider
requirements are satisfied.
