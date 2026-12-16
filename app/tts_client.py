import asyncio
import httpx
import io
import soundfile as sf
import numpy as np
from math import gcd
from scipy.signal import resample_poly
from .config import TTS_BACKEND, TTS_API_URL, REF_TEXT, REF_AUDIO_PATH, OMNI_URL, ZEROTTS_URL, ZEROTTS_VOICE, SAMPLE_RATE, TTS_RETRIES

# load ref audio 1 lần (default)
print(f"DEBUG: Loading default REF_AUDIO_PATH: {REF_AUDIO_PATH}")
print(f"DEBUG: Using default REF_TEXT: {REF_TEXT}")
with open(REF_AUDIO_PATH, "rb") as f:
    DEFAULT_REF_AUDIO = f.read()

# 1 client dùng chung: tái sử dụng kết nối/TLS giữa các chunk
_client: httpx.AsyncClient | None = None


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=120.0, limits=httpx.Limits(max_keepalive_connections=32))
    return _client


def _decode(content: bytes) -> np.ndarray:
    """wav bytes -> mono float32 ở SAMPLE_RATE (CPU-bound, chạy trong thread)."""
    audio, sr = sf.read(io.BytesIO(content), dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    if sr != SAMPLE_RATE:
        g = gcd(sr, SAMPLE_RATE)
        audio = resample_poly(audio, SAMPLE_RATE // g, sr // g).astype("float32")
    return audio


async def _call_once(text: str, ref_text: str, ref_audio: bytes, voice: str | None, backend: str) -> np.ndarray:
    client = _get_client()
    if backend == "omnivoice_ngrok":  # "stream" phía server vẫn trả cả file nên không có lợi gì
        payload = {"input": text, "language": "vi", "response_format": "wav", "stream": "true",
                   **({"voice": voice} if voice else {})}
        resp = await client.post(OMNI_URL, json=payload,
                                 headers={"ngrok-skip-browser-warning": "true"})
    elif backend == "zerotts":  # ref_text/ref_audio ignored: no voice cloning
        voice = ZEROTTS_VOICE if voice is None else voice
        payload = {"text": text, **({"voice": voice} if voice else {})}
        resp = await client.post(ZEROTTS_URL, json=payload,
                                 headers={"ngrok-skip-browser-warning": "true"})
    else:
        files = {
            "text": (None, text, "application/json"),
            "language": (None, "vi", "application/json"),
            "speed": (None, "1", "application/json"),
            "ref_audio": ("ref.mp3", ref_audio, "audio/mpeg"),
            # TN remote luôn tắt: service đã normalize local bằng Teno
            "text_normalization": (None, "false", "application/json"),
        }
        if ref_text:
            files["ref_text"] = (None, ref_text, "application/json")
        resp = await client.post(TTS_API_URL, headers={"accept": "audio/wav"}, files=files)
    resp.raise_for_status()
    return await asyncio.to_thread(_decode, resp.content)


async def call_tts(text: str, ref_text: str = REF_TEXT, ref_audio: bytes = DEFAULT_REF_AUDIO, voice: str | None = None,
                   backend: str = TTS_BACKEND) -> np.ndarray:
    """Gọi TTS, retry TTS_RETRIES lần (backoff 0.5s, 1s, ...) khi lỗi mạng/5xx."""
    for attempt in range(TTS_RETRIES + 1):
        try:
            return await _call_once(text, ref_text, ref_audio, voice, backend)
        except (httpx.HTTPError, RuntimeError) as e:
            if attempt == TTS_RETRIES:
                raise
            print(f"call_tts retry {attempt + 1}/{TTS_RETRIES}: {e!r}")
            await asyncio.sleep(0.5 * (attempt + 1))
