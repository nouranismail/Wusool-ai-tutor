from ai_core.schemas.group import GroupModerationRequest, GroupModerationResponse
from ai_core.prompts.group import group_prompt
from ai_core.services.context_builder import (
    build_system,
    curriculum_block,
    resolve_curriculum_context,
)
from ai_core.services.rag_service import RAGRetriever
from ai_core.services.response_parser import generate_response


class GroupEngine:
    def __init__(self, llm, rag: RAGRetriever | None = None):
        self.llm = llm
        self.rag = rag

    async def moderate(self, request: GroupModerationRequest) -> GroupModerationResponse:
        # Peer invitation is restricted by backend-provided opt-in and demonstrated knowledge.
        eligible = [
            p for p in request.participants
            if p.participant_id != request.latest_speaker_id
            and p.opted_in_to_explain and p.demonstrated_topic_strength
        ]
        lang = request.language
        context_text, sources = await resolve_curriculum_context(
            rag=self.rag,
            provided_context=request.textbook_context,
            use_rag=request.use_rag,
            query=f"{request.lesson_title} {request.current_question}",
            subject=request.subject,
            grade=request.grade,
            language=lang,
            lesson_title=request.lesson_title,
            top_k=request.rag_top_k,
        )
        prompt = (
            f"{curriculum_block(request.subject, request.lesson_title, context_text)}\n"
            f"PARTICIPANTS: {[p.model_dump() for p in request.participants]}\n"
            f"ELIGIBLE PEER IDS: {[p.participant_id for p in eligible]}\n"
            f"CURRENT QUESTION: {request.current_question}\n"
            f"LATEST SPEAKER: {request.latest_speaker_id}\n"
            f"LATEST ANSWER: {request.latest_student_answer}\n"
            f"HISTORY: {request.conversation_history}\n"
            f"Write moderator_message in {'Arabic' if lang == 'ar' else 'English'}, as a direct reply to the students. "
            "In an English conversation, respond briefly to what they said and ask a simple follow-up. "
            "Return JSON with moderator_message, "
            "action ('acknowledge' | 'invite_peer' | 'explain' | 'ask_followup' | 'redirect' | 'end_turn'), "
            "invited_participant_id, reason. "
            "Only invite an ID from ELIGIBLE PEER IDS. If none are eligible, do not invite anyone."
        )
        result = await generate_response(self.llm, GroupModerationResponse, build_system(lang, group_prompt(lang)), prompt)
        if result.invited_participant_id and result.invited_participant_id not in {
            p.participant_id for p in eligible
        }:
            result.invited_participant_id = None
            result.action = "explain"
            result.reason = "Invitation rejected because the peer was not eligible."
        if sources:
            result.retrieved_sources = sources
        return result
