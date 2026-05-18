import asyncio
import argparse
import json
import httpx
import sounddevice as sd
import numpy as np

# Change this to your actual API URL
# API_URL = "http://localhost:13000/tts_api"
API_URL = "https://5483-2405-4802-1d95-5370-4577-841b-2035-9b17.ngrok-free.app/tts_api"

SAMPLE_RATE = 24000

TEXT = """
Người Bưu điện tỏa sáng tại Giải Pickleball Đoàn Bộ Khoa học và Công nghệ năm 2026

Ngày 16/5/2026, tại Sân Pickleball Thượng Đình (số 129 Nguyễn Trãi, Hà Nội), Giải Thể thao Pickleball Đoàn Bộ Khoa học và Công nghệ năm 2026 đã diễn ra sôi nổi với sự tham gia của các vận động viên là đoàn viên thanh niên, cán bộ, viên chức các đơn vị trực thuộc Bộ Khoa học và Công nghệ cùng các đơn vị đối tác, phối hợp với Bộ.

Cặp vận động viên Nguyễn Minh Giáp – Vũ Tuyết Minh xuất sắc giành giải Nhất nội dung đôi nam nữ tại Giải Pickleball Đoàn Bộ Khoa học và Công nghệ năm 2026.

Đại diện Tổng công ty Bưu điện Việt Nam tham gia giải đấu, cặp vận động viên Nguyễn Minh Giáp và Vũ Tuyết Minh đã xuất sắc giành giải Nhất chung cuộc nội dung đôi nam nữ, mang về niềm vui và dấu ấn đẹp cho đoàn vận động viên Bưu điện Việt Nam.

Giải Pickleball Đoàn Bộ Khoa học và Công nghệ năm 2026 được tổ chức với hai nội dung thi đấu gồm đôi nam và đôi nam – nữ. Theo điều lệ giải, nội dung đôi nam – nữ có 13 đội tham gia, chia thành 3 bảng, thi đấu vòng tròn để lựa chọn các đội xuất sắc vào vòng tứ kết, bán kết và chung kết. Các vận động viên phải thi đấu theo tinh thần fair-play, đoàn kết, hữu nghị, chấp hành nghiêm điều lệ và quyết định của Ban Tổ chức.

Sự phối hợp ăn ý giúp cặp đôi của Bưu điện Việt Nam ghi dấu ấn tại giải đấu năm nay

Trong không khí thi đấu hào hứng, cặp đôi Nguyễn Minh Giáp – Vũ Tuyết Minh đã thể hiện sự phối hợp ăn ý, tinh thần thi đấu tập trung và bản lĩnh qua từng lượt trận. Ở nội dung có tính cạnh tranh cao, đòi hỏi tốc độ phản xạ, khả năng di chuyển linh hoạt và sự phối hợp nhịp nhàng giữa hai vận động viên, đại diện Bưu điện Việt Nam đã giữ vững phong độ, từng bước vượt qua các đối thủ để tiến tới ngôi vị cao nhất.

Chiến thắng này không chỉ là kết quả của nỗ lực cá nhân mà còn thể hiện tinh thần đồng đội, ý chí bền bỉ và thái độ thi đấu nghiêm túc của người Bưu điện trong các hoạt động phong trào.

Giải Thể thao Pickleball Đoàn Bộ Khoa học và Công nghệ năm 2026 là hoạt động thiết thực trong chuỗi chương trình chào mừng 136 năm Ngày sinh Chủ tịch Hồ Chí Minh và Ngày Khoa học, Công nghệ và Đổi mới sáng tạo Việt Nam 18/5.

Giải Pickleball Đoàn Bộ Khoa học và Công nghệ năm 2026 diễn ra trong không khí sôi nổi, đoàn kết và hào hứng

Thông qua giải đấu, các vận động viên có thêm cơ hội giao lưu, tăng cường gắn kết giữa các đơn vị trong khối Bộ Khoa học và Công nghệ, đồng thời lan tỏa tinh thần rèn luyện thể thao, nâng cao sức khỏe, xây dựng tác phong năng động, tích cực trong công việc và đời sống.

Với Bưu điện Việt Nam, việc cán bộ, người lao động tích cực tham gia các phong trào thể thao không chỉ góp phần nâng cao đời sống tinh thần mà còn tạo động lực để mỗi cá nhân thêm gắn bó với tập thể, thêm năng lượng tích cực để hoàn thành tốt nhiệm vụ chuyên môn.

Chiến thắng của cặp vận động viên Bưu điện Việt Nam góp phần lan tỏa tinh thần khỏe để làm việc, khỏe để cống hiến

Thành tích giải Nhất nội dung đôi nam nữ của cặp vận động viên Nguyễn Minh Giáp và Vũ Tuyết Minh là niềm tự hào của Bưu điện Việt Nam tại giải đấu năm nay. Kết quả ấy tiếp tục khẳng định hình ảnh người Bưu điện không chỉ tận tâm, trách nhiệm trong công việc mà còn năng động, bản lĩnh, giàu tinh thần đoàn kết trong các hoạt động phong trào.

Từ sân đấu Pickleball đến từng vị trí công tác trên toàn mạng lưới, tinh thần ấy chính là một phần của văn hóa Bưu điện Việt Nam: luôn nỗ lực, luôn phối hợp, luôn hướng tới kết quả tốt nhất bằng sự nghiêm túc, bền bỉ và quyết tâm.
"""

async def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("text_file", nargs="?", default=None)
    parser.add_argument("--use-text-normalization", action="store_true", help="Enable text normalization on API")
    args = parser.parse_args()

    input_text = TEXT
    if args.text_file is not None:
        with open(args.text_file, "r", encoding="utf-8") as f:
            input_text = f.read()

    payload = {
        "text": input_text,
        "use_text_normalization": args.use_text_normalization
    }

    print(f"Calling API: {API_URL}...")
    start_time = asyncio.get_event_loop().time()

    async with httpx.AsyncClient() as client:
        try:
            # Increase timeout for long texts
            response = await client.post(API_URL, json=payload, timeout=None)
            
            if response.status_code == 200:
                end_time = asyncio.get_event_loop().time()
                print(f"API call successful. Time taken: {end_time - start_time:.2f}s")
                
                audio_data = response.content
                audio = np.frombuffer(audio_data, dtype=np.float32)
                
                if audio.size > 0:
                    print(f"Playing audio ({audio.size} samples)...")
                    stream = sd.OutputStream(
                        samplerate=SAMPLE_RATE,
                        channels=1,
                        dtype='float32'
                    )
                    stream.start()
                    await asyncio.to_thread(stream.write, audio)
                    # Wait for playback to finish
                    await asyncio.sleep(len(audio) / SAMPLE_RATE)
                    stream.stop()
                    stream.close()
                else:
                    print("Received empty audio data.")
            else:
                print(f"API call failed with status code {response.status_code}")
                print(f"Response: {response.text}")
                
        except Exception as e:
            print(f"Client error: {e}")

if __name__ == "__main__":
    asyncio.run(run())
