from dataclasses import dataclass, field

import pytest

from eva.voice.pipeline import AssistantState, VoiceConfig, VoicePipeline


@dataclass
class FakeSTT:
    transcript: str
    calls: list[tuple[bytes, int]] = field(default_factory=list)

    async def transcribe_pcm(self, pcm_bytes: bytes, sample_rate: int = 16000) -> str:
        self.calls.append((pcm_bytes, sample_rate))
        return self.transcript


@dataclass
class FakeTTS:
    wav_bytes: bytes = b"RIFF-FAKE-WAV"
    calls: list[str] = field(default_factory=list)

    async def synthesize_to_wav(self, text: str) -> bytes:
        self.calls.append(text)
        return self.wav_bytes


def test_matches_wake_word_variants() -> None:
    pipeline = VoicePipeline(
        config=VoiceConfig(wake_word="eva"),
        stt=FakeSTT(""),
        tts=FakeTTS(),
        on_state_change=_noop_state,
        on_transcript=_noop_transcript,
    )

    assert pipeline.matches_wake_word("Eva, accendi le luci") == (True, "accendi le luci")
    assert pipeline.matches_wake_word("EVA") == (True, "EVA")
    assert pipeline.matches_wake_word("Ciao, che ore sono?") == (False, "Ciao, che ore sono?")
    assert pipeline.matches_wake_word("Che tempo fa?", require_wake_word=False) == (
        True,
        "Che tempo fa?",
    )


async def _noop_state(_state: AssistantState) -> None:
    return None


async def _noop_transcript(_text: str) -> None:
    return None


@pytest.mark.asyncio
async def test_handle_audio_turn_dispatches_command() -> None:
    states: list[AssistantState] = []
    transcripts: list[str] = []

    async def on_state(state: AssistantState) -> None:
        states.append(state)

    async def on_transcript(text: str) -> None:
        transcripts.append(text)

    stt = FakeSTT("Eva: imposta sveglia alle 7")
    pipeline = VoicePipeline(
        config=VoiceConfig(wake_word="eva"),
        stt=stt,
        tts=FakeTTS(),
        on_state_change=on_state,
        on_transcript=on_transcript,
    )

    cmd = await pipeline.handle_audio_turn(b"pcm-audio")

    assert cmd == "imposta sveglia alle 7"
    assert transcripts == ["imposta sveglia alle 7"]
    assert states == [AssistantState.LISTENING]
    assert stt.calls == [(b"pcm-audio", 16000)]


@pytest.mark.asyncio
async def test_handle_audio_turn_rejects_missing_wake_word() -> None:
    states: list[AssistantState] = []
    transcripts: list[str] = []

    async def on_state(state: AssistantState) -> None:
        states.append(state)

    async def on_transcript(text: str) -> None:
        transcripts.append(text)

    pipeline = VoicePipeline(
        config=VoiceConfig(wake_word="eva"),
        stt=FakeSTT("Ciao Eva, che ore sono?"),
        tts=FakeTTS(),
        on_state_change=on_state,
        on_transcript=on_transcript,
    )

    cmd = await pipeline.handle_audio_turn(b"pcm-audio")

    assert cmd is None
    assert transcripts == []
    assert states == [AssistantState.LISTENING, AssistantState.IDLE]


@pytest.mark.asyncio
async def test_speak_returns_wav_and_resets_state() -> None:
    states: list[AssistantState] = []

    async def on_state(state: AssistantState) -> None:
        states.append(state)

    tts = FakeTTS(wav_bytes=b"wav-data")
    pipeline = VoicePipeline(
        config=VoiceConfig(),
        stt=FakeSTT(""),
        tts=tts,
        on_state_change=on_state,
        on_transcript=_noop_transcript,
    )

    audio = await pipeline.speak("Pronto.")

    assert audio == b"wav-data"
    assert tts.calls == ["Pronto."]
    assert states == [AssistantState.SPEAKING, AssistantState.IDLE]