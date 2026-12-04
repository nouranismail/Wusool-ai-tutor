"""
AI Chat service backed by `ai_core.engines.tutor_engine.TutorEngine`
and PostgreSQL conversation history.
"""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from ai_core.schemas.rag import RetrievedChunk
from ai_core.schemas.tutor import TutorRequest
from backend.app.core.config import settings
from backend.app.db.models.child import Child
from backend.app.db.models.conversation import Conversation, Message
from backend.app.schemas.chat import ChatSource, SendMessageResponse
from backend.app.services.ai_runtime import (
    AIRuntime,
    build_student_context,
    resolve_lesson_context,
    to_ai_subject,
)
from backend.app.services.curriculum_catalog import CurriculumCatalog


class ConversationNotFoundError(LookupError):
    """Raised when a conversation does not exist or belongs to another child."""


def _map_sources(chunks: list[RetrievedChunk]) -> list[ChatSource]:
    mapped: list[ChatSource] = []
    for chunk in chunks:
        parts = [chunk.lesson_title or chunk.unit_title or chunk.book_id]
        if chunk.printed_page_number:
            parts.append(f"p.{chunk.printed_page_number}")
        title = " — ".join(parts)
        snippet = chunk.content[:220].strip()
        if len(chunk.content) > 220:
            snippet += "..."
        mapped.append(ChatSource(title=title, snippet=snippet))
    return mapped


async def send_chat_message(
    runtime: AIRuntime,
    catalog: CurriculumCatalog,
    db: Session,
    child: Child,
    *,
    message: str,
    lesson_id: str,
    lang: str,
    conversation_id: str | None,
) -> SendMessageResponse:
    if conversation_id:
        conv = (
            db.query(Conversation)
            .filter(Conversation.id == conversation_id, Conversation.child_id == child.id)
            .first()
        )
        if not conv:
            raise ConversationNotFoundError("Conversation not found")
        conv_id = conv.id
    else:
        conv_id = uuid.uuid4().hex[:12]
        conv = Conversation(id=conv_id, child_id=child.id, lesson_id=lesson_id)
        db.add(conv)
        db.flush()

    prior_rows = (
        db.query(Message)
        .filter(Message.conversation_id == conv_id)
        .order_by(Message.id)
        .all()
    )
    history = [
        {"role": "user" if row.from_role == "user" else "assistant", "content": row.text}
        for row in prior_rows[-10:]
    ]

    student = build_student_context(child, lang)
    catalog_lesson = catalog.resolve(lesson_id, grade=child.grade)
    subject = catalog_lesson.subject if catalog_lesson else settings.supported_subjects[0]
    lesson_title = catalog_lesson.lesson_title if catalog_lesson else lesson_id

    context_text, pre_sources = await resolve_lesson_context(
        runtime=runtime,
        catalog_lesson=catalog_lesson,
        query=f"{lesson_title} {message}",
        subject=subject,
        grade=child.grade,
        lesson_title=lesson_title,
    )

    tutor_resp = await runtime.tutor_engine.respond(
        TutorRequest(
            student=student,
            subject=to_ai_subject(subject),  # type: ignore[arg-type]
            lesson_title=lesson_title,
            textbook_context=context_text,
            use_rag=context_text is None,
            rag_top_k=settings.rag_top_k,
            student_message=message,
            conversation_history=history,
        )
    )

    db.add(Message(conversation_id=conv_id, from_role="user", text=message))
    db.add(Message(conversation_id=conv_id, from_role="ai", text=tutor_resp.message))
    db.commit()

    chunks = tutor_resp.retrieved_sources or pre_sources
    sources = _map_sources(chunks) if chunks else None

    return SendMessageResponse(
        reply=tutor_resp.message,
        conversationId=conv_id,
        sources=sources,
    )


def get_conversation_history(
    db: Session,
    child: Child,
    *,
    conversation_id: str | None = None,
    lesson_id: str | None = None,
) -> list[dict[str, str]]:
    if conversation_id:
        conv = (
            db.query(Conversation)
            .filter(Conversation.id == conversation_id, Conversation.child_id == child.id)
            .first()
        )
        if not conv:
            raise ConversationNotFoundError("Conversation not found")
    elif lesson_id:
        conv = (
            db.query(Conversation)
            .filter(Conversation.child_id == child.id, Conversation.lesson_id == lesson_id)
            .order_by(Conversation.created_at.desc(), Conversation.id.desc())
            .first()
        )
        if not conv:
            return []
    else:
        raise ValueError("Provide lessonId or conversationId")

    messages = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id)
        .order_by(Message.id)
        .all()
    )
    return [{"from": m.from_role, "text": m.text} for m in messages]
