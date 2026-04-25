"""Voice endpoints – STT (transcribe) and TTS (synthesize)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import Response

from app.api.deps.auth import get_current_customer
from app.db.models.customer import Customer
from app.schemas.voice import SynthesizeRequest, TranscribeResponse
from app.services.voice_service import voice_service

router = APIRouter(prefix="/voice", tags=["voice"])

_MAX_AUDIO_BYTES = 25 * 1024 * 1024  # 25 MB


@router.post("/transcribe", response_model=TranscribeResponse)
async def transcribe_audio(
    file: UploadFile = File(..., description="WAV / MP3 / OGG / WebM audio file"),
    language: str | None = None,
    _: Customer = Depends(get_current_customer),
) -> TranscribeResponse:
    """Convert uploaded audio to text using Whisper."""
    audio_bytes = await file.read()
    if len(audio_bytes) > _MAX_AUDIO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Audio file exceeds 25 MB limit.",
        )
    try:
        result = voice_service.transcribe(audio_bytes, language=language)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    return TranscribeResponse(**result)


@router.post("/synthesize", response_class=Response)
async def synthesize_speech(
    payload: SynthesizeRequest,
    _: Customer = Depends(get_current_customer),
) -> Response:
    """Convert text to MP3 audio using gTTS."""
    lang_code = voice_service.detect_language_code(payload.language)
    try:
        mp3_bytes = voice_service.synthesize(payload.text, language=lang_code)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    return Response(content=mp3_bytes, media_type="audio/mpeg")
