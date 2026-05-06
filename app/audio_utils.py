import numpy as np

def chunk_audio(audio: np.ndarray, chunk_size=2048):
    for i in range(0, len(audio), chunk_size):
        yield audio[i:i+chunk_size].astype("float32").tobytes()