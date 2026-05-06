import httpx
import io
import soundfile as sf
import numpy as np
from .config import TTS_API_URL

# load ref audio 1 lần

REF_AUDIO_PATH = "/media/nampv1/hdd/data/VoiceGarden/vbee/refined1/hn_male_manhdung_full_24k-st.mp3"
with open(REF_AUDIO_PATH, "rb") as f:
    REF_AUDIO = f.read()


async def call_tts(text: str) -> np.ndarray:
    async with httpx.AsyncClient(timeout=60.0) as client:
        files = {
            "text": (None, text, "application/json"),
            "language": (None, "vi", "application/json"),
            "speed": (None, "1", "application/json"),
            "ref_audio": ("ref.mp3", REF_AUDIO, "audio/mpeg"),
        }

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