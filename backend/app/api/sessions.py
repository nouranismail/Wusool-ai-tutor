"""Private, two-child English practice sessions."""
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.core.dependencies import get_current_child, get_db
from backend.app.core.errors import ApiError
from backend.app.core.websocket_manager import manager
from backend.app.db.models.child import Child
from backend.app.db.models.english_session import EnglishSession, SessionInvitation, SessionParticipant
from backend.app.api.friends import _are_friends
from backend.app.schemas.session import CreatePrivateSessionRequest, CreatePrivateSessionResponse, InviteFriendRequest, JoinSessionResponse
from backend.app.api.voice import voice_unavailable

router = APIRouter()


def get_room_pair(db: Session, session_id: str, child_id: int) -> SessionInvitation:
    pair = db.get(SessionInvitation, session_id)
    if pair is None or child_id not in (pair.host_id, pair.friend_id):
        raise HTTPException(404, "Private session not found")
    if not _are_friends(db, pair.host_id, pair.friend_id):
        raise HTTPException(403, "Only approved friends can join this session")
    return pair


def require_online_pair(pair: SessionInvitation) -> None:
    if not (manager.is_online(pair.host_id) and manager.is_online(pair.friend_id)):
        raise ApiError(409, "friend_offline", "Both children must be online")


def is_member(db: Session, session_id: str, child_id: int) -> bool:
    return db.query(SessionParticipant).filter_by(session_id=session_id, child_id=child_id).first() is not None


async def notify_invitation(session_id: str, title: str, host: Child, friend_id: int) -> None:
    await manager.send_to_child(friend_id, {
        "type": "invitation", "sessionId": session_id, "sessionTitle": title,
        "from": {"name": host.name, "username": host.username},
    })


@router.get("/sessions")
def list_sessions(child: Child = Depends(get_current_child), db: Session = Depends(get_db)):
    rows = db.query(EnglishSession, SessionInvitation).join(SessionInvitation).filter(
        (SessionInvitation.host_id == child.id) | (SessionInvitation.friend_id == child.id)
    ).order_by(EnglishSession.created_at.desc()).all()
    return [{"id": room.id, "title": room.title, "people": manager.session_participant_count(room.id), "max": 2}
            for room, pair in rows if manager.is_online(pair.host_id) and manager.is_online(pair.friend_id)
            and _are_friends(db, pair.host_id, pair.friend_id)]


@router.post("/sessions/private", response_model=CreatePrivateSessionResponse, status_code=201)
async def create_private_session(body: CreatePrivateSessionRequest, child: Child = Depends(get_current_child), db: Session = Depends(get_db)):
    if len(body.usernames) != 1:
        raise ApiError(400, "too_many_invitees", "Invite exactly one friend")
    friend = db.query(Child).filter(func.lower(Child.username) == body.usernames[0]).first()
    if not friend:
        raise HTTPException(404, "Friend not found")
    if friend.id == child.id or not _are_friends(db, child.id, friend.id):
        raise HTTPException(403, "You can only invite approved friends")
    session_id = f"private-{uuid4().hex}"
    pair = SessionInvitation(session_id=session_id, host_id=child.id, friend_id=friend.id)
    require_online_pair(pair)
    title = (body.title or "").strip() or "English practice"
    db.add(EnglishSession(id=session_id, title=title, title_ar=title, is_private=True))
    db.flush()
    db.add_all([pair, SessionParticipant(session_id=session_id, child_id=child.id)])
    db.commit()
    await notify_invitation(session_id, title, child, friend.id)
    return CreatePrivateSessionResponse(id=session_id, title=title)


@router.post("/sessions/{session_id}/join", response_model=JoinSessionResponse)
async def join_session(session_id: str, child: Child = Depends(get_current_child), db: Session = Depends(get_db)):
    pair = get_room_pair(db, session_id, child.id)
    require_online_pair(pair)
    if not is_member(db, session_id, child.id):
        db.add(SessionParticipant(session_id=session_id, child_id=child.id))
        db.commit()
    return JoinSessionResponse(roomId=session_id)


@router.post("/sessions/{session_id}/invitations")
async def invite_to_session(session_id: str, body: InviteFriendRequest, child: Child = Depends(get_current_child), db: Session = Depends(get_db)):
    pair = get_room_pair(db, session_id, child.id)
    if child.id != pair.host_id or body.friendId != pair.friend_id:
        raise HTTPException(403, "Only the host can resend the existing invitation")
    require_online_pair(pair)
    await notify_invitation(session_id, db.get(EnglishSession, session_id).title, child, pair.friend_id)
    return {"ok": True}


@router.post("/sessions/{session_id}/leave", status_code=204)
async def leave_session(session_id: str, child: Child = Depends(get_current_child), db: Session = Depends(get_db)):
    pair = db.get(SessionInvitation, session_id)
    if pair and child.id in (pair.host_id, pair.friend_id):
        db.query(SessionParticipant).filter_by(session_id=session_id, child_id=child.id).delete()
        db.commit()
        socket = manager.sessions.get(session_id, {}).get(child.id)
        if socket:
            await manager.close_socket(socket, code=1000)
    return Response(status_code=204)


@router.post("/sessions/{session_id}/voice", status_code=204, responses={501: {"description": "Voice provider not connected"}})
async def session_voice(session_id: str, audio: UploadFile = File(...), child: Child = Depends(get_current_child), db: Session = Depends(get_db)):
    get_room_pair(db, session_id, child.id)
    if not is_member(db, session_id, child.id):
        raise HTTPException(403, "Join the session before sending a message")
    voice_unavailable()
