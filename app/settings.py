"""Tham số chỉnh được theo từng request (UI gửi trong field "settings"). Mặc định lấy từ config.py.

Validate ở đây vì đây là input từ client: khoá lạ -> lỗi, số bị kẹp vào [lo, hi], sai kiểu -> lỗi.
"""
from dataclasses import dataclass, asdict
from . import config as C

BACKENDS = ["zerotts", "omnivoice_ngrok", "omnivoice"]
ZEROTTS_VOICES = ["", "baotrang", "giahuy", "hamy", "huuduc", "kimoanh", "maichi", "quangminh", "tiendat"]


@dataclass
class Settings:
    no_split: bool = False
    group_sentences: bool = C.ENABLE_SENTENCE_GROUPING
    chunk_len: int = C.CHUNK_TEXT_LEN
    first_chunk_len: int = C.FIRST_CHUNK_LEN
    min_chunk_len: int = C.MIN_CHUNK_LEN
    smooth: bool = C.SMOOTH_CHUNKS
    silence_db: float = C.SILENCE_DB
    fade_ms: int = C.FADE_MS
    pause_end_ms: int = C.PAUSE_MS["end"]
    pause_soft_ms: int = C.PAUSE_MS["soft"]
    pause_none_ms: int = C.PAUSE_MS["none"]
    pitch_match: bool = C.PITCH_MATCH
    pitch_scope: str = C.PITCH_MATCH_SCOPE
    pitch_hold_s: float = C.PITCH_HOLD_S
    pitch_ramp_s: float = C.PITCH_RAMP_S
    pitch_max_join_st: float = C.PITCH_MAX_JOIN_ST
    pitch_max_reg_st: float = C.PITCH_MAX_REG_ST
    stream_parallel: int = C.STREAM_PARALLEL
    target_lead_s: float = C.STREAM_TARGET_LEAD_SEC
    zerotts_voice: str = C.ZEROTTS_VOICE
    backend: str = C.TTS_BACKEND

    @property
    def ideal_len(self) -> int:
        return int(self.chunk_len * 0.85)

    def pause_ms(self, kind: str) -> int:
        return {"end": self.pause_end_ms, "soft": self.pause_soft_ms, "none": self.pause_none_ms}[kind]

    @classmethod
    def from_request(cls, d) -> "Settings":
        s = cls()
        if d is None:
            return s
        if not isinstance(d, dict):
            raise ValueError("settings phải là object")
        for k, v in d.items():
            if k not in SPEC:
                raise ValueError(f"setting không hợp lệ: {k!r}")
            kind, lo, hi = SPEC[k][2], SPEC[k][3], SPEC[k][4]
            if kind == "bool":
                if not isinstance(v, bool):
                    raise ValueError(f"{k} phải là true/false")
            elif kind == "choice":
                if v not in lo:  # với choice, `lo` là danh sách lựa chọn
                    raise ValueError(f"{k} phải thuộc {lo}")
            else:
                if isinstance(v, bool) or not isinstance(v, (int, float)):
                    raise ValueError(f"{k} phải là số")
                v = min(max(v, lo), hi)
                v = int(round(v)) if kind == "int" else float(v)
            setattr(s, k, v)
        return s


# tên: (nhãn, nhóm, kiểu, lo/choices, hi, ghi chú)
SPEC = {
    "no_split": ("Không chia chunk (gọi 1 lần cho cả văn bản)", "Chia chunk", "bool", None, None, "Giọng đồng nhất, không có chỗ ghép; nhưng phải chờ sinh xong cả đoạn mới có tiếng"),
    "group_sentences": ("Gom các câu liền kề vào cùng chunk", "Chia chunk", "bool", None, None, "Bật: gom câu ngắn cho ít chỗ ghép. Tắt: mỗi câu một chunk, chỗ ghép luôn là hết câu"),
    "chunk_len": ("Độ dài chunk tối đa (ký tự)", "Chia chunk", "int", 40, 300, "Dài = ít chỗ ghép nhưng chờ lâu hơn"),
    "first_chunk_len": ("Chunk đầu ngắn (ký tự, 0 = tắt)", "Chia chunk", "int", 0, 150, "Tách chunk đầu để ra tiếng sớm; thêm 1 chỗ ghép"),
    "min_chunk_len": ("Gộp chunk ngắn hơn (ký tự)", "Chia chunk", "int", 0, 60, "Chunk quá ngắn thường cao giọng bất thường"),
    "smooth": ("Làm mịn chỗ nối", "Chỗ nối", "bool", None, None, "Cắt lặng đầu/cuối, fade, chèn nghỉ"),
    "silence_db": ("Ngưỡng lặng (dB)", "Chỗ nối", "float", -70, -20, "Dưới ngưỡng này (so với peak) bị cắt"),
    "fade_ms": ("Fade hai đầu (ms)", "Chỗ nối", "int", 0, 50, ""),
    "pause_end_ms": ("Nghỉ sau hết câu (ms)", "Chỗ nối", "int", 0, 1500, ". ! ? …"),
    "pause_soft_ms": ("Nghỉ sau dấu phẩy (ms)", "Chỗ nối", "int", 0, 1500, ", ; :"),
    "pause_none_ms": ("Nghỉ khi cắt giữa cụm (ms)", "Chỗ nối", "int", 0, 1500, "Chunk không kết thúc bằng dấu câu"),
    "pitch_match": ("Khớp cao độ ở chỗ ghép", "Cao độ", "bool", None, None, "PSOLA; tốn ~70ms/chunk, có thể méo nếu dịch nhiều"),
    "pitch_scope": ("Phạm vi khớp", "Cao độ", "choice", ["clause", "all"], None, "clause = chỉ chỗ ghép giữa câu; all = cả sau dấu chấm"),
    "pitch_hold_s": ("Giữ offset khớp (s)", "Cao độ", "float", 0, 1, "Thời gian đầu chunk giữ đúng cao độ đuôi chunk trước"),
    "pitch_ramp_s": ("Thời gian thả về (s)", "Cao độ", "float", 0.05, 2, "Sau đó giảm dần về mức chung"),
    "pitch_max_join_st": ("Dịch tối đa ở chỗ ghép (bán cung)", "Cao độ", "float", 0, 8, "Càng lớn càng dễ méo"),
    "pitch_max_reg_st": ("Dịch tối đa về mức chung (bán cung)", "Cao độ", "float", 0, 6, ""),
    "stream_parallel": ("Số chunk chạy song song", "Streaming", "int", 1, 4, "ZeroTTS thường chậm hơn khi chạy song song nhiều"),
    "target_lead_s": ("Đệm audio đi trước (s)", "Streaming", "float", 0, 30, "Đủ đệm thì dừng gọi thêm"),
    "backend": ("Model / backend", "Model", "choice", BACKENDS, None, "zerotts = giọng có sẵn; omnivoice_ngrok = OmniVoice (danh sách voice lấy từ server); omnivoice = OmniVoice Modal clone từ ref audio"),
    "zerotts_voice": ("Voice ZeroTTS", "Giọng", "choice", ZEROTTS_VOICES, None, "Chỉ có tác dụng khi backend là zerotts"),
}


def spec_json() -> dict:
    return {
        "defaults": asdict(Settings()),
        "backend": C.TTS_BACKEND,
        "voices": {"zerotts": ZEROTTS_VOICES[1:], "omnivoice": list(C.VOICES), "omnivoice_ngrok": []},
        "spec": {k: {"label": v[0], "group": v[1], "kind": v[2],
                     **({"choices": v[3]} if v[2] == "choice" else {"min": v[3], "max": v[4]} if v[2] in ("int", "float") else {}),
                     "help": v[5]} for k, v in SPEC.items()},
    }
