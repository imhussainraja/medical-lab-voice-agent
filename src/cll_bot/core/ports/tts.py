from collections.abc import AsyncGenerator
from typing import Protocol


class TextToSpeech(Protocol):
    """Reply text in, audio chunks out. One adapter is built per call and closed when it ends.

    Chunks are 16-bit signed little-endian mono PCM at `sample_rate`. Closing the generator early (the
    caller cut in) stops the line. Raises EndpointError on failure.
    """

    sample_rate: int

    def synthesize(self, text: str) -> AsyncGenerator[bytes, None]: ...

    async def close(self) -> None: ...
