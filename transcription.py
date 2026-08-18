import os
import subprocess
import tempfile

from faster_whisper import WhisperModel

# Tamanho do modelo Whisper (gratuito, roda localmente, sem custo por uso).
# Opcoes (da mais rapida/leve para a mais precisa/pesada): tiny, base, small, medium, large-v3
# "small" costuma dar um bom equilibrio entre velocidade e qualidade em portugues, rodando em CPU.
MODEL_SIZE = os.environ.get("WHISPER_MODEL_SIZE", "small")
COMPUTE_TYPE = os.environ.get("WHISPER_COMPUTE_TYPE", "int8")  # int8 é mais leve/rápido em CPU

_model = None


def get_model() -> WhisperModel:
    global _model
    if _model is None:
        _model = WhisperModel(MODEL_SIZE, device="cpu", compute_type=COMPUTE_TYPE)
    return _model


def extract_audio(video_path: str) -> str:
    """Extrai o audio do video para um arquivo .wav mono 16kHz usando ffmpeg (gratuito, local)."""
    fd, audio_path = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    cmd = [
        "ffmpeg", "-y", "-i", video_path,
        "-ac", "1", "-ar", "16000",
        "-vn", audio_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Falha ao extrair audio do video: {result.stderr[-2000:]}")
    return audio_path


def transcribe_video(video_path: str, language: str = "pt"):
    """Retorna (texto_completo, duracao_em_segundos)."""
    audio_path = extract_audio(video_path)
    try:
        model = get_model()
        segments, info = model.transcribe(
            audio_path,
            language=language,
            beam_size=5,
            vad_filter=True,  # remove trechos de silencio, ajuda em audiencias longas
        )
        parts = []
        for seg in segments:
            timestamp = f"[{format_ts(seg.start)}] "
            parts.append(timestamp + seg.text.strip())
        full_text = "\n".join(parts).strip()
        duration = int(info.duration) if getattr(info, "duration", None) else None
        return full_text, duration
    finally:
        if os.path.exists(audio_path):
            os.remove(audio_path)


def format_ts(seconds: float) -> str:
    seconds = int(seconds)
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    if h:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"
