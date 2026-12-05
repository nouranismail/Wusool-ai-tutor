import os
import uuid
from typing import Optional
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from backend.app.services.orchestrator import orchestrator

router = APIRouter(prefix="/voice", tags=["Voice"])
TEMP_UPLOAD_DIR = "backend/temp_uploads"
os.makedirs(TEMP_UPLOAD_DIR, exist_ok=True)


class TTSRequest(BaseModel):
    text: str
    lang: str = "ar"


@router.post("/stt")
async def speech_to_text(
    audio: UploadFile = File(...),
    lang: Optional[str] = Form(None),
):
    temp_path = os.path.join(TEMP_UPLOAD_DIR, f"{uuid.uuid4().hex}_{audio.filename or 'speech.webm'}")
    try:
        with open(temp_path, "wb") as f:
            f.write(await audio.read())
        hint = lang if lang in ("ar", "en") else None
        result = orchestrator.stt.transcribe(temp_path, hint_lang=hint)
        return {"text": result["text"], "language": result["language"]}
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


@router.post("/chat")
async def voice_chat(
    audio: UploadFile = File(...),
    lang: str = Form("ar"),
    lessonId: Optional[str] = Form(None),
    conversationId: Optional[str] = Form(None),
):
    temp_path = os.path.join(TEMP_UPLOAD_DIR, f"{uuid.uuid4().hex}_{audio.filename or 'speech.webm'}")
    try:
        with open(temp_path, "wb") as f:
            f.write(await audio.read())

        hint = lang if lang in ("ar", "en") else None
        stt_res = orchestrator.stt.transcribe(temp_path, hint_lang=hint)
        transcript = stt_res["text"]
        detected_lang = stt_res["language"] if transcript else (hint or "ar")

        if not transcript:
            reply = (
                "لم أسمع صوتك بوضوح يا بطل، حاول مرة أخرى!"
                if detected_lang == "ar"
                else "I didn't catch that clearly. Please try again!"
            )
        else:
            reply = orchestrator.ask_tutor(
                message=transcript,
                lang=detected_lang,
                lesson_id=lessonId,
            )

        audio_url = orchestrator.synthesize_to_url(reply, lang=detected_lang)
        return {
            "transcript": transcript,
            "reply": reply,
            "audioUrl": audio_url,
            "conversationId": conversationId or uuid.uuid4().hex,
        }
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


@router.post("/tts")
async def text_to_speech(req: TTSRequest):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Text is required")
    filename = f"tts_{uuid.uuid4().hex}.mp3"
    out_path = os.path.join("backend/static/audio", filename)
    orchestrator.tts.synthesize(text=req.text, lang=req.lang, output_path=out_path)
    return FileResponse(out_path, media_type="audio/mpeg", filename=filename)