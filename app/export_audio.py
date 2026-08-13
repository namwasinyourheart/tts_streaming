import ffmpeg
from typing import Optional

try:
    from .detect_audio import detect_audio_bytes
except ImportError:
    from detect_audio import detect_audio_bytes


def _normalize_ffmpeg_input_format(format_name: Optional[str]) -> Optional[str]:
    if not format_name:
        return None

    primary = format_name.split(",")[0].strip()

    if primary == "wavpipe":
        return "wav"

    return primary


def export_audio_bytes(audio_bytes, input_format=None, audio_settings=None):


    if audio_settings is None:
        audio_settings = {}

    container = audio_settings.get("container")
    codec = audio_settings.get("codec")
    sample_rate = audio_settings.get("sample_rate")
    channels = audio_settings.get("channels")
    bitrate = audio_settings.get("bitrate")

    # Validate container and codec combinations
    VALID_CONTAINERS = {"raw", "wav", "mp3"}
    if container and container not in VALID_CONTAINERS:
        raise ValueError(
            f"Invalid container '{container}'. Supported containers: {VALID_CONTAINERS}"
        )

    if container:
        if container == "raw":
            valid_codecs = {"pcm_s16le", "pcm_f32le"}
            if codec and codec not in valid_codecs:
                raise ValueError(
                    f"Invalid codec '{codec}' for container '{container}'. "
                    f"Valid codecs: {valid_codecs}"
                )
        elif container == "wav":
            valid_codecs = {"pcm_s16le", "pcm_f32le"}
            if codec and codec not in valid_codecs:
                raise ValueError(
                    f"Invalid codec '{codec}' for container '{container}'. "
                    f"Valid codecs: {valid_codecs}"
                )
        elif container == "mp3":
            valid_codecs = {"libmp3lame"}
            if codec and codec not in valid_codecs:
                raise ValueError(
                    f"Invalid codec '{codec}' for container '{container}'. "
                    f"Valid codecs: {valid_codecs}"
                )

    if input_format is None:
        detected_format, _detected_codec = detect_audio_bytes(audio_bytes)
        input_format = _normalize_ffmpeg_input_format(detected_format)

    if input_format is None:
        raise ValueError("Unable to detect input_format from audio_bytes; please specify input_format explicitly")

    input_kwargs = {}
    if input_format:
        input_kwargs["format"] = input_format

    input_stream = ffmpeg.input("pipe:0", **input_kwargs)

    output_args = {}
    if container:
        if container == "raw":
            if codec == "pcm_s16le":
                output_args["format"] = "s16le"
            elif codec == "pcm_f32le":
                output_args["format"] = "f32le"
            else:
                raise ValueError(f"Unsupported codec for raw container: {codec}")
        else:
            output_args["format"] = container

    if codec:
        output_args["acodec"] = codec

    if sample_rate:
        output_args["ar"] = sample_rate

    if channels:
        output_args["ac"] = channels

    if bitrate:
        output_args["audio_bitrate"] = bitrate

    process = (
        ffmpeg
        .output(input_stream, "pipe:1", **output_args)
        .run_async(pipe_stdin=True, pipe_stdout=True, pipe_stderr=True)
    )

    out, err = process.communicate(input=audio_bytes)

    if process.returncode != 0:
        raise RuntimeError(err.decode())

    return out



# We bypass WAV serialization and feed PCM directly to FFmpeg.
# Unlike WAV, raw PCM does not carry metadata, so the input format
# (pcm_f32le), sample rate (32000 Hz), and channel count (mono)
# must be provided explicitly.

# Raw PCM does not contain metadata. We obtain these values directly
# from the TTS pipeline:
# - sample_rate: from model/config (e.g. self.sampling_rate = 32000)
# - channels: inferred from waveform shape (typically mono = 1)
# - sample_format: inferred from tensor dtype (float32 -> f32le)
#
# These parameters must be passed explicitly to FFmpeg when bypassing
# WAV serialization.


import ffmpeg


def export_pcm_audio_bytes(
    pcm_bytes: bytes,
    sample_rate: int,
    channels: int = 1,
    sample_format: str = "f32le",
    audio_settings: dict | None = None,
):
    if audio_settings is None:
        audio_settings = {}

    container = audio_settings.get("container")
    codec = audio_settings.get("codec")
    output_sample_rate = audio_settings.get("sample_rate")
    output_channels = audio_settings.get("channels")
    bitrate = audio_settings.get("bitrate")

    input_stream = ffmpeg.input(
        "pipe:0",
        format=sample_format,  # f32le, s16le,...
        ar=sample_rate,
        ac=channels,
    )

    output_args = {}

    if container:
        if container == "raw":
            if codec == "pcm_s16le":
                output_args["format"] = "s16le"
            elif codec == "pcm_f32le":
                output_args["format"] = "f32le"
            else:
                raise ValueError(
                    f"Unsupported codec '{codec}' for raw container"
                )
        else:
            output_args["format"] = container

    if codec:
        output_args["acodec"] = codec

    if output_sample_rate:
        output_args["ar"] = output_sample_rate

    if output_channels:
        output_args["ac"] = output_channels

    if bitrate:
        output_args["audio_bitrate"] = bitrate

    process = (
        ffmpeg
        .output(input_stream, "pipe:1", **output_args)
        .run_async(
            pipe_stdin=True,
            pipe_stdout=True,
            pipe_stderr=True,
        )
    )

    out, err = process.communicate(input=pcm_bytes)

    if process.returncode != 0:
        raise RuntimeError(err.decode())

    return out

if __name__ == "__main__":

    # 1. đọc file từ disk
    with open("/media/nampv1/hdd/data/VoiceGarden/elevenlabs/25_male_north_middle_adv_tvc_nhat_nam_8s.mp3", "rb") as f:
        audio_bytes = f.read()


    audio_settings = {
        # "container": "raw",
        # "codec": "pcm_s16le", # 
        "container": "wav",
        "codec": "libmp3lame", # 
        # "container": "wav",
        # "codec": "pcm_s16le",
        "sample_rate": 32000,
        "channels": 1,
        # "bitrate": "192k"
    }


    output_bytes = export_audio_bytes(
        audio_bytes,
        audio_settings=audio_settings
    )
    # ext = audio_settings["container"]
    ext = "pcm" #output.raw #ffplay -f s16le -ar 32000 -ch_layout mono your_file.pcm

    # 4. save ra disk
    with open(f"/home/nampv1/projects/tts/vnp_tts/toy_output/25_male_north_middle_adv_tvc_nhat_nam_8s_converted.{ext}", "wb") as f:
        f.write(output_bytes)