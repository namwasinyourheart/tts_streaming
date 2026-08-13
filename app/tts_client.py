import httpx
import io
import soundfile as sf
import numpy as np
from .config import TTS_API_URL, REF_TEXT, REF_AUDIO_PATH

# load ref audio 1 lần (default)
print(f"DEBUG: Loading default REF_AUDIO_PATH: {REF_AUDIO_PATH}")
print(f"DEBUG: Using default REF_TEXT: {REF_TEXT}")
with open(REF_AUDIO_PATH, "rb") as f:
    DEFAULT_REF_AUDIO = f.read()


async def call_tts(text: str, ref_text: str = REF_TEXT, ref_audio: bytes = DEFAULT_REF_AUDIO, use_text_normalization: bool = False) -> np.ndarray:
    async with httpx.AsyncClient(timeout=60.0) as client:
        files = {
            "text": (None, text, "application/json"),
            "language": (None, "vi", "application/json"),
            "speed": (None, "1", "application/json"),
            "ref_audio": ("ref.mp3", ref_audio, "audio/mpeg"),
            "text_normalization": (None, str(use_text_normalization).lower(), "application/json"),
        }

        if ref_text:
            files["ref_text"] = (None, ref_text, "application/json")

        resp = await client.post(
            TTS_API_URL,
            headers={"accept": "audio/wav"},
            files=files
        )

        resp.raise_for_status()

        # decode wav → numpy float32
        audio, sr = sf.read(io.BytesIO(resp.content), dtype="float32")

        # mono
        if len(audio.shape) > 1:
            audio = audio.mean(axis=1)

        return audio