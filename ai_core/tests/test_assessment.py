import pytest
from ai_core.engines.assessment_engine import AssessmentEngine
from ai_core.schemas.assessment import EvaluateAnswerRequest
from ai_core.schemas.common import StudentContext
from tests.fakes import FakeLLM


@pytest.mark.asyncio
async def test_low_speech_confidence_requests_clarification():
    engine = AssessmentEngine(FakeLLM({}))
    request = EvaluateAnswerRequest(
        student=StudentContext(grade=4, language="en"),
        subject="mathematics", lesson_title="Addition",
        question="What is 2 + 2?", expected_answer="4", student_answer="9",
        textbook_context="Addition combines two or more quantities.",
        speech_confidence=0.3,
    )
    result = await engine.evaluate(request)
    assert result.needs_clarification is True
    assert result.recommended_action == "clarify"


@pytest.mark.asyncio
async def test_numeric_math_answer_checked_deterministically():
    engine = AssessmentEngine(FakeLLM({}))
    request = EvaluateAnswerRequest(
        student=StudentContext(grade=4, language="en"),
        subject="mathematics", lesson_title="Addition",
        question="What is 2 + 2?", expected_answer="4", student_answer="4",
        textbook_context="Addition combines two or more quantities.",
    )
    result = await engine.evaluate(request)
    assert result.is_correct is True
    assert result.score == 1
