"""Voice I/O service – Whisper (STT) + gTTS (TTS).

STT: faster-whisper (drop-in replacement for openai-whisper, much faster on CPU)
TTS: gTTS (Google Text-to-Speech, offline-friendly)

Both are lazily imported so the app starts even if the optional deps are absent
(they degrade gracefully with a clear error message).
"""
from __future__ import annotations

import io
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass


class VoiceService:
    def __init__(self) -> None:
        self._whisper_model = None
        self._whisper_size = "base"  # tiny | base | small | medium | large

    # ------------------------------------------------------------------ #
    # Speech-to-Text
    # ------------------------------------------------------------------ #

    def _load_whisper(self):
        if self._whisper_model is None:
            try:
                from faster_whisper import WhisperModel  # type: ignore[import]
                self._whisper_model = WhisperModel(self._whisper_size, device="cpu", compute_type="int8")
            except ImportError as exc:
                raise RuntimeError(
                    "faster-whisper is not installed. "
                    "Run: pip install faster-whisper"
                ) from exc
        return self._whisper_model

    def transcribe(self, audio_bytes: bytes, language: str | None = None) -> dict:
        """
        Transcribe raw audio bytes (WAV/MP3/OGG/WebM) to text.

        Returns:
            {"text": str, "language": str, "segments": list[dict]}
        """
        model = self._load_whisper()

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        try:
            segments, info = model.transcribe(
                tmp_path,
                language=language,
                beam_size=3,
                vad_filter=True,
            )
            seg_list = [{"start": s.start, "end": s.end, "text": s.text.strip()} for s in segments]
            full_text = " ".join(s["text"] for s in seg_list).strip()
        finally:
            Path(tmp_path).unlink(missing_ok=True)

        return {
            "text": full_text,
            "language": info.language,
            "language_probability": round(info.language_probability, 3),
            "segments": seg_list,
        }

    # ------------------------------------------------------------------ #
    # Text-to-Speech
    # ------------------------------------------------------------------ #

    def synthesize(self, text: str, language: str = "en") -> bytes:
        """
        Convert text to MP3 audio bytes using gTTS.

        Args:
            text:     The text to speak.
            language: BCP-47 language tag (e.g. "en", "hi", "ta").

        Returns:
            Raw MP3 bytes.
        """
        try:
            from gtts import gTTS  # type: ignore[import]
        except ImportError as exc:
            raise RuntimeError(
                "gTTS is not installed. Run: pip install gtts"
            ) from exc

        buf = io.BytesIO()
        tts = gTTS(text=text, lang=language, slow=False)
        tts.write_to_fp(buf)
        buf.seek(0)
        return buf.read()

    # ------------------------------------------------------------------ #
    # Language detection helper
    # ------------------------------------------------------------------ #

    @staticmethod
    def detect_language_code(language_hint: str) -> str:
        """Map common language names to BCP-47 codes for gTTS."""
        mapping = {
            "english": "en",
            "hindi": "hi",
            "tamil": "ta",
            "telugu": "te",
            "kannada": "kn",
            "bengali": "bn",
            "marathi": "mr",
            "gujarati": "gu",
        }
        return mapping.get(language_hint.lower(), language_hint[:2].lower())


voice_service = VoiceService()
