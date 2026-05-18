import re
from .config import CHUNK_TEXT_LEN, ENABLE_SENTENCE_GROUPING

def split_text(text: str, max_len=CHUNK_TEXT_LEN, enable_grouping=ENABLE_SENTENCE_GROUPING):
    sentences = re.split(r'(?<=[.!?…;:])\s+|\n+', text)

    chunks = []
    buffer = ""

    for s in sentences:
        s = s.strip()
        if not s:
            continue

        if len(s) > max_len:
            if buffer:
                chunks.append(buffer.strip())
                buffer = ""

            parts = [p.strip() for p in re.split(r"\s*[;,]\s+", s) if p.strip()]
            if len(parts) > 1:
                for p in parts:
                    if len(p) <= max_len:
                        chunks.append(p)
                    else:
                        words = p.split()
                        cur = ""
                        for w in words:
                            if not cur:
                                cur = w
                            elif len(cur) + 1 + len(w) <= max_len:
                                cur += " " + w
                            else:
                                chunks.append(cur.strip())
                                cur = w

                        if cur:
                            chunks.append(cur.strip())
            else:
                words = s.split()
                cur = ""
                for w in words:
                    if not cur:
                        cur = w
                    elif len(cur) + 1 + len(w) <= max_len:
                        cur += " " + w
                    else:
                        chunks.append(cur.strip())
                        cur = w

                if cur:
                    chunks.append(cur.strip())
            continue

        if enable_grouping:
            candidate = s if not buffer else f"{buffer} {s}"
            if len(candidate) <= max_len:
                buffer = candidate
            else:
                if buffer:
                    chunks.append(buffer.strip())
                buffer = s
        else:
            # Nếu không bật gom nhóm, thêm câu vào chunks ngay
            if buffer:
                chunks.append(buffer.strip())
                buffer = ""
            chunks.append(s)

    if buffer:
        chunks.append(buffer.strip())

    return chunks