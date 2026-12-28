from __future__ import annotations

from livekit import rtc


def frame_to_pcm(frame: rtc.AudioFrame, sample_rate: int) -> bytes:
    """Return the frame as 16-bit PCM bytes at `sample_rate`, resampling when needed."""
    if frame.sample_rate == sample_rate:
        return bytes(frame.data)
    resampler = rtc.AudioResampler(frame.sample_rate, sample_rate, num_channels=frame.num_channels)
    frames = [*resampler.push(frame), *resampler.flush()]
    return b"".join(bytes(f.data) for f in frames)
