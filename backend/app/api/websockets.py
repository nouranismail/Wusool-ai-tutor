"""
WebSocket endpoints.

WS /ws/presence?token=<child_jwt>
    Persistent connection for live friend presence and social notifications.

WS /ws/sessions/{id}?token=<child_jwt>
    Live session room for English practice (AI Tutor powered by AI Core).
"""
from __future__ import annotations

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from backend.app.core.dependencies import decode_ws_token
from backend.app.core.websocket_manager import manager
from backend.app.db.models.child import Child
from backend.app.db.models.english_session import EnglishSession, SessionParticipant
from backend.app.db.models.friend import Friendship
from backend.app.db.session import get_session
from backend.app.services.ai_runtime import get_ai_runtime
from backend.app.services.curriculum_catalog import get_curriculum_catalog
from backend.app.services.session_ai_service import (
    broadcast_session_turn,
    clear_room_history,
)

router = APIRouter()


def _friend_ids(db: Session, child_id: int) -> list[int]:
    rows = db.query(Friendship).filter(
        (Friendship.child_a_id == child_id) | (Friendship.child_b_id == child_id)
    ).all()
    return [
        r.child_b_id if r.child_a_id == child_id else r.child_a_id
        for r in rows
    ]


def _room_participants_snapshot(session_id: str) -> tuple[list[dict], list[tuple[int, str]]]:
    """Return (WS participants list including Wusool AI, human (id, name) pairs)."""
    ids = list(manager.sessions.get(session_id, {}).keys())
    by_id: dict[int, Child] = {}
    if ids:
        db = get_session()
        try:
            by_id = {c.id: c for c in db.query(Child).filter(Child.id.in_(ids)).all()}
        finally:
            db.close()

    people = [
        {
            "id": cid,
            "name": by_id[cid].name if cid in by_id else f"Child {cid}",
            "username": by_id[cid].username if cid in by_id else None,
            "isAI": False,
        }
        for cid in ids
    ]
    pairs = [(p["id"], p["name"]) for p in people]
    people.append({"id": 0, "name": "Wusool AI", "username": None, "isAI": True})
    return people, pairs


# ---------------------------------------------------------------------------
# WS /ws/presence
# ---------------------------------------------------------------------------

@router.websocket("/presence")
async def ws_presence(ws: WebSocket, token: str = Query(...)):
    db = get_session()
    try:
        child = decode_ws_token(token, db)
    except Exception:
        await ws.close(code=4001)
        db.close()
        return

    child_id = child.id
    friend_ids = _friend_ids(db, child_id)
    db.close()

    await manager.connect_presence(child_id, ws)
    await manager.notify_presence_change(child_id, online=True, friend_ids=friend_ids)

    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect_presence(child_id)
        db2 = get_session()
        try:
            offline_friend_ids = _friend_ids(db2, child_id)
        finally:
            db2.close()
        await manager.notify_presence_change(child_id, online=False, friend_ids=offline_friend_ids)


# ---------------------------------------------------------------------------
# WS /ws/sessions/{session_id}
# ---------------------------------------------------------------------------

@router.websocket("/sessions/{session_id}")
async def ws_session(session_id: str, ws: WebSocket, token: str = Query(...)):
    db = get_session()
    try:
        child = decode_ws_token(token, db)
    except Exception:
        await ws.close(code=4001)
        db.close()
        return

    # Require existing room and confirmed SessionParticipant membership
    session_row = db.query(EnglishSession).filter(EnglishSession.id == session_id).first()
    is_member = (
        db.query(SessionParticipant)
        .filter(
            SessionParticipant.session_id == session_id,
            SessionParticipant.child_id == child.id,
        )
        .first()
        is not None
    )
    if not session_row or not is_member:
        await ws.close(code=4004 if not session_row else 4003)
        db.close()
        return

    session_title = session_row.title
    db.expunge(child)
    db.close()

    await manager.connect_session(session_id, child.id, ws)

    people, _pairs = _room_participants_snapshot(session_id)
    await manager.broadcast_to_session(session_id, {"type": "participants", "list": people})
    await manager.broadcast_to_session(
        session_id,
        {"type": "joined", "user": {"id": child.id, "name": child.name}},
        exclude_child_id=child.id,
    )

    runtime_provider = ws.app.dependency_overrides.get(get_ai_runtime, get_ai_runtime)
    runtime = runtime_provider()
    catalog = get_curriculum_catalog()

    try:
        while True:
            data = await ws.receive_json()
            if not isinstance(data, dict):
                continue
            msg_type = data.get("type")

            if msg_type == "message":
                text = (data.get("text") or "").strip()
                if not text:
                    continue
                _, room_participants = _room_participants_snapshot(session_id)
                await broadcast_session_turn(
                    manager,
                    runtime,
                    catalog,
                    session_id=session_id,
                    session_title=session_title,
                    speaker_child=child,
                    participants=room_participants or [(child.id, child.name)],
                    text=text,
                )

            elif msg_type == "voice":
                await manager.broadcast_to_session(session_id, {"type": "ai_typing", "value": True})
                await manager.broadcast_to_session(
                    session_id,
                    {
                        "type": "message",
                        "from": {"id": 0, "name": "Wusool AI", "isAI": True},
                        "text": "Voice transcription is not enabled yet. Please send a text message!",
                        "audioUrl": None,
                    },
                )
                await manager.broadcast_to_session(session_id, {"type": "ai_typing", "value": False})

    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect_session(session_id, child.id)
        if manager.session_participant_count(session_id) == 0:
            clear_room_history(session_id)
        await manager.broadcast_to_session(
            session_id,
            {"type": "left", "user": {"id": child.id, "name": child.name}},
        )
        updated_people, _ = _room_participants_snapshot(session_id)
        await manager.broadcast_to_session(
            session_id, {"type": "participants", "list": updated_people}
        )
