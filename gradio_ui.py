import gradio as gr
import httpx
import numpy as np
import soundfile as sf
import io
from app.config import VOICES, DEV_MODE

TTS_API_URL = "http://localhost:13000/tts"

def call_tts_api(text: str, voice_id: str, use_text_normalization: bool, 
                 container: str, codec: str, sample_rate: int, channels: int, bitrate: str):
    """Call TTS API and return audio"""
    if not text:
        return None, "Please enter text"
    
    # Build audio_settings if any field is set
    audio_settings = {}
    if container:
        audio_settings["container"] = container
    if codec:
        audio_settings["codec"] = codec
    if sample_rate:
        audio_settings["sample_rate"] = sample_rate
    if channels:
        audio_settings["channels"] = channels
    if bitrate:
        audio_settings["bitrate"] = bitrate
    
    # Build request payload
    payload = {
        "text": text,
        "voice_id": voice_id if voice_id else None,
        "use_text_normalization": use_text_normalization
    }
    
    if audio_settings:
        payload["audio_settings"] = audio_settings
    
    if DEV_MODE:
        print(f"DEBUG: Calling API with payload: {payload}")
    
    try:
        with httpx.Client(timeout=120.0) as client:
            response = client.post(TTS_API_URL, json=payload)
            response.raise_for_status()
            
            audio_bytes = response.content
            
            # If audio_settings provided, return as-is (encoded format)
            if audio_settings:
                return audio_bytes, "Success"
            
            # Otherwise, decode float32 bytes to numpy for gradio
            audio = np.frombuffer(audio_bytes, dtype=np.float32)
            sample_rate = 24000  # Default sample rate from config
            return (sample_rate, audio), "Success"
            
    except Exception as e:
        if DEV_MODE:
            print(f"ERROR: {e}")
        return None, f"Error: {str(e)}"

# Get voice_id options
voice_options = list(VOICES.keys())

# Create Gradio interface
with gr.Blocks(title="Vietnamese TTS") as app:
    gr.Markdown("# Vietnamese Text-to-Speech")
    gr.Markdown("Convert Vietnamese text to speech using different voice profiles")
    
    with gr.Row():
        with gr.Column():
            text_input = gr.Textbox(
                label="Input Text",
                placeholder="Enter Vietnamese text here...",
                lines=5,
                value="Tổng công ty Bưu điện Việt Nam (Vietnam Post), là doanh nghiệp nhà nước hoạt động trong lĩnh vực bưu chính - chuyển phát tại Việt Nam. Doanh nghiệp này trực thuộc Tập đoàn Bưu chính Viễn thông Việt Nam trước đây, sau đó được tổ chức lại và hiện hoạt động độc lập dưới sự quản lý của Nhà nước."
            )

            # "Tổng công ty Bưu điện Việt Nam được hình thành trên cơ sở triển khai Đề án thí điểm hình thành Tập đoàn Bưu chính Viễn thông Việt Nam (Tập đoàn VNPT) do Thủ tướng Chính phủ phê duyệt tại Quyết định số 58/2005/QĐ-TTg ngày 23/3/2005;"
            
            voice_dropdown = gr.Dropdown(
                choices=voice_options,
                value="manhdung_male_hanoi",
                label="Voice Profile"
            )

            use_text_normalization = gr.Checkbox(
                label="Use Text Normalization",
                value=True
            )

            with gr.Accordion("Audio Settings (Optional)", open=False):
                container = gr.Textbox(
                    label="Container (e.g., wav, mp3)",
                    value="mp3",
                    placeholder="Leave empty for raw float32"
                )
                codec = gr.Textbox(
                    label="Codec (e.g., libmp3lame, pcm_s16le)",
                    value="libmp3lame",
                    placeholder="Leave empty for default"
                )
                sample_rate = gr.Number(
                    label="Sample Rate",
                    value=24000,
                    precision=0
                )
                channels = gr.Number(
                    label="Channels",
                    value=1,
                    precision=0
                )
                bitrate = gr.Textbox(
                    label="Bitrate (e.g., 192k)",
                    value="128k",
                    placeholder="Leave empty for default"
                )
            
            submit_btn = gr.Button("Generate Speech", variant="primary")
            
        with gr.Column():
            audio_output = gr.Audio(label="Generated Audio")
            status_output = gr.Textbox(label="Status")
    
    submit_btn.click(
        fn=call_tts_api,
        inputs=[text_input, voice_dropdown, use_text_normalization, 
                container, codec, sample_rate, channels, bitrate],
        outputs=[audio_output, status_output]
    )

if __name__ == "__main__":
    app.launch(
        server_name="0.0.0.0", 
        server_port=7860,
        share=True
    )
