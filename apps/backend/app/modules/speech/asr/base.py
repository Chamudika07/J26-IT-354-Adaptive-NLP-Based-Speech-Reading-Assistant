"""Protocol and value types for speech-to-text transcription and client fallbacks."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from app.modules.speech.alignment import WordTimestamp

MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MiB bound for short oral reading segments.
SUPPORTED_AUDIO_CONTENT_TYPES = frozenset(
    {
        "audio/wav",
        "audio/x-wav",
        "audio/wave",
        "audio/vnd.wave",
        "audio/webm",
        "video/webm",
        "audio/ogg",
    }
)


class ASRProviderError(Exception):
    """Base error for ASR failures."""


class ASRUnavailableError(ASRProviderError):
    """Raised when audio transcription is requested but no ASR engine is available."""


class ASRInputError(ASRProviderError):
    """Raised when uploaded audio or transcript inputs are missing or unsupported."""


@dataclass(frozen=True)
class AudioUpload:
    """In-memory bounded audio payload; never persisted to disk permanently or DB."""

    data: bytes
    content_type: str
    filename: str = "segment.wav"

    def extension(self) -> str:
        lower = self.content_type.split(";", 1)[0].strip().lower()
        if "webm" in lower:
            return ".webm"
        if "ogg" in lower:
            return ".ogg"
        return ".wav"


@dataclass(frozen=True)
class ASRTranscriptionResult:
    """Normalized transcription output regardless of server ASR or browser fallback."""

    transcript: str
    word_timestamps: tuple[WordTimestamp, ...] = field(default_factory=tuple)
    provider_name: str = "client_transcript"
    duration_ms: int | None = None


class ASRProvider(Protocol):
    """Protocol implemented by server ASR backends and fallback-capable providers."""

    def transcribe(
        self,
        *,
        audio: AudioUpload | None = None,
        transcript: str | None = None,
        word_timestamps: list[WordTimestamp] | None = None,
        language_tag: str = "en",
        duration_ms: int | None = None,
    ) -> ASRTranscriptionResult: ...
