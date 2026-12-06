from ai_core.schemas.tutor import TutorResponse
from ai_core.services.response_parser import validate_response


def test_tutor_keeps_followup_when_ollama_returns_question_instead_of_boolean():
    result = validate_response(TutorResponse, {
        "message": "A server sends the page to your device.",
        "intent": "explain",
        "ask_question": "What does the server send?",
        "next_step": "check_understanding",
    })

    assert result.ask_question is True
    assert result.message.endswith("What does the server send?")
