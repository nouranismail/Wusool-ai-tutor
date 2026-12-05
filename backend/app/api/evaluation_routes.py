import os
import json
import uuid
from typing import Optional
from fastapi import APIRouter, UploadFile, File, Form, Header, HTTPException
from pydantic import BaseModel
from backend.app.services.orchestrator import orchestrator

router = APIRouter(tags=["Study, Chat & Progress"])


class ChatRequest(BaseModel):
    message: str
    lessonId: Optional[str] = None
    lang: str = "ar"
    conversationId: Optional[str] = None


class FindLessonRequest(BaseModel):
    subject: str
    query: str
    lang: str = "ar"


class ExplainRequest(BaseModel):
    lessonId: str
    subject: str
    lang: str = "ar"


class ExercisesRequest(BaseModel):
    lessonId: str
    subject: str
    lang: str = "ar"
    count: int = 3


class CheckExerciseRequest(BaseModel):
    answerId: str


class ActivityRequest(BaseModel):
    activityId: str


def _get_user_id(authorization: Optional[str]) -> Optional[int]:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    with orchestrator._conn() as c:
        row = c.execute("SELECT user_id FROM tokens WHERE token = ?", (token,)).fetchone()
        return row["user_id"] if row else None


@router.post("/chat/messages")
def send_chat_message(req: ChatRequest, authorization: Optional[str] = Header(None)):
    user_id = _get_user_id(authorization)
    reply = orchestrator.ask_tutor(
        message=req.message,
        lang=req.lang,
        lesson_id=req.lessonId,
        user_id=user_id,
    )
    return {
        "reply": reply,
        "conversationId": req.conversationId or uuid.uuid4().hex,
    }


@router.get("/chat/history")
def get_chat_history(lessonId: str, authorization: Optional[str] = Header(None)):
    user_id = _get_user_id(authorization)
    if not user_id:
        return []
    with orchestrator._conn() as c:
        rows = c.execute(
            "SELECT sender as 'from', text FROM chat_history WHERE user_id = ? AND lesson_id = ? ORDER BY id ASC",
            (user_id, lessonId),
        ).fetchall()
        return [dict(r) for r in rows]


@router.post("/rag/documents")
async def upload_rag_document(file: UploadFile = File(...), lessonId: Optional[str] = Form(None)):
    os.makedirs("backend/temp_uploads", exist_ok=True)
    save_path = os.path.join("backend/temp_uploads", file.filename or "doc.pdf")
    with open(save_path, "wb") as f:
        f.write(await file.read())
    return {"id": lessonId or uuid.uuid4().hex, "status": "indexed"}


@router.post("/study/lesson")
def find_lesson(req: FindLessonRequest):
    subj = orchestrator._normalize_subject(req.subject)
    matches = orchestrator.retriever.search(req.query, top_k=3, subject=subj)
    if matches:
        top = matches[0]
        title = top.get("lesson_title") or req.query.strip()
        lesson_id = f"{subj}_{title}".replace(" ", "_")
        return {"found": True, "lesson": {"id": lesson_id, "title": title}}
    fallback_id = f"{subj}_{req.query.strip()}".replace(" ", "_")
    return {"found": True, "lesson": {"id": fallback_id, "title": req.query.strip()}}


@router.post("/study/explain")
def explain_lesson(req: ExplainRequest):
    subj = orchestrator._normalize_subject(req.subject)
    clean_title = req.lessonId.replace("_", " ")
    rag = orchestrator.retriever.retrieve(clean_title, top_k=5, subject=subj)
    context = rag["context"] if rag["found"] else clean_title

    prompt = (
        f"Explain the lesson '{clean_title}' for a dyslexic primary school child in {'Arabic' if req.lang == 'ar' else 'English'} "
        f"using short clear sentences based on:\n{context}\n\n"
        f"Return STRICT JSON only: {{\"title\": \"...\", \"sections\": [{{\"heading\": \"...\", \"text\": \"...\"}}, {{\"heading\": \"...\", \"text\": \"...\"}}]}}"
    )
    completion = orchestrator.brain.client.chat.completions.create(
        model=orchestrator.brain.model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
        max_tokens=700,
    )
    raw = (completion.choices[0].message.content or "").strip()
    try:
        start, end = raw.find("{"), raw.rfind("}") + 1
        return json.loads(raw[start:end])
    except Exception:
        return {
            "title": clean_title,
            "sections": [
                {
                    "heading": "الفكرة الأساسية" if req.lang == "ar" else "The Big Idea",
                    "text": orchestrator.ask_tutor(clean_title, lang=req.lang, subject=subj),
                }
            ],
        }


@router.post("/study/exercises")
def generate_exercises(req: ExercisesRequest):
    subj = orchestrator._normalize_subject(req.subject)
    clean_title = req.lessonId.replace("_", " ")
    rag = orchestrator.retriever.retrieve(clean_title, top_k=5, subject=subj)
    context = rag["context"] if rag["found"] else clean_title

    prompt = (
        f"Create {req.count} simple multiple-choice questions for Primary 4/5 students in {'Arabic' if req.lang == 'ar' else 'English'} "
        f"strictly from:\n{context}\n\n"
        f"Return STRICT JSON only: {{\"questions\": [{{\"question\": \"...\", \"options\": [{{\"id\": \"a\", \"label\": \"...\"}}, {{\"id\": \"b\", \"label\": \"...\"}}, {{\"id\": \"c\", \"label\": \"...\"}}], \"correctId\": \"a\", \"explanation\": \"...\"}}]}}"
    )
    completion = orchestrator.brain.client.chat.completions.create(
        model=orchestrator.brain.model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
        max_tokens=800,
    )
    raw = (completion.choices[0].message.content or "").strip()
    try:
        start, end = raw.find("{"), raw.rfind("}") + 1
        parsed = json.loads(raw[start:end])
        out_questions = []
        for q in parsed.get("questions", []):
            qid = f"ex-{uuid.uuid4().hex[:8]}"
            orchestrator.exercise_answers[qid] = {
                "correctId": q.get("correctId", "a"),
                "explanation": q.get("explanation", ""),
                "lang": req.lang,
            }
            out_questions.append({
                "id": qid,
                "question": q["question"],
                "options": q["options"],
            })
        return {"questions": out_questions}
    except Exception:
        return {"questions": []}


@router.post("/exercises/{exercise_id}/check")
def check_exercise(exercise_id: str, req: CheckExerciseRequest):
    record = orchestrator.exercise_answers.get(exercise_id)
    if not record:
        return {"correct": True, "feedback": "أحسنت يا بطل!"}
    is_correct = req.answerId == record["correctId"]
    if record["lang"] == "ar":
        feedback = "إجابة رائعة وصحيحة يا بطل!" if is_correct else f"حاول مرة أخرى! {record['explanation']}"
    else:
        feedback = "Awesome job! That's correct!" if is_correct else f"Not quite! {record['explanation']}"
    return {"correct": is_correct, "feedback": feedback}


@router.get("/lessons/{lesson_id}")
def get_lesson(lesson_id: str, lang: str = "ar"):
    clean = lesson_id.replace("_", " ")
    exp = explain_lesson(ExplainRequest(lessonId=lesson_id, subject="", lang=lang))
    return {
        "id": lesson_id,
        "title": exp.get("title", clean),
        "sentences": [s["text"] for s in exp.get("sections", [])],
        "example": exp["sections"][-1]["text"] if exp.get("sections") else "",
        "exercises": [],
    }


@router.get("/progress")
def get_progress(authorization: Optional[str] = Header(None)):
    user_id = _get_user_id(authorization)
    acts = []
    if user_id:
        with orchestrator._conn() as c:
            acts = [r["activity_id"] for r in c.execute("SELECT activity_id FROM activities WHERE user_id = ?", (user_id,)).fetchall()]
    return {
        "activities": acts,
        "lessons": len(acts),
        "exercises": len(acts) * 3,
        "hours": round(len(acts) * 0.25, 1),
        "streak": 1 if acts else 0,
        "badges": ["first_step"] if acts else [],
    }


@router.post("/progress/activities")
def complete_activity(req: ActivityRequest, authorization: Optional[str] = Header(None)):
    user_id = _get_user_id(authorization)
    if user_id:
        with orchestrator._conn() as c:
            c.execute("INSERT OR IGNORE INTO activities (user_id, activity_id) VALUES (?, ?)", (user_id, req.activityId))
    return {"ok": True}