import asyncio
import argparse
import json
import websockets
import sounddevice as sd
import numpy as np

WS_URL = "ws://localhost:13000/tts"
WS_URL = "wss://5483-2405-4802-1d95-5370-4577-841b-2035-9b17.ngrok-free.app/tts"

SAMPLE_RATE = 24000

TEXT = """
Đề xuất đầu tư dự án thoát lũ hồ Kẻ Gỗ
------------------------
(Dân trí) - UBND tỉnh Hà Tĩnh vừa có văn bản đề nghị Thủ tướng Chính phủ sớm bố trí kinh phí và chỉ đạo Bộ NN&PTNT cho triển khai thực hiện đầu tư ngay dự án tăng cường khả năng thoát lũ vùng hạ du hồ Kẻ Gỗ.
------------------------
Theo nội dung văn bản, từ ngày 15/10 đến ngày 21/10/2020 lượng mưa đo được tại đầu mối hồ Kẻ Gỗ 1.260mm, tại xã Kỳ Thượng (thượng nguồn hồ) là 1.956mm, vượt lượng mưa thiết kế của hồ chứa; tổng lượng nước đến hồ 280 triệu m3.

Mưa lớn xảy ra trong thời gian ngắn đã làm cho mực nước hồ Kẻ Gỗ gia tăng đột biến, vượt xa trận lũ lịch sử năm 2010.

Trong đợt lũ vừa qua, hồ Kẻ Gỗ đã xả với lưu lượng tối đa 1.060m3/s.

Bộ NN&PTNT cũng đã cử các chuyên gia đầu ngành phối hợp với Hà Tĩnh nhằm tính toán, đưa ra các kịch bản điều tiết hồ chứa một cách linh hoạt và hợp lý với yêu cầu đảm bảo an toàn cho công trình và giảm thiểu gia tăng ngập lụt vùng cho hạ du.

Mặc dù hồ đã cắt lũ được cho hạ du với dung tích khoảng 208 triệu m3 (từ 176 triệu m3 lên 384 triệu m3), nhưng do lưu lượng đến hồ quá lớn (lưu lượng lớn nhất đạt 2.539m3/s vào lúc 4h ngày 19/10/2020) đã bắt buộc phải xả lũ với lưu lượng tối đa là 1.060m3/s (ngày 19/10/2020), trong khi vùng hạ du vẫn đang mưa lớn đã gây thiệt hại khá nặng nề cho thành phố Hà Tĩnh, các huyện Thạch Hà, Cẩm Xuyên.

Công trình thủy lợi Kẻ Gỗ được xây dựng và hoàn thành đưa vào sử dụng từ năm 1983. Trong khoảng 10 năm trở lại đây, do ảnh hưởng của biến đổi khí hậu toàn cầu, thời tiết diễn biến một cách dị thường, thiên tai ngày càng gia tăng cả về tần suất lẫn cường độ, rất khó dự báo.

Vùng hạ du của hồ Kẻ Gỗ ngập trong biển nước trong đợt lũ tháng 10 vừa qua, thiệt hại hàng nghìn tỷ đồng.

Với diễn biến thời tiết ngày càng cực đoan vượt các tần suất thiết kế, khả năng phòng lũ hồ Kẻ Gỗ như hiện tại rất khó đảm bảo điều tiết để chậm lũ và giảm thiểu ngập lụt cho vùng hạ du một cách triệt để khi có mưa lớn như thời gian vừa qua.

Trước tình hình đó, việc đầu tư đầu tư ngay dự án tăng cường khả năng thoát lũ vùng hạ du hồ Kẻ Gỗ là rất cần thiết. Trong đó, cần nghiên cứu tăng dung tích phòng lũ hồ chứa Kẻ Gỗ để điều tiết giảm ngập lụt cho thành phố Hà Tĩnh và các huyện lân cận khi có mưa lớn xảy ra.

"""


TEXT = """
Đề xuất đầu tư dự án thoát lũ hồ Kẻ Gỗ .
(Dân trí), Ủy ban nhân dân tỉnh Hà Tĩnh vừa có văn bản đề nghị Thủ tướng Chính phủ sớm bố trí kinh phí và chỉ đạo Bộ nờ nờ và Phát triển nông thôn cho triển khai thực hiện đầu tư ngay dự án tăng cường khả năng thoát lũ vùng hạ du hồ Kẻ Gỗ.
Theo nội dung văn bản, từ ngày mười lăm tháng mười đến ngày hai mươi mốt tháng mười năm hai nghìn không trăm hai mươi lượng mưa đo được tại đầu mối hồ Kẻ Gỗ một nghìn hai trăm sáu mươi mi li mét, tại xã Kỳ Thượng (thượng nguồn hồ) là một nghìn chín trăm năm mươi sáu mi li mét, vượt lượng mưa thiết kế của hồ chứa; tổng lượng nước đến hồ hai trăm tám mươi triệu mờ ba. Mưa lớn xảy ra trong thời gian ngắn đã làm cho mực nước hồ Kẻ Gỗ gia tăng đột biến, vượt xa trận lũ lịch sử năm hai nghìn không trăm mười. Trong đợt lũ vừa qua, hồ Kẻ Gỗ đã xả với lưu lượng tối đa một nghìn không trăm sáu mươi mét khối trên giây. Bộ nờ nờ và Phát triển nông thôn cũng đã cử các chuyên gia đầu ngành phối hợp với Hà Tĩnh nhằm tính toán, đưa ra các kịch bản điều tiết hồ chứa một cách linh hoạt và hợp lý với yêu cầu đảm bảo an toàn cho công trình và giảm thiểu gia tăng ngập lụt vùng cho hạ du. Mặc dù hồ đã cắt lũ được cho hạ du với dung tích khoảng hai trăm linh tám triệu mờ ba (từ một trăm bảy mươi sáu triệu mờ ba lên ba trăm tám mươi tư triệu mờ ba), nhưng do lưu lượng đến hồ quá lớn (lưu lượng lớn nhất đạt hai nghìn năm trăm ba mươi chín mét khối trên giây vào lúc bốn giờ ngày mười chín tháng mười năm hai nghìn không trăm hai mươi) đã bắt buộc phải xả lũ với lưu lượng tối đa là một nghìn không trăm sáu mươi mét khối trên giây (ngày mười chín tháng mười năm hai nghìn không trăm hai mươi), trong khi vùng hạ du vẫn đang mưa lớn đã gây thiệt hại khá nặng nề cho thành phố Hà Tĩnh, các huyện Thạch Hà, Cẩm Xuyên. Công trình thủy lợi Kẻ Gỗ được xây dựng và hoàn thành đưa vào sử dụng từ năm một nghìn chín trăm tám mươi ba. Trong khoảng mười năm trở lại đây, do ảnh hưởng của biến đổi khí hậu toàn cầu, thời tiết diễn biến một cách dị thường, thiên tai ngày càng gia tăng cả về tần suất lẫn cường độ, rất khó dự báo. Vùng hạ du của hồ Kẻ Gỗ ngập trong biển nước trong đợt lũ tháng mười vừa qua, thiệt hại hàng nghìn tỷ đồng. Với diễn biến thời tiết ngày càng cực đoan vượt các tần suất thiết kế, khả năng phòng lũ hồ Kẻ Gỗ như hiện tại rất khó đảm bảo điều tiết để chậm lũ và giảm thiểu ngập lụt cho vùng hạ du một cách triệt để khi có mưa lớn như thời gian vừa qua. Trước tình hình đó, việc đầu tư đầu tư ngay dự án tăng cường khả năng thoát lũ vùng hạ du hồ Kẻ Gỗ là rất cần thiết. Trong đó, cần nghiên cứu tăng dung tích phòng lũ hồ chứa Kẻ Gỗ để điều tiết giảm ngập lụt cho thành phố Hà Tĩnh và các huyện lân cận khi có mưa lớn xảy ra.
"""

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
    stream = sd.OutputStream(
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype='float32'
    )
    stream.start()

    recv_n = 0

    async with websockets.connect(
        WS_URL,
        ping_interval=None,
        ping_timeout=None,
    ) as ws:
        parser = argparse.ArgumentParser()
        parser.add_argument("text_file", nargs="?", default=None)
        parser.add_argument("--use-text-normalization", action="store_true", help="Enable text normalization on API")
        parser.add_argument("--no-stream", action="store_true", help="Disable streaming, merge all chunks before sending")
        args = parser.parse_args()

        input_text = TEXT
        if args.text_file is not None:
            with open(args.text_file, "r", encoding="utf-8") as f:
                input_text = f.read()

        payload = {
            "text": input_text,
            "use_text_normalization": args.use_text_normalization,
            "stream": not args.no_stream
        }
        await ws.send(json.dumps(payload))

        while True:
            try:
                chunk = await ws.recv()
                if not chunk:
                    continue
                recv_n += 1
                audio = np.frombuffer(chunk, dtype=np.float32)
                await asyncio.to_thread(stream.write, audio)
            except websockets.ConnectionClosed as e:
                print(f"WebSocket closed after {recv_n} frames: {e}")
                break
            except Exception as e:
                print(f"Client error while receiving/playing audio: {e}")
                break

    stream.stop()


asyncio.run(run())