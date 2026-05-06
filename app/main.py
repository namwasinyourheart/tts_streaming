import os
import sys
import asyncio
import json
import numpy as np

# Đảm bảo current directory có mặt trong sys.path trước TENO_PATH
# để uvicorn import đúng app.main module
CURRENT_DIR = "/home/nampv1/projects/tts/vnp_tts/tts_serving/tts_streaming"
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

# Đảm bảo Teno path có mặt trong PYTHONPATH
# TENO_PATH trỏ đến folder chứa package 'teno' (là folder text_verbalization)
TENO_PATH = "/home/nampv1/projects/tts/vnp_tts/data_prep/text_verbalization"
if TENO_PATH not in sys.path:
    sys.path.insert(1, TENO_PATH)

from fastapi import FastAPI, WebSocket
from starlette.websockets import WebSocketDisconnect
# Import dựa trên cấu trúc teno/teno/...
from teno.teno.text_normalization.normalize import Normalizer

from .splitter import split_text
from .tts_client import call_tts
from .audio_utils import chunk_audio
from .config import MAX_CONCURRENT, DEV_MODE, WS_HEARTBEAT_INTERVAL_SEC

app = FastAPI()

# Khởi tạo normalizer
TENO_CACHE_DIR = "/home/nampv1/projects/tts/vnp_tts/data_prep/text_verbalization/teno/teno/text_normalization/teno_cache"
normalizer = Normalizer(
    input_case="cased",
    lang="vi",
    cache_dir=TENO_CACHE_DIR,
    overwrite_cache=False
)


@app.websocket("/tts")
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
        if isinstance(data, dict) and "text" in data:
            full_text = data["text"]
        else:
            full_text = text_payload
    except json.JSONDecodeError:
        full_text = text_payload

    except json.JSONDecodeError:
        full_text = text_payload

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
                # Normalize từng chunk để giảm latency khởi đầu
                if DEV_MODE:
                    print(f"DEBUG: Normalizing chunk {i}...")
                norm_text = normalizer.normalize(chunk)
                if DEV_MODE:
                    print(f"DEBUG: Normalized chunk {i}: {norm_text}")

                audio = await call_tts(norm_text)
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

    # Chạy vòng lặp gửi cho đến khi gửi hết tất cả các chunk
    while next_idx < len(chunks):
        # Đợi kết quả từ bất kỳ worker nào
        i, audio = await output_queue.get()
        buffer[i] = audio
        if DEV_MODE:
            print(f"Received chunk {i}, buffered size: {len(buffer)}")

        # Gửi các chunk theo đúng thứ tự nếu chúng đã sẵn sàng trong buffer
        while next_idx in buffer:
            current_audio = buffer.pop(next_idx)
            if current_audio.size > 0:
                if DEV_MODE:
                    print(f"Streaming chunk {next_idx} to client...")
                try:
                    for piece in chunk_audio(current_audio):
                        await ws.send_bytes(piece)
                except WebSocketDisconnect:
                    if DEV_MODE:
                        print("Client disconnected during streaming.")
                    stop_hb.set()
                    hb_task.cancel()
                    return
            else:
                if DEV_MODE:
                    print(f"Chunk {next_idx} was empty (error), skipping...")
            
            next_idx += 1

    # Đợi tất cả worker hoàn tất hoàn toàn (dù đã gửi xong hết audio)
    if tasks:
        await asyncio.wait(tasks)
    if DEV_MODE:
        print("All chunks processed and sent.")

    stop_hb.set()
    hb_task.cancel()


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