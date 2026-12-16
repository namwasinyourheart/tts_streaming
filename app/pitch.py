"""Hiệu chỉnh cao độ giữa các chunk (mỗi chunk TTS độc lập nên cao độ đầu/cuối chunk lệch nhau vài bán cung).

Dùng Praat PSOLA (parselmouth): nhân pitch tier với offset theo thời gian
  offset(t) = reg + (join - reg) * w(t)
  reg  : đưa cao độ trung vị của chunk về trung vị đang chạy của cả bài (giữ cùng "register")
  join : đưa 0.2s đầu chunk về cao độ 0.2s cuối chunk trước; giữ HOLD_S rồi giảm dần (cosine) trong RAMP_S về reg
Stateful theo từng request: phải gọi theo ĐÚNG thứ tự chunk.
"""
import re
import numpy as np
import parselmouth
from parselmouth.praat import call


_SENT_END = re.compile(r'[.!?…]["”’)»\]]*\s*$')
FLOOR, CEIL, STEP = 75, 400, 0.01


def _f0(audio: np.ndarray, sr: int) -> np.ndarray:
    s = parselmouth.Sound(audio.astype("float64"), sr)
    return s.to_pitch(time_step=STEP, pitch_floor=FLOOR, pitch_ceiling=CEIL).selected_array["frequency"]


def _med(v: np.ndarray):
    v = v[v > 0]
    return float(np.median(v)) if v.size else None


def _st(a: float, b: float) -> float:
    return 12 * np.log2(a / b)


def _shift(audio: np.ndarray, sr: int, offset_st) -> np.ndarray:
    s = parselmouth.Sound(audio.astype("float64"), sr)
    m = call(s, "To Manipulation", STEP, FLOOR, CEIL)
    pt = call(m, "Extract pitch tier")
    n = call(pt, "Get number of points")
    if n == 0:
        return audio
    new = call("Create PitchTier", "t", s.xmin, s.xmax)
    for i in range(1, n + 1):
        t = call(pt, "Get time from index", i)
        call(new, "Add point", t, call(pt, "Get value at index", i) * 2 ** (offset_st(t) / 12))
    call([new, m], "Replace pitch tier")
    return call(m, "Get resynthesis (overlap-add)").values[0].astype("float32")


class PitchMatcher:
    def __init__(self, sr: int, cfg):
        self.sr = sr
        self.cfg = cfg
        self.meds = []          # trung vị f0 của các chunk đã xử lý (trước khi shift)
        self.prev_end = None    # f0 0.2s cuối của chunk trước (sau khi shift)
        self.prev_text = ""
        self.last = None        # {'reg_st','join_st'} của chunk vừa xử lý (None = không chỉnh)

    def process(self, audio: np.ndarray, text: str) -> np.ndarray:
        """Chạy trong thread (CPU-bound). Lỗi bất kỳ -> trả audio gốc, không làm hỏng stream."""
        self.last = None
        try:
            return self._process(audio, text)
        except Exception as e:
            print(f"PitchMatcher: bỏ qua chunk ({e!r})")
            return audio
        finally:
            self.prev_text = text

    def _process(self, audio: np.ndarray, text: str) -> np.ndarray:
        if audio.size < self.sr * 0.3:   # quá ngắn để đo cao độ
            return audio
        f0 = _f0(audio, self.sr)
        med = _med(f0)
        if med is None:
            return audio
        self.meds.append(med)
        reg = float(np.clip(_st(float(np.median(self.meds)), med), -self.cfg.pitch_max_reg_st, self.cfg.pitch_max_reg_st))
        join = reg
        after_sentence = bool(_SENT_END.search(self.prev_text))
        if self.prev_end is not None and (self.cfg.pitch_scope == "all" or not after_sentence):
            start = _med(f0[:20])
            if start is not None:
                join = float(np.clip(_st(self.prev_end, start), -self.cfg.pitch_max_join_st, self.cfg.pitch_max_join_st))

        def offset(t):
            w = 1.0 if t < self.cfg.pitch_hold_s else 0.5 * (1 + np.cos(np.pi * min(1.0, (t - self.cfg.pitch_hold_s) / self.cfg.pitch_ramp_s)))
            return reg + (join - reg) * w

        out = _shift(audio, self.sr, offset) if (abs(reg) > 0.15 or abs(join) > 0.15) else audio
        self.last = {"reg_st": round(reg, 2), "join_st": round(join, 2) if join != reg else None}
        # đo lại trên audio đã shift (không dùng giá trị dự đoán, vì tracker/PSOLA không chính xác tuyệt đối)
        self.prev_end = _med(_f0(out[-int(self.sr * 0.4):], self.sr)[-20:]) or self.prev_end
        return out
