"""Stable voice contracts for the upcoming STT and TTS providers."""
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile

from backend.app.core.dependencies import get_current_child
from backend.app.core.errors import ApiError
from backend.app.db.models.child import Child
from backend.app.schemas.voice import STTResponse, TTSRequest, VoiceChatResponse

router = APIRouter()
unavailable = {501: {"description": "Voice provider not connected"}}


def voice_unavailable() -> None:
    raise ApiError(501, "voice_unavailable", "Voice is not available yet. Please use text.")


@router.get("/voice/capabilities")
def voice_capabilities(_: Child = Depends(get_current_child)):
    return {"stt": False, "tts": False, "chat": False, "sessionVoice": False}


@router.post("/voice/stt", response_model=STTResponse, responses=unavailable)
async def speech_to_text(audio: UploadFile = File(...), lang: Literal["ar", "en"] = Form("ar"), _: Child = Depends(get_current_child)):
    voice_unavailable()


@router.post("/voice/chat", response_model=VoiceChatResponse, responses=unavailable)
async def voice_chat(
    audio: UploadFile = File(...), lang: Literal["ar", "en"] = Form("ar"),
    lessonId: str = Form(""), conversationId: str | None = Form(None),
    subject: str = Form("english"), _: Child = Depends(get_current_child),
):
    voice_unavailable()


@router.post("/voice/tts", response_class=Response, responses={200: {"content": {"audio/mpeg": {}}}, **unavailable})
async def text_to_speech(body: TTSRequest, _: Child = Depends(get_current_child)):
    voice_unavailable()
