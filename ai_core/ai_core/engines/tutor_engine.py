from ai_core.schemas.tutor import TutorRequest, TutorResponse
from ai_core.prompts.tutor import tutor_prompt
from ai_core.services.context_builder import (
    build_system,
    curriculum_block,
    resolve_curriculum_context,
)
from ai_core.services.rag_service import RAGRetriever
from ai_core.services.response_parser import validate_response


class TutorEngine:
    def __init__(self, llm, rag: RAGRetriever | None = None):
        self.llm = llm
        self.rag = rag

    async def respond(self, request: TutorRequest) -> TutorResponse:
        lang = request.student.language
        context_text, sources = await resolve_curriculum_context(
            rag=self.rag,
            provided_context=request.textbook_context,
            use_rag=request.use_rag,
            query=f"{request.lesson_title} {request.student_message}",
            subject=request.subject,
            grade=request.student.grade,
            language=lang,
            lesson_title=request.lesson_title,
            top_k=request.rag_top_k,
        )
        prompt = (
            f"{curriculum_block(request.subject, request.lesson_title, context_text)}\n"
            f"GRADE: {request.student.grade}\n"
            f"STUDENT MESSAGE: {request.student_message}\n"
            f"CONVERSATION HISTORY: {request.conversation_history}\n"
            "Return JSON with message, intent, ask_question, next_step."
        )
        raw = await self.llm.generate_json(build_system(lang, tutor_prompt(lang)), prompt)
        result = validate_response(TutorResponse, raw)
        if sources:
            result.retrieved_sources = sources
        return result
