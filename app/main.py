import os
import sys
import asyncio
import json
import io
import numpy as np
import httpx

# Add project root to sys.path to allow absolute imports
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app.splitter import split_text, pack_units
from app.tts_client import call_tts, _get_client
from app.audio_utils import chunk_audio, smooth_chunk
from app.pitch import PitchMatcher
from app.annotate import chunk_meta, format_annotation
from app.settings import Settings, spec_json, ZEROTTS_VOICES
from app.export_audio import export_audio_bytes
from app.config import (
    MAX_CONCURRENT, 
    DEV_MODE, 
    WS_HEARTBEAT_INTERVAL_SEC,
    TENO_PATH,
    TENO_CACHE_DIR,
    SAMPLE_RATE,
    VOICES,
    TTS_BACKEND,
    OMNI_VOICES_URL,
    REF_AUDIO_PATH,
    REF_TEXT,
    SENT_SPLIT_API_URL,
    SENT_SPLIT_API_TIMEOUT,
)

# Đảm bảo Teno path có mặt trong PYTHONPATH
if TENO_PATH not in sys.path:
    sys.path.insert(1, TENO_PATH)

from fastapi import FastAPI, WebSocket, Request, Response
from fastapi.responses import HTMLResponse
import soundfile as sf
from starlette.websockets import WebSocketDisconnect
# Import dựa trên cấu trúc teno/teno/...
from teno.text_normalization.normalize import Normalizer

app = FastAPI()

# Khởi tạo normalizer
normalizer = Normalizer(
    input_case="cased",
    lang="vi",
    cache_dir=TENO_CACHE_DIR,
    overwrite_cache=False
)

# Cache for loaded reference audio bytes
_ref_audio_cache = {}

def get_ref_audio_bytes(voice_id: str = None) -> tuple[bytes, str]:
    """Get ref audio bytes and ref text for a given voice_id"""
    if voice_id:
        if voice_id not in VOICES:
            raise ValueError(f"Invalid voice_id: '{voice_id}'. Available voice_ids: {list(VOICES.keys())}")
        voice_config = VOICES[voice_id]
        ref_audio_path = voice_config["ref_audio_path"]
        ref_text = voice_config["ref_text"]
    else:
        # Fallback to default
        ref_audio_path = REF_AUDIO_PATH
        ref_text = REF_TEXT
        voice_id = "default"

    # Cache the loaded audio
    if voice_id not in _ref_audio_cache:
        if DEV_MODE:
            print(f"DEBUG: Loading ref audio for voice_id '{voice_id}': {ref_audio_path}")
        with open(ref_audio_path, "rb") as f:
            _ref_audio_cache[voice_id] = f.read()
    
    return _ref_audio_cache[voice_id], ref_text


async def split_text_async(text: str, cfg: Settings) -> tuple[list, str]:
    """Split text into chunks.

    Layer 1: call sentence segmentation API (handles abbreviations like
    'ts.', 'TP.', '50.000đ' that the local regex gets wrong).
    Layer 2+3: pack sentences into chunks locally (ideal/hard length limits,
    long-unit splitting).

    Falls back to the fully local regex pipeline if the API is unavailable.
    """
    if cfg.no_split:
        return ([" ".join(text.split())] if text.strip() else []), "none"
    try:
        async with httpx.AsyncClient(timeout=SENT_SPLIT_API_TIMEOUT) as client:
            resp = await client.post(
                SENT_SPLIT_API_URL,
                json={"text": text, "pack": False},
            )
            resp.raise_for_status()
            sentences = resp.json().get("chunks") or []
        if sentences:
            return [c for c in pack_units(sentences, cfg.chunk_len, cfg.ideal_len, cfg.group_sentences, first_len=cfg.first_chunk_len, min_len=cfg.min_chunk_len) if c.strip()], "sat"
    except Exception as e:
        if DEV_MODE:
            print(f"SENT_SPLIT_API failed, falling back to local regex: {e}")

    return [c for c in split_text(text, cfg.chunk_len, cfg.ideal_len, cfg.group_sentences, first_len=cfg.first_chunk_len, min_len=cfg.min_chunk_len) if c.strip()], "regex"


async def finish_chunk(matcher, audio, text, cfg):
    """Hậu xử lý theo ĐÚNG thứ tự chunk: khớp cao độ với chunk trước (cần trạng thái), rồi cắt lặng/chèn nghỉ."""
    if audio.size == 0:
        return audio
    if matcher is not None:
        audio = await asyncio.to_thread(matcher.process, audio, text)
    return smooth_chunk(audio, text, cfg) if cfg.smooth else audio


def resolve_voice(voice_id, cfg):
    """ZeroTTS: voice_id là tên giọng (không có ref audio). Backend khác: voice clone như cũ."""
    if cfg.backend == "omnivoice_ngrok":
        cfg.zerotts_voice = voice_id or ""  # tên giọng do server OmniVoice tự kiểm tra
        return b"", ""
    if cfg.backend == "zerotts":
        if voice_id:
            if voice_id not in ZEROTTS_VOICES:
                raise ValueError(f"Invalid voice_id: '{voice_id}'. Available: {ZEROTTS_VOICES[1:]}")
            cfg.zerotts_voice = voice_id
        return b"", ""
    return get_ref_audio_bytes(voice_id)


@app.get("/settings")
async def settings_spec():
    """Mặc định + khoảng hợp lệ của các tham số UI có thể chỉnh."""
    d = spec_json()
    try:
        r = await _get_client().get(OMNI_VOICES_URL, headers={"ngrok-skip-browser-warning": "true"})
        r.raise_for_status()
        d["voices"]["omnivoice_ngrok"] = r.json()["voices"]
    except Exception as e:  # server OmniVoice tắt thì chỉ mất lựa chọn này
        print(f"/settings: không lấy được voices OmniVoice: {e!r}")
    return d


@app.get("/", response_class=HTMLResponse)
async def ui():
    html = open(os.path.join(project_root, "static", "index.html"), encoding="utf-8").read()
    return html


@app.websocket("/tts/ws")
async def tts_ws(ws: WebSocket):
    await ws.accept()

    stop_hb = asyncio.Event()

    async def heartbeat():
        while not stop_hb.is_set():
            await asyncio.sleep(WS_HEARTBEAT_INTERVAL_SEC)
            try:
                await ws.send_bytes(b"")
            except Exception:
                return

    hb_task = asyncio.create_task(heartbeat())

    try:
        msg = await ws.receive()
    except WebSocketDisconnect:
        stop_hb.set()
        hb_task.cancel()
        return

    if msg.get("type") == "websocket.disconnect":
        stop_hb.set()
        hb_task.cancel()
        return

    text_payload = msg.get("text")
    if text_payload is None and msg.get("bytes") is not None:
        try:
            text_payload = msg["bytes"].decode("utf-8")
        except UnicodeDecodeError:
            print("/tts: invalid initial payload (bytes not utf-8)", repr(msg))
            stop_hb.set()
            hb_task.cancel()
            await ws.close(code=1003)
            return

    if not text_payload:
        print("/tts: invalid initial payload (empty/non-text)", repr(msg))
        stop_hb.set()
        hb_task.cancel()
        await ws.close(code=1003)
        return

    try:
        data = json.loads(text_payload)
        if isinstance(data, dict):
            full_text = data.get("text", text_payload)
            use_text_normalization = data.get("use_text_normalization", False)
            stream_output = data.get("stream", True)
            voice_id = data.get("voice_id")
        else:
            full_text = text_payload
            use_text_normalization = False
            stream_output = True
            voice_id = None
    except json.JSONDecodeError:
        full_text = text_payload
        use_text_normalization = False
        stream_output = True
        voice_id = None

    # Get ref audio and ref text based on voice_id
    try:
        cfg = Settings.from_request(data.get("settings") if isinstance(data, dict) else None)
        ref_audio_bytes, ref_text = resolve_voice(voice_id, cfg)
    except Exception as e:
        # Trả lỗi về client thay vì để exception làm chết connection
        print(f"/tts/ws error: {e}")
        stop_hb.set()
        hb_task.cancel()
        try:
            await ws.send_json({"error": str(e)})
        except Exception:
            pass
        try:
            await ws.close()
        except Exception:
            pass
        return
    if DEV_MODE:
        print(f"DEBUG: Using voice_id '{voice_id if voice_id else 'default'}'")

    chunks, splitter = await split_text_async(full_text, cfg)
    await ws.send_json({"type": "info", "splitter": splitter})
    if DEV_MODE:
        print(f"DEBUG: Text split into {len(chunks)} chunks (pre-normalization).")
        for idx, c in enumerate(chunks):
            print(f"  Chunk {idx}: {c}")

    semaphore = asyncio.Semaphore(MAX_CONCURRENT)
    output_queue = asyncio.Queue()
    tasks = []

    async def worker(i, chunk):
        async with semaphore:
            try:
                # Normalize từng chunk để giảm latency khởi đầu nếu được yêu cầu
                if use_text_normalization:
                    if DEV_MODE:
                        print(f"DEBUG: Normalizing chunk {i}...")
                    norm_text = await asyncio.to_thread(normalizer.normalize, chunk)
                else:
                    norm_text = chunk

                if DEV_MODE and use_text_normalization:
                    print(f"DEBUG: Normalized chunk {i}: {norm_text}")

                if DEV_MODE:
                    print(f"DEBUG: Calling TTS API for chunk {i}...")
                # Text đã được normalize local (Teno) hoặc gửi raw theo thiết kế
                # -> remote luôn tắt TN để tránh normalize 2 lần
                audio = await call_tts(norm_text, ref_text=ref_text, ref_audio=ref_audio_bytes, voice=cfg.zerotts_voice, backend=cfg.backend)
                if DEV_MODE:
                    print(f"DEBUG: TTS API finished for chunk {i} (audio size: {audio.size})")
                await output_queue.put((i, audio))
            except Exception as e:
                print(f"Error processing chunk {i} ({chunk[:30]}...): {e}")
                # Trả về mảng rỗng để không làm kẹt pipeline
                await output_queue.put((i, np.array([], dtype=np.float32)))

    next_to_start = 0
    next_idx = 0
    sent_sec = 0.0       # tổng độ dài audio đã gửi cho client
    first_sent_at = None  # thời điểm gửi frame đầu (client bắt đầu phát)

    def maybe_start(_=None):
        """Khởi động thêm chunk khi cần.

        non-stream: chạy hết (bị chặn bởi semaphore).
        stream: lead = audio đã gửi - thời gian đã phát (ước lượng, client phát realtime).
        Nếu lead < target_lead_s thì giữ stream_parallel chunk "đang bay" (đã start, chưa gửi); đủ lead thì dừng.
        """
        nonlocal next_to_start
        if not stream_output:
            cap = len(chunks)
        elif first_sent_at is None:
            cap = cfg.stream_parallel
        else:
            lead = sent_sec - (asyncio.get_event_loop().time() - first_sent_at)
            cap = cfg.stream_parallel if lead < cfg.target_lead_s else 0
        while next_to_start < len(chunks) and next_to_start - next_idx < cap:
            tasks.append(asyncio.create_task(worker(next_to_start, chunks[next_to_start])))
            next_to_start += 1

    # Start initial batch
    maybe_start(-1)

    buffer = {}
    metas, pos_samples = [], 0
    matcher = PitchMatcher(SAMPLE_RATE, cfg) if cfg.pitch_match else None

    # Chạy vòng lặp gửi cho đến khi gửi hết tất cả các chunk
    all_audio_segments = {} # Dùng dict để lưu theo index đảm bảo thứ tự
    start_time = asyncio.get_event_loop().time()
    
    while next_idx < len(chunks):

        # Đợi kết quả từ bất kỳ worker nào
        try:
            i, audio = await asyncio.wait_for(output_queue.get(), timeout=0.25)
        except asyncio.TimeoutError:
            maybe_start()  # lead giảm theo thời gian dù chưa có chunk nào xong
            continue
        buffer[i] = audio
        if DEV_MODE:
            print(f"Received chunk {i}, buffered size: {len(buffer)}")

        # Xử lý các chunk theo đúng thứ tự
        while next_idx in buffer:
            current_audio = buffer.pop(next_idx)
            failed = current_audio.size == 0
            current_audio = await finish_chunk(matcher, current_audio, chunks[next_idx], cfg)
            meta = chunk_meta(next_idx, chunks[next_idx], pos_samples, current_audio, cfg, matcher, failed)
            metas.append(meta)
            pos_samples += current_audio.size
            if not failed:  # meta đi trước audio của chính chunk đó
                try:
                    await ws.send_json(meta)
                except Exception:
                    pass
            
            if stream_output:
                if current_audio.size == 0:
                    # chunk lỗi sau khi retry: báo client thay vì im lặng bỏ qua
                    try:
                        await ws.send_json({"error": f"chunk {next_idx} failed", "chunk": next_idx})
                    except Exception:
                        pass
                # Gửi ngay lập tức nếu là chế độ stream
                if current_audio.size > 0:
                    if DEV_MODE:
                        print(f"Streaming chunk {next_idx} to client...")
                    try:
                        for piece in chunk_audio(current_audio):
                            await ws.send_bytes(piece)
                        if first_sent_at is None:
                            first_sent_at = asyncio.get_event_loop().time()
                        sent_sec += current_audio.size / SAMPLE_RATE
                    except WebSocketDisconnect:
                        stop_hb.set()
                        hb_task.cancel()
                        for t in tasks:
                            if not t.done():
                                t.cancel()
                        return
            else:
                # Lưu lại để merge nếu không phải stream (theo đúng index)
                if current_audio.size > 0:
                    all_audio_segments[next_idx] = current_audio
            
            next_idx += 1
            # Try to start more chunks based on lookahead
            maybe_start()

    # Nếu không phải stream, merge và gửi một lần duy nhất
    if not stream_output and all_audio_segments:
        end_time = asyncio.get_event_loop().time()
        time_taken = end_time - start_time
        if DEV_MODE:
            print(f"Merging {len(all_audio_segments)} chunks in correct order... (Total time taken: {time_taken:.2f}s)")
        
        # Sắp xếp lại all_audio_segments theo key để đảm bảo tuyệt đối thứ tự
        sorted_indices = sorted(all_audio_segments.keys())
        final_segments = [all_audio_segments[idx] for idx in sorted_indices]
        final_audio = np.concatenate(final_segments)

        # Lưu file để kiểm tra nếu ở chế độ DEV_MODE
        if DEV_MODE:
            import soundfile as sf
            from datetime import datetime
            os.makedirs("output", exist_ok=True)
            filename = f"output/merged_{datetime.now().strftime('%Y%m%d_%H%M%S')}.wav"
            sf.write(filename, final_audio, SAMPLE_RATE)
            print(f"DEBUG: Saved merged audio to {filename}")

        try:
            for piece in chunk_audio(final_audio):
                await ws.send_bytes(piece)
        except WebSocketDisconnect:
            pass

    # Đợi tất cả worker hoàn tất hoàn toàn (dù đã gửi xong hết audio)
    if tasks:
        await asyncio.wait(tasks)
    if DEV_MODE:
        print("All chunks processed and sent.")

    stop_hb.set()
    hb_task.cancel()

    try:
        await ws.send_json({"type": "annotation", "text": format_annotation(metas, cfg)})
    except Exception:
        pass

    # Đóng kết nối rõ ràng để client nhận được close frame
    # (nếu chỉ return, uvicorn giữ TCP open khiến client treo ở recv()).
    try:
        await ws.close()
    except Exception:
        pass


@app.post("/tts")
async def tts_http(request: Request):
    data = await request.json()
    full_text = data.get("text", "")
    use_text_normalization = data.get("use_text_normalization", False)
    audio_settings = data.get("audio_settings")  # optional dict: container, codec, sample_rate, channels, bitrate
    voice_id = data.get("voice_id")  # optional voice_id

    # Get ref audio and ref text based on voice_id
    try:
        cfg = Settings.from_request(data.get("settings"))
        ref_audio_bytes, ref_text = resolve_voice(voice_id, cfg)
    except ValueError as e:
        return Response(content=json.dumps({"error": str(e)}).encode(),
                        media_type="application/json", status_code=400)
    if DEV_MODE:
        print(f"DEBUG: Using voice_id '{voice_id if voice_id else 'default'}'")

    chunks, _ = await split_text_async(full_text, cfg)
    if DEV_MODE:
        print(f"DEBUG: Text split into {len(chunks)} chunks (pre-normalization).")
        for idx, c in enumerate(chunks):
            print(f"  Chunk {idx}: {c}")
    if not chunks:
        return Response(content=b"", media_type="application/octet-stream")

    semaphore = asyncio.Semaphore(MAX_CONCURRENT)
    output_queue = asyncio.Queue()
    tasks = []

    async def worker(i, chunk):
        async with semaphore:
            try:
                if use_text_normalization:
                    if DEV_MODE:
                        print(f"DEBUG: Normalizing chunk {i}...")
                    norm_text = await asyncio.to_thread(normalizer.normalize, chunk)
                else:
                    norm_text = chunk

                if DEV_MODE and use_text_normalization:
                    print(f"DEBUG: Normalized chunk {i}: {norm_text}")

                if DEV_MODE:
                    print(f"DEBUG: Calling TTS API for chunk {i}...")
                # Text đã được normalize local (Teno) hoặc gửi raw theo thiết kế
                # -> remote luôn tắt TN để tránh normalize 2 lần
                audio = await call_tts(norm_text, ref_text=ref_text, ref_audio=ref_audio_bytes, voice=cfg.zerotts_voice, backend=cfg.backend)
                if DEV_MODE:
                    print(f"DEBUG: TTS API finished for chunk {i} (audio size: {audio.size})")
                await output_queue.put((i, audio))
            except Exception as e:
                print(f"Error processing chunk {i}: {e}")
                await output_queue.put((i, np.array([], dtype=np.float32)))

    # HTTP bulk endpoint: the client waits for the full file, so there is no
    # point in limiting in-flight requests (lookahead would only slow things
    # down). Prefetch everything; MAX_CONCURRENT already caps concurrency.
    tasks = [asyncio.create_task(worker(i, c)) for i, c in enumerate(chunks)]

    all_audio_segments = {}
    completed = 0
    while completed < len(chunks):
        i, audio = await output_queue.get()
        if audio.size > 0:
            all_audio_segments[i] = audio
        completed += 1

    if tasks:
        await asyncio.wait(tasks)

    if not all_audio_segments:
        return Response(content=b"", media_type="application/octet-stream")

    sorted_indices = sorted(all_audio_segments.keys())
    matcher = PitchMatcher(SAMPLE_RATE, cfg) if cfg.pitch_match else None
    final_segments = [await finish_chunk(matcher, all_audio_segments[idx], chunks[idx], cfg) for idx in sorted_indices]
    final_audio = np.concatenate(final_segments)

    # If caller provides audio_settings, encode using ffmpeg via export_audio_bytes
    if isinstance(audio_settings, dict) and audio_settings:
        # First, write the float32 numpy audio to a WAV container so ffmpeg can detect input reliably
        buf = io.BytesIO()
        # Use service SAMPLE_RATE as the source sample rate
        sf.write(buf, final_audio, SAMPLE_RATE, format="WAV")
        wav_bytes = buf.getvalue()

        try:
            out_bytes = export_audio_bytes(wav_bytes, input_format="wav", audio_settings=audio_settings)
        except Exception as e:
            # Fallback to raw bytes if export fails
            if DEV_MODE:
                print(f"export_audio_bytes failed: {e}")
            return Response(content=final_audio.tobytes(), media_type="application/octet-stream")

        # Determine media type by container
        container = audio_settings.get("container")
        if container == "mp3":
            media_type = "audio/mpeg"
        elif container == "wav":
            media_type = "audio/wav"
        else:
            media_type = "application/octet-stream"

        return Response(content=out_bytes, media_type=media_type)

    # Backward compatible: return raw float32 bytes
    return Response(content=final_audio.tobytes(), media_type="application/octet-stream")


# 👇 thêm đoạn này
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=13000,
        ws_ping_interval=20,
        ws_ping_timeout=120,
        reload=False
    )