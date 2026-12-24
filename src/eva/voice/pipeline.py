from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class AssistantState(StrEnum):
    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"


@dataclass
class VoiceConfig:
    wake_word: str = "eva"
    language: str = "it"
    stt_engine: str = "faster_whisper"  # faster_whisper | disabled
    tts_engine: str = "piper"  # piper | edge_tts | disabled
    piper_voice_model: str = "models/it_IT-paola-medium.onnx"


class STTProvider(Protocol):
    async def transcribe_pcm(self, pcm_bytes: bytes, sample_rate: int = 16000) -> str: ...


class TTSProvider(Protocol):
    async def synthesize_to_wav(self, text: str) -> bytes: ...


StateCallback = Callable[[AssistantState], Awaitable[None]]
TranscriptCallback = Callable[[str], Awaitable[None]]


class VoicePipeline:
    def __init__(
        self,
        config: VoiceConfig,
        stt: STTProvider,
        tts: TTSProvider,
        on_state_change: StateCallback,
        on_transcript: TranscriptCallback,
    ) -> None:
        self.config = config
        self.stt = stt
        self.tts = tts
        self.on_state_change = on_state_change
        self.on_transcript = on_transcript

    def matches_wake_word(
        self, transcript: str, require_wake_word: bool = True
    ) -> tuple[bool, str]:
        cleaned = transcript.strip()
        lowered = cleaned.lower()
        wake = self.config.wake_word.strip().lower()

        if not require_wake_word or not wake:
            return True, cleaned

        if lowered.startswith(wake):
            remainder = cleaned[len(wake) :].lstrip(" ,.:;-")
            return True, remainder or cleaned
        return False, cleaned

    async def handle_audio_turn(
        self, pcm_bytes: bytes, require_wake_word: bool = True
    ) -> str | None:
        await self.on_state_change(AssistantState.LISTENING)
        text = (await self.stt.transcribe_pcm(pcm_bytes)).strip()
        if not text:
            await self.on_state_change(AssistantState.IDLE)
            return None

        accepted, command = self.matches_wake_word(text, require_wake_word=require_wake_word)
        if not accepted:
            await self.on_state_change(AssistantState.IDLE)
            return None

        await self.on_transcript(command)
        return command

    async def speak(self, text: str) -> bytes:
        await self.on_state_change(AssistantState.SPEAKING)
        try:
            return await self.tts.synthesize_to_wav(text)
        finally:
            await self.on_state_change(AssistantState.IDLE)
