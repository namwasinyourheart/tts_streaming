

## Curl examples for /tts endpoint

### 1. Without audio_settings (backward compatible - raw float32 bytes)
```bash
curl -X POST http://localhost:13000/tts \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Xin chào thế giới",
    "use_text_normalization": false
  }' \
  --output output.raw
```

### 2. With audio_settings - raw PCM 16-bit
```bash
curl -X POST http://localhost:13000/tts \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Xin chào thế giới",
    "use_text_normalization": false,
    "audio_settings": {
      "container": "raw",
      "codec": "pcm_s16le",
      "sample_rate": 32000,
      "channels": 1
    }
  }' \
  --output output.pcm
```

### 3. With audio_settings - MP3
```bash
curl -X POST http://localhost:13000/tts \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Xin chào thế giới",
    "use_text_normalization": false,
    "audio_settings": {
      "container": "mp3",
      "codec": "libmp3lame",
      "sample_rate": 24000,
      "channels": 1,
      "bitrate": "192k"
    }
  }' \
  --output output.mp3
```

### 4. With audio_settings - WAV
```bash
curl -X POST http://localhost:13000/tts \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Xin chào thế giới",
    "use_text_normalization": false,
    "audio_settings": {
      "container": "wav",
      "codec": "pcm_s16le",
      "sample_rate": 24000,
      "channels": 1
    }
  }' \
  --output output.wav
```

### 5. With text normalization
```bash
curl -X POST http://localhost:13000/tts \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Tôi sinh năm 1990",
    "use_text_normalization": true,
    "audio_settings": {
      "container": "mp3",
      "codec": "libmp3lame",
      "sample_rate": 24000,
      "channels": 1,
      "bitrate": "128k"
    }
  }' \
  --output output.mp3
```

### Play raw PCM output (for container="raw", codec="pcm_s16le")
```bash
ffplay -f s16le -ar 32000 -ch_layout mono output.pcm
```

### Play MP3 output
```bash
ffplay output.mp3
```

### Play WAV output
```bash
ffplay output.wav
```