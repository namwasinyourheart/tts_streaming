# TTS_API_URL = "https://nhien14776432--k2-fsa--omnivoice-serve.modal.run/run/k2-fsa/OmniVoice/clone"
TTS_API_URL = "https://rxcvyunvtyun--k2-fsa--omnivoice-serve.modal.run/run/k2-fsa/OmniVoice/clone"

MAX_CONCURRENT = 32
CHUNK_TEXT_LEN = 300
DEV_MODE = True

WS_HEARTBEAT_INTERVAL_SEC = 5

# audio config (phải match API)
SAMPLE_RATE = 24000
CHANNELS = 1

# Teno paths
# TENO_PATH = "E:/projects/tts_streaming"
# TENO_CACHE_DIR = "E:/projects/tts_streaming/teno/teno_cache"

TENO_PATH = "/home/nampv1/projects/tts/vnp_tts/data_prep/text_verbalization/teno"
TENO_CACHE_DIR = "~/.cache/teno/"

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