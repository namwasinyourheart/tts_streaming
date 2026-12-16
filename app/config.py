# TTS_API_URL = "https://nhien14776432--k2-fsa--omnivoice-serve.modal.run/run/k2-fsa/OmniVoice/clone"
TTS_API_URL = "https://rxcvyunvtyun--k2-fsa--omnivoice-serve.modal.run/run/k2-fsa/OmniVoice/clone"

import os

MAX_CONCURRENT = int(os.getenv("MAX_CONCURRENT", "32"))
# ZeroTTS không có voice cloning: mỗi lần gọi là một lần lấy mẫu giọng/ngữ điệu độc lập, nên chunk ngắn
# nghe như "ghép giọng". Dùng chunk dài (ít chỗ nối), chunk đầu không tách ngắn, không dịch cao độ.
_ZERO = os.getenv("TTS_BACKEND", "omnivoice") == "zerotts"
CHUNK_TEXT_LEN = int(os.getenv("CHUNK_TEXT_LEN", "160" if _ZERO else "60"))
# Chunk đầu ngắn để giảm TTFA (0 = tắt). Chunk dài hơn mức này sẽ bị tách ở dấu phẩy/khoảng trắng.
FIRST_CHUNK_LEN = int(os.getenv("FIRST_CHUNK_LEN", "0" if _ZERO else "30"))
# Chunk ngắn hơn mức này (vd 'offset.') được gộp vào chunk bên cạnh.
MIN_CHUNK_LEN = int(os.getenv("MIN_CHUNK_LEN", "15"))
# Use ideal length to leave headroom for API/token limits
CHUNK_IDEAL_LEN = int(CHUNK_TEXT_LEN * 0.85)
DEV_MODE = True

# Streaming lookahead configuration
# 0: sequential (call next chunk only after current chunk sent)
# 1: 1-ahead (start next chunk while processing/sending current)
# 2: 2-ahead
# -1: prefetch all chunks (same as current behavior)
# Stream mode prefetch (adaptive): giữ ~STREAM_TARGET_LEAD_SEC giây audio đi trước điểm phát.
# Khi lead thấp hơn mức này thì cho STREAM_PARALLEL chunk chạy cùng lúc, nếu đủ rồi thì dừng gọi thêm.
STREAM_TARGET_LEAD_SEC = float(os.getenv("STREAM_TARGET_LEAD_SEC", "8"))
STREAM_PARALLEL = int(os.getenv("STREAM_PARALLEL", "2"))
TTS_RETRIES = int(os.getenv("TTS_RETRIES", "2"))

# Sentence segmentation service (layer 1). Falls back to local regex if unavailable.
SENT_SPLIT_API_URL = os.getenv("SENT_SPLIT_API_URL", "http://localhost:13999/split-sentences")
SENT_SPLIT_API_TIMEOUT = float(os.getenv("SENT_SPLIT_API_TIMEOUT", "2.0"))

WS_HEARTBEAT_INTERVAL_SEC = 5

# audio config (phải match API)
SAMPLE_RATE = 24000
CHANNELS = 1

# Teno paths
# TENO_PATH = "E:/projects/tts_streaming"
# TENO_CACHE_DIR = "E:/projects/tts_streaming/teno/teno_cache"

TENO_PATH = "/home/nampv1/projects/teno"
TENO_CACHE_DIR = os.path.expanduser("~/.cache/teno/")

# TTS config
# REF_AUDIO_PATH = "E:/projects/tts_streaming/examples/13_female_north_young_story_tuyet_trinh_4s.mp3"
# REF_TEXT = "Đoàn kết thì sống, chia rẽ thì chết, một lòng một dạ"
# REF_AUDIO_PATH = "/home/nampv1/projects/tts/vnp_tts/tts_serving/tts_streaming/examples/13_female_north_young_story_tuyet_trinh_4s.mp3"
# REF_TEXT = "Đoàn kết thì sống, chia rẽ thì chết, một lòng một dạ"
REF_AUDIO_PATH = "/data/data/VoiceGarden/vbee/refined1/hn_female_ngochuyen_fast_news_48k-thg.mp3"
REF_TEXT = "Chào mừng đến với website của chúng tôi. Đây là trang web cung cấp một giải pháp chuyển văn bản thành giọng nói. Trên cơ sở đó, nó hỗ trợ các doanh nghiệp xây dựng hệ thống trung tâm cuộc gọi tự động, hệ thống thông báo công khai, trợ lý ảo, tin tức, âm thanh, podcast, sách âm thanh và tường thuật phim."

# Predefined voices mapping
VOICES = {
    "default": {
        "ref_audio_path": REF_AUDIO_PATH,
        "ref_text": REF_TEXT
    },
    "ngochuyen_female_hanoi": {
        "ref_audio_path": "/data/data/VoiceGarden/vbee/refined1/hn_female_ngochuyen_fast_news_48k-thg.mp3",
        "ref_text": "Chào mừng đến với website của chúng tôi. Đây là trang web cung cấp một giải pháp chuyển văn bản thành giọng nói. Trên cơ sở đó, nó hỗ trợ các doanh nghiệp xây dựng hệ thống trung tâm cuộc gọi tự động, hệ thống thông báo công khai, trợ lý ảo, tin tức, âm thanh, podcast, sách âm thanh và tường thuật phim."
    },

    "manhdung_male_hanoi": {
        "ref_audio_path": "/data/data/VoiceGarden/vbee/refined1/hn_male_manhdung_full_24k-st.mp3",
        "ref_text": "Cuộc thi chạy đường dài không chỉ là thử thách về tốc độ mà còn là hành trình bứt phá giới hạn bản thân. Mỗi bước chạy là một nỗ lực, mỗi nhịp thở là một quyết tâm. Trên chặng đường âý, người tham gia học cách kiên trì, giữ vững tinh thần và tiến lên. Họ hướng tới vạch đích với khát khao chiến thắng và niềm hứng khởi khi vượt qua chính mình."
    },

    "thaotrinh_female_saigon": {
        "ref_audio_path": "/data/data/VoiceGarden/vbee/refined1/sg_female_thaotrinh_full_44k-phg.mp3",
        "ref_text": "Chào mừng đến với website của chúng tôi. Đây là trang web cung cấp một giải pháp chuyển văn bản thành giọng nói. Trên cơ sở đó, nó hỗ trợ các doanh nghiệp xây dựng hệ thống trung tâm cuộc gọi tự động, hệ thống thông báo công khai, trợ lý ảo, tin tức, âm thanh, podcast, sách âm thanh và tường thuật phim"
    },

    "minhhoang_male_saigon": {
        "ref_audio_path": "/data/data/VoiceGarden/vbee/refined1/sg_male_minhhoang_fast_news_48k_cs-thg.mp3",
        "ref_text": "Chào mừng đến với website của chúng tôi. Đây là trang web cung cấp một giải pháp chuyển văn bản thành giọng nói. Trên cơ sở đó, nó hỗ trợ các doanh nghiệp xây dựng hệ thống trung tâm cuộc gọi tự động, hệ thống thông báo công khai, trợ lý ảo, tin tức, âm thanh, podcast, sách âm thanh và tường thuật phim"
    },

    "huonggiang_female_hue": {
        "ref_audio_path": "/data/data/VoiceGarden/vbee/refined1/hue_female_huonggiang_news_48k_cs-thg.mp3",
        "ref_text": "Chào mừng đến với website của chúng tôi. Đây là trang web cung cấp một giải pháp chuyển văn bản thành giọng nói. Trên cơ sở đó, nó hỗ trợ các doanh nghiệp xây dựng hệ thống trung tâm cuộc gọi tự động, hệ thống thông báo công khai, trợ lý ảo, tin tức âm thanh, podcast, sách âm thanh và tường thuật phim."
    },

    "duyphuong_female_hue": {
        "ref_audio_path": "/data/data/VoiceGarden/vbee/refined1/hue_female_duyphuong_fast_news_48k_cs-thg.mp3",
        "ref_text": "Chào mừng đến với website của chúng tôi. Đây là trang web cung cấp một giải pháp chuyển văn bản thành giọng nói. Trên cơ sở đó, nó hỗ trợ các doanh nghiệp xây dựng hệ thống trung tâm cuộc gọi tự động, hệ thống thông báo công khai, trợ lý ảo, tin tức, âm thanh, podcast, sách âm thanh và tường thuật phim"
    },

}

ENABLE_SENTENCE_GROUPING = True

# Backend: "omnivoice" (default) | "zerotts" (JSON {"text"}, no voice cloning, 48k output)
TTS_BACKEND = os.getenv("TTS_BACKEND", "omnivoice")
OMNI_URL = os.getenv("OMNI_URL", "https://prognosis-backlight-blip.ngrok-free.dev/run/k2-fsa/OmniVoice/audio/speech")
OMNI_VOICES_URL = os.getenv("OMNI_VOICES_URL", "https://prognosis-backlight-blip.ngrok-free.dev/run/k2-fsa/OmniVoice/audio/voices")
ZEROTTS_VOICE = os.getenv("ZEROTTS_VOICE", "baotrang")  # "" = để server tự chọn
ZEROTTS_URL = os.getenv("ZEROTTS_URL", "https://prognosis-backlight-blip.ngrok-free.dev/run/zeroweight-ai/ZeroTTS/synthesize")


# Làm mịn chỗ nối giữa các chunk: cắt khoảng lặng đầu/cuối rồi chèn khoảng nghỉ cố định theo dấu câu cuối chunk.
SMOOTH_CHUNKS = os.getenv("SMOOTH_CHUNKS", "1") == "1"
SILENCE_DB = -45.0          # dưới ngưỡng này (so với peak) coi là lặng
KEEP_EDGE_MS = 15           # giữ lại một chút lặng sau khi cắt để không cụt tiếng
FADE_MS = 8
PAUSE_MS = {"end": 350, "soft": 180, "none": 60}  # sau . ! ? … | , ; : | chunk bị cắt giữa cụm

# Hiệu chỉnh cao độ giữa các chunk (app/pitch.py). Tắt: PITCH_MATCH=0
PITCH_MATCH = os.getenv("PITCH_MATCH", "0" if _ZERO else "1") == "1"
PITCH_MATCH_SCOPE = os.getenv("PITCH_MATCH_SCOPE", "clause")  # "clause": chỉ chỗ nối giữa câu; "all": cả sau dấu chấm
PITCH_HOLD_S = 0.2          # giữ offset khớp chunk trước trong 0.2s đầu
PITCH_RAMP_S = 0.5          # rồi giảm dần về offset register trong 0.5s
PITCH_MAX_JOIN_ST = 6.0     # giới hạn dịch (bán cung) để tránh méo khi tracker đo sai
PITCH_MAX_REG_ST = 3.0
