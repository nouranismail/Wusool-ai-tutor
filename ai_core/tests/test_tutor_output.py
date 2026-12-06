import json

import httpx
import pytest

from ai_core.engines.tutor_engine import TutorEngine
from ai_core.schemas.common import StudentContext
from ai_core.schemas.tutor import TutorRequest
from ai_core.schemas.tutor import TutorResponse
from ai_core.services.llm_service import OllamaService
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


@pytest.mark.asyncio
async def test_ollama_receives_prior_turns_in_order_before_latest_question(monkeypatch):
    requests = []

    def respond(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": json.dumps({
            "message": "You chose Pebble.", "intent": "explain",
            "ask_question": False, "next_step": "continue",
        })}})

    client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **_: client)
    engine = TutorEngine(OllamaService(model="qwen3:1.7b", context_tokens=8192))
    history = [
        {"role": "user", "content": "My robot is named Pebble."},
        {"role": "assistant", "content": "That is a fun name."},
    ]
    await engine.respond(TutorRequest(
        student=StudentContext(grade=4, language="en"),
        subject="ict",
        lesson_title="Robots",
        student_message="What did I name it?",
        conversation_history=history,
        textbook_context="Robots can be programmed to perform tasks.",
    ))
    request = requests[0]
    assert request["model"] == "qwen3:1.7b"
    assert request["options"]["num_ctx"] == 8192
    assert "Robots can be programmed" in request["messages"][0]["content"]
    assert request["messages"][1:] == history + [{"role": "user", "content": "What did I name it?"}]
