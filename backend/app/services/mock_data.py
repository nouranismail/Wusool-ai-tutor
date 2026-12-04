"""
Temporary voice mock helpers (deferred until Engineer 5 finishes ai_voice).
"""
from __future__ import annotations

from backend.app.schemas.voice import STTResponse, VoiceChatResponse


def mock_stt(lang: str) -> STTResponse:
    if lang == "ar":
        return STTResponse(text="كيف يعمل الإنترنت")
    return STTResponse(text="How does the internet work?")


def mock_voice_chat(lang: str) -> VoiceChatResponse:
    if lang == "ar":
        return VoiceChatResponse(
            transcript="كيف يعمل الإنترنت",
            reply="الإنترنت هو شبكة عالمية من الحواسيب المتصلة ببعضها. هذا رد تجريبي.",
            audioUrl=None,
        )
    return VoiceChatResponse(
        transcript="How does the internet work?",
        reply="The internet is a global network of connected computers. This is a mock reply.",
        audioUrl=None,
    )
