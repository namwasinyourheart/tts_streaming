import numpy as np

def chunk_audio(audio: np.ndarray, chunk_size=2048):
    for i in range(0, len(audio), chunk_size):
        yield audio[i:i+chunk_size].astype("float32").tobytes()


def pause_kind(text: str) -> str:
    """Loại chỗ ngắt sau chunk theo dấu câu cuối: end (hết câu) | soft (dấu phẩy...) | none (cắt giữa cụm)."""
    last = text.rstrip().rstrip("\"”’)»]").rstrip()[-1:]
    return "end" if last in ".!?…" else "soft" if last in ",;:" else "none"


def smooth_chunk(audio: np.ndarray, text: str, cfg) -> np.ndarray:
    """Cắt lặng đầu/cuối, fade ngắn, chèn khoảng nghỉ theo dấu câu cuối của `text` (chunk gốc)."""
    from .config import SAMPLE_RATE, KEEP_EDGE_MS
    if audio.size == 0:
        return audio
    ms = lambda v: int(SAMPLE_RATE * v / 1000)
    peak = float(np.abs(audio).max())
    if peak > 0:
        idx = np.flatnonzero(np.abs(audio) > peak * 10 ** (cfg.silence_db / 20))
        k = ms(KEEP_EDGE_MS)
        audio = audio[max(0, idx[0] - k): idx[-1] + 1 + k]
    audio = audio.astype("float32", copy=True)
    f = min(ms(cfg.fade_ms), audio.size // 2)
    if f:
        audio[:f] *= np.linspace(0, 1, f, dtype="float32")
        audio[-f:] *= np.linspace(1, 0, f, dtype="float32")
    kind = pause_kind(text)
    return np.concatenate([audio, np.zeros(ms(cfg.pause_ms(kind)), dtype="float32")])
