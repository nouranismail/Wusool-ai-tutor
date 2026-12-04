"""
AI Tutor / Group Moderation service for live English practice WebSocket rooms.

Enforces product rules:
  - Rule 14: the AI Tutor in English sessions ALWAYS responds in English.
  - Rule 15: a sender's own message is NOT echoed back to them.
"""
from __future__ import annotations

from collections import deque
import logging

from ai_core.schemas.group import GroupModerationRequest, Participant
from ai_core.schemas.tutor import TutorRequest
from backend.app.core.config import settings
from backend.app.core.websocket_manager import ConnectionManager
from backend.app.db.models.child import Child
from backend.app.services.ai_runtime import (
    AIRuntime,
    LLMError,
    RAGError,
    build_student_context,
    resolve_lesson_context,
)
from backend.app.services.curriculum_catalog import CurriculumCatalog

logger = logging.getLogger("wusool.session_ai")

_ROOM_HISTORY: dict[str, deque[dict[str, str]]] = {}
_MAX_TURNS = 12


def append_room_turn(session_id: str, speaker: str, text: str) -> list[dict[str, str]]:
    history = _ROOM_HISTORY.setdefault(session_id, deque(maxlen=_MAX_TURNS))
    history.append({"speaker": speaker, "text": text})
    return list(history)


def clear_room_history(session_id: str) -> None:
    _ROOM_HISTORY.pop(session_id, None)


async def generate_session_ai_reply(
    runtime: AIRuntime,
    catalog: CurriculumCatalog,
    *,
    session_id: str,
    session_title: str,
    speaker_child: Child,
    participants: list[tuple[int, str]],
    message_text: str,
) -> str:
    """
    Generate an English-only AI reply for a live English practice session.
    Uses `GroupEngine` when >= 2 human children are in the room, or `TutorEngine`
    for solo practice (`GroupModerationRequest` requires at least 2 participants).
    """
    history = append_room_turn(session_id, speaker_child.name, message_text)
    catalog_lesson = catalog.resolve(
        session_title, subject="english", grade=speaker_child.grade
    )
    lesson_title = catalog_lesson.lesson_title if catalog_lesson else session_title

    context_text, _sources = await resolve_lesson_context(
        runtime=runtime,
        catalog_lesson=catalog_lesson,
        query=f"{lesson_title} {message_text}",
        subject="english",
        grade=speaker_child.grade,
        lesson_title=lesson_title,
    )

    try:
        if len(participants) >= 2:
            group_participants = [
                Participant(
                    participant_id=str(pid),
                    display_name=pname,
                    opted_in_to_explain=True,
                    demonstrated_topic_strength=(pid != speaker_child.id),
                )
                for pid, pname in participants
            ]
            grade = speaker_child.grade if speaker_child.grade in (4, 5) else None
            mod_resp = await runtime.group_engine.moderate(
                GroupModerationRequest(
                    subject="english",
                    grade=grade,  # type: ignore[arg-type]
                    lesson_title=lesson_title,
                    textbook_context=context_text,
                    use_rag=context_text is None,
                    rag_top_k=settings.rag_top_k,
                    participants=group_participants,
                    current_question=f"Practice topic: {lesson_title}",
                    latest_speaker_id=str(speaker_child.id),
                    latest_student_answer=message_text,
                    language="en",
                    conversation_history=history,
                )
            )
            reply = mod_resp.moderator_message
        else:
            student = build_student_context(speaker_child, "en")
            tutor_history = [
                {
                    "role": "assistant" if item["speaker"] == "Wusool AI" else "user",
                    "content": item["text"],
                }
                for item in history
            ]
            tutor_resp = await runtime.tutor_engine.respond(
                TutorRequest(
                    student=student,
                    subject="english",
                    lesson_title=lesson_title,
                    textbook_context=context_text,
                    use_rag=context_text is None,
                    rag_top_k=settings.rag_top_k,
                    student_message=message_text,
                    conversation_history=tutor_history,
                )
            )
            reply = tutor_resp.message

        append_room_turn(session_id, "Wusool AI", reply)
        return reply

    except (LLMError, RAGError, ValueError) as exc:
        logger.warning("Session AI generation failed for room %s: %s", session_id, exc)
        return "Let's keep practicing in English! Could you try saying another sentence?"


async def broadcast_session_turn(
    ws_manager: ConnectionManager,
    runtime: AIRuntime,
    catalog: CurriculumCatalog,
    *,
    session_id: str,
    session_title: str,
    speaker_child: Child,
    participants: list[tuple[int, str]],
    text: str,
) -> None:
    """Broadcast a human turn (excluding sender) followed by the AI Tutor's English reply."""
    await ws_manager.broadcast_to_session(
        session_id,
        {
            "type": "message",
            "from": {"id": speaker_child.id, "name": speaker_child.name, "isAI": False},
            "text": text,
            "audioUrl": None,
        },
        exclude_child_id=speaker_child.id,
    )

    await ws_manager.broadcast_to_session(session_id, {"type": "ai_typing", "value": True})
    ai_reply = await generate_session_ai_reply(
        runtime,
        catalog,
        session_id=session_id,
        session_title=session_title,
        speaker_child=speaker_child,
        participants=participants,
        message_text=text,
    )
    await ws_manager.broadcast_to_session(
        session_id,
        {
            "type": "message",
            "from": {"id": 0, "name": "Wusool AI", "isAI": True},
            "text": ai_reply,
            "audioUrl": None,
        },
    )
    await ws_manager.broadcast_to_session(session_id, {"type": "ai_typing", "value": False})
