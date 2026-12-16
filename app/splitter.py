import re
from math import ceil
from .config import CHUNK_TEXT_LEN, CHUNK_IDEAL_LEN, ENABLE_SENTENCE_GROUPING, FIRST_CHUNK_LEN, MIN_CHUNK_LEN

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?…;])\s+|\n+")
_COMMA_SPLIT_RE = re.compile(r"(?<=[,;:])\s+")
_COLON_SPLIT_RE = re.compile(r"(?<=:)\s+")


def _wrap_words(text: str, max_len: int, chunks: list):
    """Cắt theo từ thành n phần đều nhau (không để lại đuôi vài ký tự như greedy)."""
    words = text.split()
    n = max(1, ceil(len(text) / max_len))
    target = len(text) / n
    cur = ""
    for w in words:
        if not cur:
            cur = w
            continue
        joined = len(cur) + 1 + len(w)
        # sang chunk mới khi vượt max, hoặc khi thêm từ làm lệch target xa hơn dừng lại
        if joined > max_len or (len(cur) >= target * 0.85 and joined - target > target - len(cur)):
            chunks.append(cur)
            cur = w
        else:
            cur += " " + w
    if cur:
        chunks.append(cur)


def _merge_short(chunks: list, max_len: int, min_len: int) -> list:
    """Gộp chunk quá ngắn vào chunk liền kề nếu không vượt max_len."""
    out = []
    for c in chunks:
        if out and (len(c) < min_len or len(out[-1]) < min_len) and len(out[-1]) + 1 + len(c) <= max_len:
            out[-1] += " " + c
        else:
            out.append(c)
    return out


def _shorten_first(chunks: list, first_len: int, min_len: int) -> list:
    """Tách chunk đầu ở dấu phẩy (hoặc khoảng trắng) gần first_len nhất để TTS trả audio sớm."""
    if not chunks or first_len <= 0 or len(chunks[0]) <= first_len * 1.3:
        return chunks
    c = chunks[0]
    cut = max(c.rfind(",", 0, first_len + 1), c.rfind(";", 0, first_len + 1))
    cut = cut + 1 if cut >= min_len - 1 else c.rfind(" ", 0, first_len + 1)
    if cut < min_len:
        return chunks
    head, tail = c[:cut].strip(), c[cut:].strip()
    return [head, tail] + chunks[1:] if tail else chunks


def split_sentences(text: str) -> list:
    """Layer 1 (regex fallback): split raw text into sentences."""
    return _SENTENCE_SPLIT_RE.split(text)


def pack_units(sentences: list, max_len=CHUNK_TEXT_LEN, ideal_len=CHUNK_IDEAL_LEN,
               enable_grouping=ENABLE_SENTENCE_GROUPING, first_len=FIRST_CHUNK_LEN, min_len=MIN_CHUNK_LEN) -> list:
    """Layer 2+3: pack sentences into chunks.

    - aim for ideal_len, hard cap at max_len
    - long units are split by , ; : before flushing the current buffer
    """
    if ideal_len is None or ideal_len <= 0:
        ideal_len = int(max_len * 0.85)
    if ideal_len > max_len:
        ideal_len = max_len

    chunks = []
    buffer = ""

    def flush():
        nonlocal buffer
        if buffer:
            chunks.append(buffer.strip())
            buffer = ""

    def _split_long_unit(unit: str):
        # Try to split by comma/semicolon/colon first (prefer natural breaks)
        parts = [p.strip() for p in _COMMA_SPLIT_RE.split(unit) if p.strip()]
        if len(parts) > 1:
            return parts
        # Also try colon as soft break if comma/semicolon didn't split
        parts = [p.strip() for p in _COLON_SPLIT_RE.split(unit) if p.strip()]
        if len(parts) > 1:
            return parts
        return None

    def append_unit(unit: str):
        nonlocal buffer
        unit = unit.strip()
        if not unit:
            return

        if len(unit) > max_len:
            # Prefer splitting the long unit first instead of flushing current buffer
            parts = _split_long_unit(unit)
            if parts and len(parts) > 1:
                # câu dài bắt đầu ở chunk mới: không để cụm đầu câu (vd "Sáng 11/12,") dính vào đuôi câu trước
                # rồi bị cắt ngay sau đó, vì chỗ nối giữa câu nghe rõ hơn chỗ nối ở hết câu
                flush()
                for p in parts:
                    append_unit(p)
                return
            # No good split points, flush buffer only if necessary
            if buffer:
                flush()
            _wrap_words(unit, max_len, chunks)
            return

        if enable_grouping:
            candidate = unit if not buffer else f"{buffer} {unit}"
            if len(candidate) <= ideal_len:
                buffer = candidate
                return
            # Vượt ideal -> flush, unit mở buffer mới
            # (chunk gom luôn <= ideal; unit đơn lẻ 256..300 tự thành chunk <= max)
            flush()
            buffer = unit
            return
        else:
            flush()
            chunks.append(unit)

    for s in sentences:
        append_unit(s)

    if buffer:
        chunks.append(buffer.strip())

    chunks = _merge_short(chunks, max_len, min_len)
    return _shorten_first(chunks, first_len, min_len)


def split_text(text: str, max_len=CHUNK_TEXT_LEN, ideal_len=CHUNK_IDEAL_LEN,
               enable_grouping=ENABLE_SENTENCE_GROUPING, first_len=FIRST_CHUNK_LEN, min_len=MIN_CHUNK_LEN) -> list:
    """Full local pipeline: regex sentence split + pack (fallback path)."""
    return pack_units(split_sentences(text), max_len, ideal_len, enable_grouping, first_len, min_len)
