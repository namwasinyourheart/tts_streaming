import re
from math import ceil
from .config import CHUNK_TEXT_LEN, CHUNK_IDEAL_LEN, ENABLE_SENTENCE_GROUPING, FIRST_CHUNK_LEN, MIN_CHUNK_LEN

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?…;])\s+|\n+")
_COMMA_SPLIT_RE = re.compile(r"(?<=[,;:])\s+")
_COLON_SPLIT_RE = re.compile(r"(?<=:)\s+")


# Từ thường mở đầu một cụm mới: ưu tiên cắt chunk ngay trước chúng
_BREAK_BEFORE = {"và", "với", "nhằm", "để", "cho", "của", "trong", "tại", "khi", "nhưng", "nên", "do", "bởi",
                 "nếu", "đồng", "cũng", "theo", "từ", "đến", "sau", "về", "trên", "dưới", "bằng", "mà", "hoặc", "hay"}

try:
    from pyvi import ViTokenizer
except ImportError:  # shortcut: không có pyvi thì cắt theo âm tiết như cũ, cài pyvi để không cắt giữa từ ghép
    ViTokenizer = None


def _word_units(text: str) -> list:
    """Tách theo khoảng trắng, nhưng dính lại các âm tiết thuộc cùng từ ghép (tăng trưởng, kế hoạch...)."""
    words = text.split()
    if ViTokenizer is None or len(words) < 2:
        return words
    # dãy (âm tiết, dính với âm tiết trước?) từ pyvi
    syl = []
    for tok in ViTokenizer.tokenize(text).split():
        for k, part in enumerate(tok.split("_")):
            syl.append((part, k > 0))
    units, i = [], 0
    for w in words:
        acc, first, j = "", None, i
        while j < len(syl) and len(acc) < len(w):
            acc += syl[j][0]
            first = syl[j][1] if first is None else first
            j += 1
        if acc != w:  # lệch với pyvi: bỏ qua gộp từ ghép cho cả câu
            return words
        i = j
        if first and units:
            units[-1] += " " + w
        else:
            units.append(w)
    return units


def _wrap_words(text: str, max_len: int, chunks: list):
    """Cắt thành n phần đều nhau, không cắt giữa từ ghép, ưu tiên cắt trước giới từ/liên từ."""
    units = _word_units(text)
    ln = lambda a, b: len(" ".join(units[a:b]))
    s, i = 0, 1
    while i < len(units):
        rest = ln(s, len(units))  # mỗi lần bắt đầu chunk mới tính lại mục tiêu cho phần còn lại
        target = rest / max(1, ceil(rest / max_len))
        cur = ln(s, i)
        joined = cur + 1 + len(units[i])
        if joined > max_len or (cur >= target * 0.85 and joined - target > target - cur):
            j = i  # lùi tối đa 6 đơn vị để cắt trước giới từ/liên từ, miễn chunk còn đủ dài
            for k in range(i, max(s + 1, i - 6), -1):
                if ln(s, k) < target * 0.6:
                    break
                u = units[k].split()[0].lower()
                if u in _BREAK_BEFORE or (u == "so" and units[k].lower() in ("so với", "so")):
                    j = k
                    break
            chunks.append(" ".join(units[s:j]))
            s, i = j, j + 1
        else:
            i += 1
    if s < len(units):
        chunks.append(" ".join(units[s:]))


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
