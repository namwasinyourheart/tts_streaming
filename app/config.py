TTS_API_URL = "https://nhien14776432--k2-fsa--omnivoice-serve.modal.run/run/k2-fsa/OmniVoice/clone"

MAX_CONCURRENT = 32
CHUNK_TEXT_LEN = 300
DEV_MODE = True

WS_HEARTBEAT_INTERVAL_SEC = 5

# audio config (phải match API)
SAMPLE_RATE = 24000
CHANNELS = 1

# Teno paths
TENO_PATH = "E:/projects/tts_streaming"
TENO_CACHE_DIR = "E:/projects/tts_streaming/teno/teno_cache"

# TTS config
REF_AUDIO_PATH = "E:/projects/tts_streaming/examples/13_female_north_young_story_tuyet_trinh_4s.mp3"
REF_TEXT = "Đoàn kết thì sống, chia rẽ thì chết, một lòng một dạ"
ENABLE_SENTENCE_GROUPING = True