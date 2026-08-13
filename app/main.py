import os
import sys
import asyncio
import json
import io
import numpy as np

# Add project root to sys.path to allow absolute imports
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app.splitter import split_text
from app.tts_client import call_tts
from app.audio_utils import chunk_audio
from app.export_audio import export_audio_bytes
from app.config import (
    MAX_CONCURRENT, 
    DEV_MODE, 
    WS_HEARTBEAT_INTERVAL_SEC,
    TENO_PATH,
    TENO_CACHE_DIR,
    SAMPLE_RATE,
    VOICES,
    REF_AUDIO_PATH,
    REF_TEXT,
)

# Đảm bảo Teno path có mặt trong PYTHONPATH
if TENO_PATH not in sys.path:
    sys.path.insert(1, TENO_PATH)

from fastapi import FastAPI, WebSocket, Request, Response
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
    ref_audio_bytes, ref_text = get_ref_audio_bytes(voice_id)
    if DEV_MODE:
        print(f"DEBUG: Using voice_id '{voice_id if voice_id else 'default'}'")

    chunks = [c for c in split_text(full_text) if c.strip()]
    if DEV_MODE:
        print(f"DEBUG: Text split into {len(chunks)} chunks (pre-normalization).")
        for idx, c in enumerate(chunks):
            print(f"  Chunk {idx}: {c}")

    semaphore = asyncio.Semaphore(MAX_CONCURRENT)
    output_queue = asyncio.Queue()

    async def worker(i, chunk):
        async with semaphore:
            try:
                # Normalize từng chunk để giảm latency khởi đầu nếu được yêu cầu
                if use_text_normalization:
                    if DEV_MODE:
                        print(f"DEBUG: Normalizing chunk {i}...")
                    norm_text = normalizer.normalize(chunk)
                else:
                    norm_text = chunk

                if DEV_MODE and use_text_normalization:
                    print(f"DEBUG: Normalized chunk {i}: {norm_text}")

                if DEV_MODE:
                    print(f"DEBUG: Calling TTS API for chunk {i}...")
                audio = await call_tts(norm_text, ref_text=ref_text, ref_audio=ref_audio_bytes, use_text_normalization=use_text_normalization)
                if DEV_MODE:
                    print(f"DEBUG: TTS API finished for chunk {i} (audio size: {audio.size})")
                await output_queue.put((i, audio))
            except Exception as e:
                print(f"Error processing chunk {i} ({chunk[:30]}...): {e}")
                # Trả về mảng rỗng để không làm kẹt pipeline
                await output_queue.put((i, np.array([], dtype=np.float32)))

    tasks = [
        asyncio.create_task(worker(i, c))
        for i, c in enumerate(chunks)
    ]

    next_idx = 0
    buffer = {}
    all_audio_segments = {}

    # Chạy vòng lặp gửi cho đến khi gửi hết tất cả các chunk
    all_audio_segments = {} # Dùng dict để lưu theo index đảm bảo thứ tự
    start_time = asyncio.get_event_loop().time()
    
    while next_idx < len(chunks):

        # Đợi kết quả từ bất kỳ worker nào
        i, audio = await output_queue.get()
        buffer[i] = audio
        if DEV_MODE:
            print(f"Received chunk {i}, buffered size: {len(buffer)}")

        # Xử lý các chunk theo đúng thứ tự
        while next_idx in buffer:
            current_audio = buffer.pop(next_idx)
            
            if stream_output:
                # Gửi ngay lập tức nếu là chế độ stream
                if current_audio.size > 0:
                    if DEV_MODE:
                        print(f"Streaming chunk {next_idx} to client...")
                    try:
                        for piece in chunk_audio(current_audio):
                            await ws.send_bytes(piece)
                    except WebSocketDisconnect:
                        stop_hb.set()
                        hb_task.cancel()
                        return
            else:
                # Lưu lại để merge nếu không phải stream (theo đúng index)
                if current_audio.size > 0:
                    all_audio_segments[next_idx] = current_audio
            
            next_idx += 1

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
            sf.write(filename, final_audio, 24000)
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


@app.post("/tts")
async def tts_http(request: Request):
    data = await request.json()
    full_text = data.get("text", "")
    use_text_normalization = data.get("use_text_normalization", False)
    audio_settings = data.get("audio_settings")  # optional dict: container, codec, sample_rate, channels, bitrate
    voice_id = data.get("voice_id")  # optional voice_id

    # Get ref audio and ref text based on voice_id
    ref_audio_bytes, ref_text = get_ref_audio_bytes(voice_id)
    if DEV_MODE:
        print(f"DEBUG: Using voice_id '{voice_id if voice_id else 'default'}'")

    chunks = [c for c in split_text(full_text) if c.strip()]
    if DEV_MODE:
        print(f"DEBUG: Text split into {len(chunks)} chunks (pre-normalization).")
        for idx, c in enumerate(chunks):
            print(f"  Chunk {idx}: {c}")
    if not chunks:
        return Response(content=b"", media_type="application/octet-stream")

    semaphore = asyncio.Semaphore(MAX_CONCURRENT)
    output_queue = asyncio.Queue()

    async def worker(i, chunk):
        async with semaphore:
            try:
                if use_text_normalization:
                    if DEV_MODE:
                        print(f"DEBUG: Normalizing chunk {i}...")
                    norm_text = normalizer.normalize(chunk)
                else:
                    norm_text = chunk

                if DEV_MODE and use_text_normalization:
                    print(f"DEBUG: Normalized chunk {i}: {norm_text}")

                if DEV_MODE:
                    print(f"DEBUG: Calling TTS API for chunk {i}...")
                audio = await call_tts(norm_text, ref_text=ref_text, ref_audio=ref_audio_bytes, use_text_normalization=use_text_normalization)
                if DEV_MODE:
                    print(f"DEBUG: TTS API finished for chunk {i} (audio size: {audio.size})")
                await output_queue.put((i, audio))
            except Exception as e:
                print(f"Error processing chunk {i}: {e}")
                await output_queue.put((i, np.array([], dtype=np.float32)))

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
    final_segments = [all_audio_segments[idx] for idx in sorted_indices]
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