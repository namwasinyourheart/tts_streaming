"""WS streaming client cho TTS service (stream=true, phát realtime).

Mở 1 WebSocket tới /tts/ws, gửi 1 message JSON duy nhất, nhận binary frame
(audio float32 LE mono 24kHz, 2048 samples/frame) và phát ra loa bằng
ffplay trong khi nhận, đồng thời lưu lại toàn bộ audio ra output/.

Cách chạy:
  python scripts/client_ws_stream.py
  python scripts/client_ws_stream.py --text "Xin chào" --no-play
  python scripts/client_ws_stream.py --text-file long.txt --voice manhdung_male_hanoi
  python scripts/client_ws_stream.py --url ws://10.0.0.5:13000/tts/ws
"""
import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime

import numpy as np
import soundfile as sf
import websockets

SAMPLE_RATE = 24000
DEFAULT_WS_URL = "ws://localhost:13000/tts/ws"
DEFAULT_TEXT = (
    "Xin chào, đây là bài kiểm tra voice streaming. "
    "Tôi sẽ nói một câu có con số: năm mươi không đồng, "
    "và ngày tháng: mười sáu tháng năm năm nghìn hai trăm hai mươi sáu."
)
DEFAULT_VOICE = "ngochuyen_female_hanoi"


def open_player():
    """Mở ffplay phát raw float32/LE mono realtime qua stdin.

    Trả về Popen, hoặc None nếu không phát được (chỉ lưu file).
    """
    if shutil.which("ffplay") is None:
        print("[info] Không tìm thấy ffplay — chỉ lưu file, không phát.")
        return None
    try:
        return subprocess.Popen(
            ["ffplay", "-nodisp", "-loglevel", "error",
             "-f", "f32le", "-ar", str(SAMPLE_RATE),
             "-i", "pipe:0"],
            stdin=subprocess.PIPE,
        )
    except OSError as e:
        print(f"[warn] Không mở được ffplay: {e}")
        return None


def player_write(player, data):
    """Viết audio vào stdin của ffplay (bỏ qua nếu ffplay đã chết)."""
    if player is not None and player.poll() is None and player.stdin is not None:
        try:
            player.stdin.write(data)
        except (BrokenPipeError, OSError):
            pass


async def tts_stream(ws_url: str, text: str, voice_id: str,
                     play: bool = True, out_path: str | None = None):
    player = open_player() if play else None
    audio_chunks: list[np.ndarray] = []
    t0 = time.monotonic()
    first_frame_at: float | None = None
    first_write_at: float | None = None
    n_frames = 0
    annotation = None

    async with websockets.connect(ws_url, ping_interval=None, ping_timeout=None) as ws:
        # Message đầu: JSON (server nhận JSON trước, binary sau).
        # stream=True: nhận binary frame ngay khi mỗi chunk về.
        payload = {
            "text": text,
            "stream": True,
            "audio_format": "wav",
            "ref_text": "",
            "voice_id": voice_id,
            "use_text_normalization": True,
            "temperature": 0.8,
            "top_k": 20,
            "top_p": 0.9,
            "num_beams": 1,
        }
        await ws.send(json.dumps(payload))
        print(f"[ws] đã gửi {len(text)} ký tự, chờ audio... "
              f"(yêu cầu đầu sau khi Modal ngủ có thể mất 20-60s)")

        while True:
            try:
                msg = await ws.recv()
            except websockets.exceptions.ConnectionClosed:
                # Server đóng kết nối khi phát xong (1000, hoặc TCP close
                # nếu server chạy code cũ không gửi close frame).
                if n_frames:
                    print(f"[ws] kết nối đóng, đã nhận {n_frames} frames")
                    break
                raise
            if not msg:
                # Heartbeat 5s từ server; in progress nếu chưa nhận audio
                if n_frames == 0:
                    print(f"      ... đang chờ TTS (t={time.monotonic() - t0:.0f}s)")
                continue
            if isinstance(msg, str):
                # Text message: JSON kết quả (chế độ non-stream) hoặc lỗi.
                try:
                    data = json.loads(msg)
                    if data.get("type") == "annotation":
                        annotation = data["text"]
                        continue
                    if data.get("type") in ("chunk", "info"):
                        continue
                    if data.get("error") and "chunk" in data:  # 1 chunk lỗi: cảnh báo, không dừng
                        print(f"[warn] {data['error']}")
                        continue
                    if data.get("error"):
                        raise RuntimeError(data["error"])
                    print(f"[result] {json.dumps(data, ensure_ascii=False)}")
                except json.JSONDecodeError:
                    print(f"[text] {msg}")
                continue

            samples = np.frombuffer(msg, dtype=np.float32)
            audio_chunks.append(samples)
            n_frames += 1
            if first_frame_at is None:
                first_frame_at = time.monotonic()
                print(f"[audio] frame đầu sau {first_frame_at - t0:.2f}s")
            if player is not None:
                if first_write_at is None:
                    first_write_at = time.monotonic()
                await asyncio.to_thread(player_write, player, samples.tobytes())

    total = np.concatenate(audio_chunks) if audio_chunks else np.zeros(0, dtype=np.float32)
    total_s = len(total) / SAMPLE_RATE

    # ffplay (phiên bản này) không tự thoát khi input hết: đợi đến lúc
    # audio phát xong (kể cả buffer) rồi terminate.
    if player is not None:
        if player.poll() is None:
            player.stdin.close()
            if first_write_at is not None and total_s > 0:
                end_at = first_write_at + total_s + 1.5
                wait_s = end_at - time.monotonic()
                if wait_s > 0:
                    await asyncio.sleep(wait_s)
            if player.poll() is None:
                player.terminate()
                try:
                    await asyncio.to_thread(player.wait, 5)
                except subprocess.TimeoutExpired:
                    player.kill()
        elif player.poll() != 0:
            print(f"[warn] ffplay đã thoát sớm với rc={player.poll()} (thiếu thiết bị audio?)")
    out = out_path or f"output/ws_stream_{datetime.now():%Y%m%d_%H%M%S}.wav"
    sf.write(out, total, SAMPLE_RATE)
    if annotation:
        txt = os.path.splitext(out)[0] + ".txt"
        with open(txt, "w", encoding="utf-8") as f:
            f.write(f"# wav: {os.path.basename(out)}\n" + annotation)
        print(f"[done] chú thích chỗ ghép: {txt}")
    print(f"[done] {n_frames} frames, {total_s:.2f}s audio, "
          f"first_chunk={first_frame_at - t0:.2f}s, tổng {time.monotonic() - t0:.2f}s")
    print(f"[done] đã lưu {out}")
    if not play:
        print("[hint] không phát audio; bỏ cờ --no-play để phát realtime.")


def main():
    ap = argparse.ArgumentParser(description="WS streaming client cho TTS service")
    ap.add_argument("--url", default=DEFAULT_WS_URL,
                    help=f"WebSocket URL (mặc định {DEFAULT_WS_URL})")
    ap.add_argument("--text", default=None, help="Text cần tổng hợp")
    ap.add_argument("--text-file", default=None, help="File chứa text (UTF-8)")
    ap.add_argument("--voice", default=DEFAULT_VOICE,
                    help=f"voice_id (mặc định {DEFAULT_VOICE})")
    ap.add_argument("--out", default=None,
                    help="Đường dẫn WAV lưu kết quả (mặc định output/ws_stream_<ts>.wav)")
    ap.add_argument("--no-play", action="store_true",
                    help="Không phát audio ra loa, chỉ lưu file")
    args = ap.parse_args()

    if args.text_file:
        with open(args.text_file, encoding="utf-8") as f:
            text = f.read().strip()
    else:
        text = args.text or DEFAULT_TEXT

    try:
        asyncio.run(tts_stream(args.url, text, args.voice,
                               play=not args.no_play, out_path=args.out))
    except KeyboardInterrupt:
        print("\n[abort] người dùng dừng")
        sys.exit(130)


if __name__ == "__main__":
    main()
