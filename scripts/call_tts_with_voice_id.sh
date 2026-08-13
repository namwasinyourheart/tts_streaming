#!/bin/bash

# HTTP endpoint with voice_id
curl -X POST http://localhost:13000/tts \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Xin chào, đây là bài kiểm tra giọng nói.",
    "voice_id": "ngochuyen_female",
    "use_text_normalization": false
  }' \
  --output output_ngochuyen.wav

# HTTP endpoint with different voice_id
curl -X POST http://localhost:13000/tts \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Xin chào, đây là bài kiểm tra giọng nói.",
    "voice_id": "tuyettrinh_female",
    "use_text_normalization": false
  }' \
  --output output_tuyettrinh.wav

# HTTP endpoint without voice_id (uses default)
curl -X POST http://localhost:13000/tts \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Xin chào, đây là bài kiểm tra giọng nói.",
    "use_text_normalization": false
  }' \
  --output output_default.wav

# HTTP endpoint with invalid voice_id (will error)
curl -X POST http://localhost:13000/tts \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Xin chào, đây là bài kiểm tra giọng nói.",
    "voice_id": "invalid_voice",
    "use_text_normalization": false
  }' \
  --output output_error.wav
