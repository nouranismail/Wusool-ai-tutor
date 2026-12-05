import os
import json
import uuid
import base64
from typing import Dict, List, Optional
from fastapi import APIRouter, HTTPException, Header, UploadFile, File, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from backend.app.services.orchestrator import orchestrator

router = APIRouter(tags=["Auth, Friends & Sessions"])
ws_router = APIRouter(tags=["WebSockets"])

RESERVED_USERNAMES = {"admin", "wusool", "support"}
room_connections: Dict[str, List[WebSocket]] = {}


class RegisterRequest(BaseModel):
    parentName: str
    email: str
    password: str
    childName: str
    username: str
    grade: int
    accessibility: str


class LoginRequest(BaseModel):
    identifier: str
    password: str


class ChildRequest(BaseModel):
    name: str
    username: str
    grade: int
    accessibility: str
    parentPassword: str


class PrivateSessionRequest(BaseModel):
    title: Optional[str] = "Private Group"
    usernames: List[str] = []


def _format_user(row) -> dict:
    with orchestrator._conn() as c:
        kids = c.execute("SELECT id, name, username, grade, accessibility FROM children WHERE parent_email = ?", (row["email"],)).fetchall()
    return {
        "id": row["id"],
        "name": row["name"],
        "username": row["username"],
        "grade": row["grade"],
        "accessibility": row["accessibility"],
        "parent": {"name": row["parent_name"], "email": row["email"]},
        "children": [dict(k) for k in kids],
    }


def _require_user(authorization: Optional[str]):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail={"code": "no_session", "detail": "Missing token"})
    token = authorization.split(" ", 1)[1].strip()
    with orchestrator._conn() as c:
        row = c.execute(
            "SELECT u.* FROM users u JOIN tokens t ON u.id = t.user_id WHERE t.token = ?",
            (token,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=401, detail={"code": "no_session", "detail": "Invalid token"})
    return row


@router.post("/auth/register")
def register(req: RegisterRequest):
    if req.grade not in (4, 5):
        raise HTTPException(status_code=400, detail={"code": "unsupported_grade", "detail": "Only grades 4 and 5 are supported"})
    clean_user = req.username.replace("@", "").strip().lower()
    clean_email = req.email.strip().lower()
    if clean_user in RESERVED_USERNAMES:
        raise HTTPException(status_code=409, detail={"code": "username_taken", "detail": "Username reserved"})

    with orchestrator._conn() as c:
        if c.execute("SELECT 1 FROM users WHERE email = ?", (clean_email,)).fetchone():
            raise HTTPException(status_code=409, detail={"code": "email_taken", "detail": "Email already registered"})
        if c.execute("SELECT 1 FROM users WHERE LOWER(username) = ?", (clean_user,)).fetchone():
            raise HTTPException(status_code=409, detail={"code": "username_taken", "detail": "Username already taken"})

        cur = c.execute(
            "INSERT INTO users (name, username, grade, accessibility, parent_name, email, password_hash) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (req.childName.strip(), clean_user, req.grade, req.accessibility, req.parentName.strip(), clean_email, orchestrator.hash_pw(req.password)),
        )
        user_id = cur.lastrowid
        token = uuid.uuid4().hex
        c.execute("INSERT INTO tokens (token, user_id) VALUES (?, ?)", (token, user_id))
        row = c.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    return {"token": token, "user": _format_user(row)}


@router.post("/auth/login")
def login(req: LoginRequest):
    ident = req.identifier.replace("@", "").strip().lower()
    raw_ident = req.identifier.strip().lower()
    pw_hash = orchestrator.hash_pw(req.password)
    with orchestrator._conn() as c:
        row = c.execute(
            "SELECT * FROM users WHERE (LOWER(email) = ? OR LOWER(username) = ?) AND password_hash = ?",
            (raw_ident, ident, pw_hash),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=401, detail={"code": "invalid_credentials", "detail": "Invalid credentials"})
        token = uuid.uuid4().hex
        c.execute("INSERT INTO tokens (token, user_id) VALUES (?, ?)", (token, row["id"]))
    return {"token": token, "user": _format_user(row)}


@router.post("/auth/logout", status_code=204)
def logout(authorization: Optional[str] = Header(None)):
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1].strip()
        with orchestrator._conn() as c:
            c.execute("DELETE FROM tokens WHERE token = ?", (token,))
    return None


@router.get("/me")
def get_me(authorization: Optional[str] = Header(None)):
    return _format_user(_require_user(authorization))


@router.get("/users/check-username")
def check_username(u: str):
    clean = u.replace("@", "").strip().lower()
    if clean in RESERVED_USERNAMES:
        return {"available": False}
    with orchestrator._conn() as c:
        exists = c.execute("SELECT 1 FROM users WHERE LOWER(username) = ?", (clean,)).fetchone()
    return {"available": not bool(exists)}


@router.post("/children")
def create_child(req: ChildRequest, authorization: Optional[str] = Header(None)):
    user = _require_user(authorization)
    if req.grade not in (4, 5):
        raise HTTPException(status_code=400, detail={"code": "unsupported_grade", "detail": "Grade 4 or 5 only"})
    if orchestrator.hash_pw(req.parentPassword) != user["password_hash"]:
        raise HTTPException(status_code=403, detail={"code": "wrong_parent_password", "detail": "Wrong parent password"})
    clean_u = req.username.replace("@", "").strip().lower()
    with orchestrator._conn() as c:
        cur = c.execute(
            "INSERT INTO children (parent_email, name, username, grade, accessibility) VALUES (?, ?, ?, ?, ?)",
            (user["email"], req.name.strip(), clean_u, req.grade, req.accessibility),
        )
        return {"id": cur.lastrowid, "name": req.name.strip(), "username": clean_u, "grade": req.grade, "accessibility": req.accessibility}


@router.patch("/me/settings")
def patch_settings(settings: dict, authorization: Optional[str] = Header(None)):
    user = _require_user(authorization)
    with orchestrator._conn() as c:
        c.execute("UPDATE users SET settings_json = ? WHERE id = ?", (json.dumps(settings), user["id"]))
    return settings


@router.get("/friends")
def get_friends():
    return []


@router.get("/friends/requests")
def get_friend_requests():
    return []


@router.post("/friends/requests")
def send_friend_request(body: dict):
    return {"ok": True}


@router.post("/friends/requests/{req_id}/{action}")
def respond_friend_request(req_id: str, action: str):
    return {"ok": True}


@router.get("/sessions")
def list_sessions():
    out = []
    for r in orchestrator.active_rooms.values():
        out.append({**r, "people": len(r["participants"]) + 1})
    return out


@router.post("/sessions/{session_id}/join")
def join_session(session_id: str):
    return {"roomId": session_id}


@router.post("/sessions/private")
def create_private_session(req: PrivateSessionRequest):
    room_id = f"private-{uuid.uuid4().hex[:6]}"
    orchestrator.active_rooms[room_id] = {
        "id": room_id,
        "title": req.title or "Private Group",
        "titleAr": req.title or "مجموعة خاصة",
        "level": "beginner",
        "max": 2,
        "time": "Now",
        "participants": [],
    }
    return {"id": room_id, "title": req.title or "Private Group"}


@router.post("/sessions/{session_id}/leave")
def leave_session(session_id: str):
    return None


@router.post("/sessions/{session_id}/invitations")
def invite_friend(session_id: str, body: dict):
    return {"ok": True}


@router.post("/sessions/{session_id}/voice", status_code=204)
async def session_voice(session_id: str, audio: UploadFile = File(...)):
    temp_path = os.path.join("backend/temp_uploads", f"{uuid.uuid4().hex}.webm")
    with open(temp_path, "wb") as f:
        f.write(await audio.read())
    stt_res = orchestrator.stt.transcribe(temp_path, hint_lang="en")
    if os.path.exists(temp_path):
        os.remove(temp_path)
    text = stt_res["text"]
    if text:
        ai_reply = orchestrator.ask_tutor(message=text, lang="en", subject="English")
        audio_url = orchestrator.synthesize_to_url(ai_reply, lang="en")
        await _broadcast(session_id, {
            "type": "message",
            "from": {"id": "ai", "name": "Rachel (AI Tutor)", "isAI": True},
            "text": ai_reply,
            "audioUrl": audio_url,
        })
    return None


async def _broadcast(session_id: str, payload: dict):
    for ws in list(room_connections.get(session_id, [])):
        try:
            await ws.send_text(json.dumps(payload))
        except Exception:
            pass


@ws_router.websocket("/presence")
async def ws_presence(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass


@ws_router.websocket("/sessions/{session_id}")
async def ws_session_room(websocket: WebSocket, session_id: str):
    await websocket.accept()
    room_connections.setdefault(session_id, []).append(websocket)
    await websocket.send_text(json.dumps({
        "type": "participants",
        "list": [{"id": "ai", "name": "Rachel (AI Tutor)", "username": "rachel_ai", "isAI": True}],
    }))
    try:
        while True:
            raw = await websocket.receive_text()
            data = json.loads(raw)
            if data.get("type") == "message" and data.get("text"):
                await _broadcast(session_id, {"type": "ai_typing", "value": True})
                ai_reply = orchestrator.ask_tutor(message=data["text"], lang="en", subject="English")
                audio_url = orchestrator.synthesize_to_url(ai_reply, lang="en")
                await _broadcast(session_id, {"type": "ai_typing", "value": False})
                await _broadcast(session_id, {
                    "type": "message",
                    "from": {"id": "ai", "name": "Rachel (AI Tutor)", "isAI": True},
                    "text": ai_reply,
                    "audioUrl": audio_url,
                })
    except WebSocketDisconnect:
        room_connections.get(session_id, []).remove(websocket)