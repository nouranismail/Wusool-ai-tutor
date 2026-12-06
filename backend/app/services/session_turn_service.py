"""Queue room turns independently of signaling and share each synthesized reply."""
import asyncio
from collections import deque
from dataclasses import dataclass, field
import logging
from time import monotonic
from uuid import uuid4

from backend.app.core.errors import ApiError
from backend.app.core.websocket_manager import manager
from backend.app.db.models.child import Child
from backend.app.services import voice_service
from backend.app.services.ai_runtime import AIRuntime
from backend.app.services.curriculum_catalog import CurriculumCatalog
from backend.app.services.session_ai_service import clear_room_history, generate_session_ai_reply

logger = logging.getLogger(__name__)
MAX_QUEUED_TURNS = 4
AUDIO_TTL = 300
MAX_ROOM_CLIPS = 6


@dataclass
class RoomTurn:
    generation: str
    title: str
    speaker: Child
    participants: list[tuple[int, str]]
    text: str
    runtime: AIRuntime
    catalog: CurriculumCatalog
    spoken: bool = False


@dataclass
class RoomTurns:
    pending: deque[RoomTurn] = field(default_factory=deque)
    clips: dict[str, tuple[float, bytes]] = field(default_factory=dict)
    worker: asyncio.Task | None = None

    def prune_clips(self) -> None:
        now = monotonic()
        for clip_id, (expires, _) in list(self.clips.items()):
            if expires <= now:
                del self.clips[clip_id]

    def save_clip(self, clip_id: str, audio: bytes) -> None:
        self.prune_clips()
        if len(self.clips) >= MAX_ROOM_CLIPS:
            del self.clips[next(iter(self.clips))]
        self.clips[clip_id] = (monotonic() + AUDIO_TTL, audio)


_rooms: dict[str, RoomTurns] = {}


def queue_turn(session_id: str, turn: RoomTurn) -> None:
    if manager.session_generation(session_id) != turn.generation:
        raise ApiError(409, "friend_unavailable", "Both children must join the room.")
    room = _rooms.setdefault(session_id, RoomTurns())
    if len(room.pending) >= MAX_QUEUED_TURNS:
        raise ApiError(429, "session_busy", "Wait for the tutor before sending another message.")
    room.pending.append(turn)
    if room.worker is None or room.worker.done():
        room.worker = asyncio.create_task(_deliver_turns(session_id, room))


def get_clip(session_id: str, clip_id: str) -> bytes | None:
    room = _rooms.get(session_id)
    if room:
        room.prune_clips()
        clip = room.clips.get(clip_id)
        if clip:
            return clip[1]
    return None


def clear_turns(session_id: str) -> None:
    room = _rooms.pop(session_id, None)
    if room and room.worker:
        room.worker.cancel()
    clear_room_history(session_id)


async def _deliver_turns(session_id: str, room: RoomTurns) -> None:
    while room.pending:
        turn = room.pending.popleft()
        if manager.session_generation(session_id) == turn.generation:
            await _deliver_turn(session_id, room, turn)


async def _deliver_turn(session_id: str, room: RoomTurns, turn: RoomTurn) -> None:
    async def broadcast(event: dict, exclude: int | None = None) -> None:
        await manager.broadcast_to_session(session_id, event, exclude, generation=turn.generation)

    speaker = turn.speaker
    await broadcast({
        "type": "message", "from": {"id": speaker.id, "name": speaker.name, "isAI": False},
        "text": turn.text, "audioUrl": None,
    }, exclude=None if turn.spoken else speaker.id)
    await broadcast({"type": "ai_typing", "value": True})
    try:
        reply = await generate_session_ai_reply(
            turn.runtime, turn.catalog, session_id=session_id, session_title=turn.title,
            speaker_child=speaker, participants=turn.participants, message_text=turn.text,
        )
        if manager.session_generation(session_id) != turn.generation:
            return
        reply_id = uuid4().hex
        await broadcast({
            "type": "message", "from": {"id": 0, "name": "Wusool AI", "isAI": True},
            "id": reply_id, "text": reply, "audioUrl": None,
        })
        url = None
        try:
            audio = await voice_service.synthesize(reply, "en")
        except ApiError:
            pass  # Caption is already visible; clients can use local speech.
        else:
            if manager.session_generation(session_id) == turn.generation:
                room.save_clip(reply_id, audio)
                url = f"/sessions/{session_id}/audio/{reply_id}"
        await broadcast({"type": "ai_audio", "id": reply_id, "text": reply, "audioUrl": url})
    except Exception as exc:
        logger.warning("Tutor turn failed in room %s (%s)", session_id, type(exc).__name__)
        await broadcast({"type": "error", "code": "ai_unavailable"})
    finally:
        await broadcast({"type": "ai_typing", "value": False})
