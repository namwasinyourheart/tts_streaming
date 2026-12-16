"""Chú thích chỗ ghép giữa các chunk: server gửi meta từng chunk + 1 bản .txt đi kèm wav."""
from .audio_utils import pause_kind
from dataclasses import asdict
from .config import SAMPLE_RATE

_KIND_VI = {
    "end": "HẾT CÂU (ghép tự nhiên, ít lộ)",
    "soft": "GIỮA CÂU, sau dấu phẩy/chấm phẩy (dễ nghe thấy)",
    "none": "GIỮA CỤM, không có dấu câu (rất dễ nghe thấy)",
}


def chunk_meta(index: int, text: str, pos_samples: int, audio, cfg, matcher=None, failed: bool = False) -> dict:
    """pos_samples: số mẫu đã phát trước chunk này. audio: chunk sau hậu xử lý (đã gồm khoảng nghỉ cuối)."""
    kind = pause_kind(text)
    n = 0 if failed else int(audio.size)
    return {
        "type": "chunk", "index": index, "text": text, "failed": failed,
        "start_s": round(pos_samples / SAMPLE_RATE, 3), "dur_s": round(n / SAMPLE_RATE, 3),
        "kind": kind, "pause_ms": cfg.pause_ms(kind) if cfg.smooth else 0, "pitch": getattr(matcher, "last", None),
    }


def format_annotation(metas: list, cfg=None) -> str:
    total = sum(m["dur_s"] for m in metas)
    n_join = max(0, len(metas) - 1)
    mid = sum(1 for m in metas[:-1] if m["kind"] != "end")
    out = [
        f"# Chú thích chỗ ghép (sample_rate={SAMPLE_RATE}, mono). Thời gian tính từ đầu file wav.",
        f"# {len(metas)} chunk, {n_join} chỗ ghép ({mid} chỗ ghép giữa câu), tổng {total:.2f}s.",
        "# Mỗi chunk là 1 lần gọi TTS độc lập -> giọng/cao độ/nhịp có thể khác nhau ở chỗ ghép.",
        "# pitch: reg = dịch cao độ (bán cung) để về mức chung của bài; join = dịch ở đầu chunk để khớp đuôi chunk trước; '-' = không chỉnh.",
    ]
    if cfg is not None:
        out += ["# Tham số: " + ", ".join(f"{k}={v}" for k, v in asdict(cfg).items())]
    out.append("")
    for i, m in enumerate(metas):
        end = m["start_s"] + m["dur_s"]
        flag = "  [LỖI: chunk bị bỏ qua, mất đoạn này]" if m["failed"] else ""
        out.append(f"[chunk {m['index']}] {m['start_s']:.2f}s -> {end:.2f}s ({m['dur_s']:.2f}s, {len(m['text'])} ký tự){flag}")
        out.append(f'    "{m["text"]}"')
        if i < len(metas) - 1:
            p = m["pitch"] or {}
            pitch = "-" if not p else f"reg={p['reg_st']:+.2f}st, join={'-' if p.get('join_st') is None else format(p['join_st'], '+.2f') + 'st'}"
            nxt = metas[i + 1]
            out.append(f"  ==== GHÉP {i + 1} @ {nxt['start_s']:.2f}s | {_KIND_VI[m['kind']]} | nghỉ {m['pause_ms']}ms | pitch chunk {nxt['index']}: "
                       + ("-" if not nxt["pitch"] else f"reg={nxt['pitch']['reg_st']:+.2f}st, join={'-' if nxt['pitch'].get('join_st') is None else format(nxt['pitch']['join_st'], '+.2f') + 'st'}")
                       + " ====")
    return "\n".join(out) + "\n"
