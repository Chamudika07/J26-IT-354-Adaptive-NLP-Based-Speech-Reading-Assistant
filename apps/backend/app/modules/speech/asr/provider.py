"""ASR provider implementations: OpenAI Whisper API, faster-whisper, and Web Speech fallback."""

from __future__ import annotations

import importlib
import json
import os
import tempfile
import urllib.error
import urllib.request
from importlib.util import find_spec
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.core.config import Settings
from app.modules.speech.alignment import WordTimestamp
from app.modules.speech.asr.base import (
    MAX_AUDIO_BYTES,
    SUPPORTED_AUDIO_CONTENT_TYPES,
    ASRInputError,
    ASRProvider,
    ASRTranscriptionResult,
    ASRUnavailableError,
    AudioUpload,
)


def _validate_audio_upload(audio: AudioUpload) -> None:
    if not audio.data:
        raise ASRInputError("Empty audio upload")
    if len(audio.data) > MAX_AUDIO_BYTES:
        raise ASRInputError("Audio upload exceeds size limit")
    base_type = audio.content_type.split(";", 1)[0].strip().lower()
    if base_type not in SUPPORTED_AUDIO_CONTENT_TYPES:
        raise ASRInputError("Unsupported audio media type")


def _encode_multipart(
    fields: dict[str, str | list[str]],
    file_field: str,
    audio: AudioUpload,
) -> tuple[bytes, str]:
    boundary = f"----ReadBuddyBoundary{uuid4().hex}"
    chunks: list[bytes] = []
    for key, value in fields.items():
        values = value if isinstance(value, list) else [value]
        for item in values:
            chunks.append(
                f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n'
                f"{item}\r\n".encode()
            )
    safe_name = f"segment{audio.extension()}"
    base_type = audio.content_type.split(";", 1)[0].strip().lower()
    chunks.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; '
        f'filename="{safe_name}"\r\nContent-Type: {base_type}\r\n\r\n'.encode()
    )
    chunks.append(audio.data)
    chunks.append(f"\r\n--{boundary}--\r\n".encode())
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


class OpenAIWhisperProvider:
    """Transcribes WAV/WebM audio using OpenAI Audio Transcriptions API."""

    def __init__(
        self,
        api_key: str,
        *,
        model: str = "whisper-1",
        timeout_seconds: int = 30,
        endpoint_url: str = "https://api.openai.com/v1/audio/transcriptions",
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._endpoint_url = endpoint_url

    def transcribe_audio(
        self, audio: AudioUpload, *, language_tag: str = "en"
    ) -> ASRTranscriptionResult:
        _validate_audio_upload(audio)
        language_code = language_tag.split("-", 1)[0].lower() or "en"
        body, content_type = _encode_multipart(
            {
                "model": self._model,
                "language": language_code,
                "response_format": "verbose_json",
                "timestamp_granularities[]": ["word"],
            },
            "file",
            audio,
        )
        request = urllib.request.Request(
            self._endpoint_url,
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": content_type,
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout_seconds) as resp:
                raw_payload = resp.read().decode("utf-8")
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ASRUnavailableError("Speech recognition service unavailable") from exc

        try:
            payload: dict[str, Any] = json.loads(raw_payload)
        except json.JSONDecodeError as exc:
            raise ASRUnavailableError("Invalid speech recognition response") from exc

        try:
            transcript = str(payload.get("text") or "").strip()
            timestamps: list[WordTimestamp] = []
            for entry in payload.get("words") or ():
                if isinstance(entry, dict) and entry.get("word"):
                    start_s = float(entry.get("start", 0.0))
                    end_s = float(entry.get("end", start_s))
                    timestamps.append(
                        WordTimestamp(
                            word=str(entry["word"]).strip(),
                            start_ms=max(0, int(round(start_s * 1000))),
                            end_ms=max(0, int(round(end_s * 1000))),
                        )
                    )
            duration_val = payload.get("duration")
            duration_ms = (
                int(round(float(duration_val) * 1000)) if duration_val is not None else None
            )
        except (OverflowError, TypeError, ValueError) as exc:
            raise ASRUnavailableError("Invalid speech recognition response") from exc
        return ASRTranscriptionResult(
            transcript=transcript,
            word_timestamps=tuple(timestamps),
            provider_name="openai_whisper",
            duration_ms=duration_ms,
        )


class FasterWhisperProvider:
    """Transcribes WAV/WebM audio locally if the optional faster-whisper package is installed."""

    def __init__(self, model_size: str = "base") -> None:
        self._model_size = model_size
        self._model: Any = None

    @staticmethod
    def is_available() -> bool:
        return find_spec("faster_whisper") is not None

    def _get_model(self) -> Any:
        if self._model is None:
            try:
                module = importlib.import_module("faster_whisper")
            except ImportError as exc:
                raise ASRUnavailableError("faster-whisper is not installed") from exc
            self._model = module.WhisperModel(self._model_size, device="cpu", compute_type="int8")
        return self._model

    def transcribe_audio(
        self, audio: AudioUpload, *, language_tag: str = "en"
    ) -> ASRTranscriptionResult:
        _validate_audio_upload(audio)
        model = self._get_model()
        language_code = language_tag.split("-", 1)[0].lower() or "en"
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(suffix=audio.extension(), delete=False) as handle:
                handle.write(audio.data)
                tmp_path = Path(handle.name)
            segments, info = model.transcribe(
                str(tmp_path),
                language=language_code,
                word_timestamps=True,
            )
            parts: list[str] = []
            timestamps: list[WordTimestamp] = []
            for segment in segments:
                seg_text = str(getattr(segment, "text", "")).strip()
                if seg_text:
                    parts.append(seg_text)
                for word in getattr(segment, "words", None) or ():
                    w_text = str(getattr(word, "word", "")).strip()
                    if w_text:
                        start_ms = max(0, int(round(float(getattr(word, "start", 0.0)) * 1000)))
                        end_ms = max(0, int(round(float(getattr(word, "end", 0.0)) * 1000)))
                        timestamps.append(
                            WordTimestamp(word=w_text, start_ms=start_ms, end_ms=end_ms)
                        )
            duration_s = getattr(info, "duration", None)
            duration_ms = int(round(float(duration_s) * 1000)) if duration_s is not None else None
            return ASRTranscriptionResult(
                transcript=" ".join(parts).strip(),
                word_timestamps=tuple(timestamps),
                provider_name="faster_whisper",
                duration_ms=duration_ms,
            )
        except ASRUnavailableError:
            raise
        except Exception as exc:
            raise ASRUnavailableError("Local speech recognition failed") from exc
        finally:
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)


class AdaptiveASRProvider:
    """Routes to client transcript fallback when provided, else OpenAI Whisper or faster-whisper."""

    def __init__(
        self,
        *,
        openai_provider: OpenAIWhisperProvider | None = None,
        local_provider: FasterWhisperProvider | None = None,
    ) -> None:
        self._openai_provider = openai_provider
        self._local_provider = local_provider

    def transcribe(
        self,
        *,
        audio: AudioUpload | None = None,
        transcript: str | None = None,
        word_timestamps: list[WordTimestamp] | None = None,
        language_tag: str = "en",
        duration_ms: int | None = None,
    ) -> ASRTranscriptionResult:
        if transcript is not None:
            return ASRTranscriptionResult(
                transcript=transcript.strip(),
                word_timestamps=tuple(word_timestamps or ()),
                provider_name="client_transcript",
                duration_ms=duration_ms,
            )
        if audio is None:
            raise ASRInputError("Provide either an audio upload or a client transcript")
        if self._openai_provider is not None:
            return self._openai_provider.transcribe_audio(audio, language_tag=language_tag)
        if self._local_provider is not None and self._local_provider.is_available():
            return self._local_provider.transcribe_audio(audio, language_tag=language_tag)
        raise ASRUnavailableError(
            "No server ASR provider configured; submit client transcript fallback or configure "
            "OPENAI_API_KEY / faster-whisper"
        )


def build_asr_provider(settings: Settings) -> ASRProvider:
    """Build the runtime ASR provider from validated Settings or environment."""
    raw_key = (
        settings.openai_api_key.get_secret_value()
        if settings.openai_api_key is not None
        else os.environ.get("OPENAI_API_KEY")
    )
    cleaned_key = raw_key.strip() if raw_key and raw_key.strip() else None
    openai_provider = (
        OpenAIWhisperProvider(
            cleaned_key,
            model=settings.speech_whisper_model,
            timeout_seconds=settings.speech_asr_timeout_seconds,
        )
        if cleaned_key is not None
        else None
    )
    local_provider = FasterWhisperProvider() if FasterWhisperProvider.is_available() else None
    return AdaptiveASRProvider(
        openai_provider=openai_provider,
        local_provider=local_provider,
    )
