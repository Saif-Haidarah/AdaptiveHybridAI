from __future__ import annotations
"""
[الطبقة 6: جسر الأفكار الصوتية]
تحويل الأفكار السريعة والعفوية إلى مهام منظمة.
"""
import gc
from pathlib import Path
from typing import Any

class LightweightVoiceBridge:
    """
    محوّل الأفكار الصوتية العفوية إلى نص باستخدام faster-whisper (نموذج tiny ~75MB على CPU)
    مع تفريغ فوري للرام بعد التحويل لحماية موارد الجلسة.
    """
    def __init__(self, model_size: str = "tiny") -> None:
        self.model_size = model_size

    def transcribe_audio_file(self, audio_path: Path, language: str = "ar") -> dict[str, Any]:
        if not audio_path.exists():
            return {"status": "error", "reason": f"Audio file not found: {audio_path}"}

        try:
            from faster_whisper import WhisperModel
        except ImportError:
            return {
                "status": "missing_dependency",
                "reason": "ثبّت faster-whisper عند الحاجة للصوت: (!pip install -q faster-whisper)",
            }

        model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
        try:
            segments, info = model.transcribe(str(audio_path), language=language, beam_size=3)
            transcript = " ".join(seg.text.strip() for seg in segments if seg.text.strip())
            return {
                "status": "transcribed",
                "language": info.language,
                "text": transcript,
            }
        finally:
            del model
            gc.collect()
