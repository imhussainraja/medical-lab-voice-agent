from typing import Protocol


class SpeechToText(Protocol):
    """One utterance of audio in, Roman Urdu text out.

    `audio` is 16-bit signed little-endian mono PCM at `sample_rate`. Raises EndpointError on failure.
    """

    sample_rate: int

    async def transcribe(self, audio: bytes) -> str: ...
