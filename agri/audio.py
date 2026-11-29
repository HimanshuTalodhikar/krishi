"""Module 1 (audio half): normalisation, voice-activity trimming, low-bandwidth encoding."""
import subprocess
import tempfile
from pathlib import Path


def _ff(args, data: bytes | None = None) -> bytes:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", *args], input=data,
                       capture_output=True, check=False)
    if p.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {p.stderr.decode()[:300]}")
    return p.stdout


def normalize(data: bytes) -> bytes:
    """Any input (WhatsApp OGG/Opus, browser WebM, MP3, WAV) -> 16 kHz mono 16-bit WAV.
    Simple energy-based VAD: trims leading/trailing silence; loudness normalised (EBU R128)."""
    with tempfile.NamedTemporaryFile(suffix=".in") as f:
        f.write(data); f.flush()
        return _ff(["-i", f.name, "-ac", "1", "-ar", "16000",
                    "-af", "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.2,"
                           "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.3,areverse,"
                           "loudnorm=I=-20:TP=-2",
                    "-f", "wav", "-acodec", "pcm_s16le", "pipe:1"])


def duration_s(wav: bytes) -> float:
    # 44-byte WAV header, 16 kHz * 2 bytes
    return max(0.0, (len(wav) - 44) / 32000)


def to_opus(data: bytes, bitrate: str = "20k") -> bytes:
    """Compress a reply for weak connections: mono Opus in OGG (WhatsApp voice-note format)."""
    with tempfile.NamedTemporaryFile(suffix=".in") as f:
        f.write(data); f.flush()
        return _ff(["-i", f.name, "-ac", "1", "-ar", "24000", "-c:a", "libopus", "-b:a", bitrate,
                    "-application", "voip", "-f", "ogg", "pipe:1"])


def add_noise(wav: bytes, snr_db: float) -> bytes:
    """For ASR robustness benchmarks: mix pink noise at a given SNR."""
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        f.write(wav); f.flush()
        vol = 10 ** (-snr_db / 20)
        return _ff(["-i", f.name, "-f", "lavfi", "-i", f"anoisesrc=color=pink:amplitude={vol:.4f}:sample_rate=16000",
                    "-filter_complex", "[0][1]amix=inputs=2:duration=first:normalize=0", "-ac", "1", "-ar", "16000",
                    "-f", "wav", "pipe:1"])
