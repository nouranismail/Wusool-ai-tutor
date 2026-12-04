"""
GET  /api/sessions
POST /api/sessions/{id}/join
POST /api/sessions/private
POST /api/sessions/{id}/invitations
POST /api/sessions/{id}/leave
POST /api/sessions/{id}/voice
"""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.core.dependencies import get_current_child, get_db
from backend.app.core.errors import ApiError
from backend.app.core.websocket_manager import manager as ws_manager
from backend.app.db.models.child import Child
from backend.app.db.models.english_session import EnglishSession, SessionParticipant
from backend.app.db.models.friend import Friendship
from backend.app.schemas.session import (
    CreatePrivateSessionRequest,
    CreatePrivateSessionResponse,
    InviteFriendRequest,
    InviteFriendResponse,
    JoinSessionResponse,
    ParticipantOut,
    SessionOut,
)
from backend.app.services.ai_runtime import AIRuntime, get_ai_runtime
from backend.app.services.curriculum_catalog import CurriculumCatalog, get_curriculum_catalog
from backend.app.services.mock_data import mock_stt
from backend.app.services.session_ai_service import broadcast_session_turn

router = APIRouter()
MAX_HUMAN = 2

_DEFAULT_SESSIONS = [
    {"id": "space",      "title": "Space Adventure", "title_ar": "مغامرة في الفضاء", "level": "beginner"},
    {"id": "animals-en", "title": "Animal Kingdom",  "title_ar": "مملكة الحيوانات",  "level": "intermediate"},
]


def _are_friends(db: Session, a: int, b: int) -> bool:
    return db.query(Friendship).filter(
        ((Friendship.child_a_id == a) & (Friendship.child_b_id == b)) |
        ((Friendship.child_a_id == b) & (Friendship.child_b_id == a))
    ).first() is not None


def _participant_count(db: Session, session_id: str) -> int:
    return db.query(SessionParticipant).filter(
        SessionParticipant.session_id == session_id
    ).count()


def _seed_default_sessions(db: Session) -> None:
    for s in _DEFAULT_SESSIONS:
        if not db.query(EnglishSession).filter(EnglishSession.id == s["id"]).first():
            db.add(EnglishSession(
                id=s["id"], title=s["title"],
                title_ar=s["title_ar"], level=s["level"],
            ))
    db.commit()


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
):
    _seed_default_sessions(db)
    db_sessions = db.query(EnglishSession).filter(EnglishSession.is_private.is_(False)).all()
    result = []
    for s in db_sessions:
        parts = db.query(SessionParticipant).filter(
            SessionParticipant.session_id == s.id
        ).all()
        children = db.query(Child).filter(Child.id.in_([p.child_id for p in parts])).all()
        result.append(SessionOut(
            id=s.id, title=s.title, titleAr=s.title_ar,
            level=s.level, people=len(parts), max=MAX_HUMAN, time="5:00",
            participants=[ParticipantOut(name=c.name) for c in children],
        ))
    return result


@router.post("/sessions/{session_id}/join", response_model=JoinSessionResponse)
def join_session(
    session_id: str,
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
):
    session = db.query(EnglishSession).filter(EnglishSession.id == session_id).first()
    if not session:
        raise HTTPException(404, "Session not found")

    already = db.query(SessionParticipant).filter(
        SessionParticipant.session_id == session_id,
        SessionParticipant.child_id == child.id,
    ).first()
    if not already:
        if _participant_count(db, session_id) >= MAX_HUMAN:
            raise HTTPException(400, "Session is full")
        db.add(SessionParticipant(session_id=session_id, child_id=child.id))
        db.commit()

    return JoinSessionResponse(roomId=session_id, wsToken=None)


@router.post("/sessions/private", response_model=CreatePrivateSessionResponse, status_code=201)
async def create_private_session(
    body: CreatePrivateSessionRequest,
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
):
    if len(body.usernames) > MAX_HUMAN - 1:
        raise ApiError(
            400,
            "too_many_invitees",
            f"A session holds {MAX_HUMAN} children at most — invite {MAX_HUMAN - 1} friend.",
        )

    invitees: list[Child] = []
    for uname in body.usernames:
        invitee = db.query(Child).filter(func.lower(Child.username) == uname).first()
        if not invitee:
            raise ApiError(404, "user_not_found", "User not found")
        if invitee.id == child.id:
            raise ApiError(400, "cannot_invite_self", "You cannot invite yourself")
        if not _are_friends(db, child.id, invitee.id):
            raise ApiError(403, "not_friends", "You can only invite friends to a private session")
        invitees.append(invitee)

    title = (body.title or "").strip() or "Private group"
    session_id = f"private-{int(time.time() * 1000)}"
    session = EnglishSession(
        id=session_id, title=title, title_ar=title,
        level="beginner", is_private=True,
    )
    db.add(session)
    db.add(SessionParticipant(session_id=session_id, child_id=child.id))
    db.commit()

    for invitee in invitees:
        await ws_manager.send_to_child(
            invitee.id,
            {
                "type": "invitation",
                "sessionId": session_id,
                "sessionTitle": title,
                "from": {"name": child.name, "username": child.username},
            },
        )

    return CreatePrivateSessionResponse(id=session_id, title=title)


@router.post("/sessions/{session_id}/invitations", response_model=InviteFriendResponse)
async def invite_to_session(
    session_id: str,
    body: InviteFriendRequest,
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
):
    session = db.query(EnglishSession).filter(EnglishSession.id == session_id).first()
    if not session:
        raise HTTPException(404, "Session not found")
    if _participant_count(db, session_id) >= MAX_HUMAN:
        raise HTTPException(400, "Session is full")
    if not _are_friends(db, child.id, body.friendId):
        raise HTTPException(403, "You can only invite friends")
    if not ws_manager.is_online(body.friendId):
        raise HTTPException(400, "Friend is not online")

    friend = db.query(Child).filter(Child.id == body.friendId).first()
    if not friend:
        raise HTTPException(404, "Friend not found")

    await ws_manager.send_to_child(
        body.friendId,
        {
            "type": "invitation",
            "sessionId": session_id,
            "sessionTitle": session.title,
            "from": {"name": child.name, "username": child.username},
        },
    )
    return InviteFriendResponse(ok=True)


@router.post("/sessions/{session_id}/leave", status_code=204)
def leave_session(
    session_id: str,
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
):
    part = db.query(SessionParticipant).filter(
        SessionParticipant.session_id == session_id,
        SessionParticipant.child_id == child.id,
    ).first()
    if part:
        db.delete(part)
        db.commit()
    return Response(status_code=204)


@router.post("/sessions/{session_id}/voice", status_code=204)
async def session_voice(
    session_id: str,
    audio: UploadFile = File(...),
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
    runtime: AIRuntime = Depends(get_ai_runtime),
    catalog: CurriculumCatalog = Depends(get_curriculum_catalog),
):
    """
    Voice message inside a session room.
    Uses mock STT (deferred until ai_voice is ready), broadcasts the transcript,
    and triggers the real AI Core English response via the session WebSocket.
    """
    await audio.read()
    transcript = mock_stt("en").text

    session_row = db.query(EnglishSession).filter(EnglishSession.id == session_id).first()
    session_title = session_row.title if session_row else session_id

    room_ids = list(ws_manager.sessions.get(session_id, {}).keys())
    room_children = (
        db.query(Child).filter(Child.id.in_(room_ids)).all()
        if room_ids
        else []
    )
    participants = [(c.id, c.name) for c in room_children] or [(child.id, child.name)]

    await broadcast_session_turn(
        ws_manager,
        runtime,
        catalog,
        session_id=session_id,
        session_title=session_title,
        speaker_child=child,
        participants=participants,
        text=transcript,
    )
    return Response(status_code=204)
