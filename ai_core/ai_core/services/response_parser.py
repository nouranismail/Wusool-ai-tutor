from typing import Any
from pydantic import BaseModel, ValidationError
from ai_core.services.llm_service import LLMError


_QUESTION_TYPE_ALIASES = {
    "multiple_choice": "multiple_choice",
    "mcq": "multiple_choice",
    "choice": "multiple_choice",
    "اختيار من متعدد": "multiple_choice",
    "short_answer": "short_answer",
    "short": "short_answer",
    "open": "short_answer",
    "إجابة قصيرة": "short_answer",
    "اجابة قصيرة": "short_answer",
    "true_false": "true_false",
    "boolean": "true_false",
    "صح أو خطأ": "true_false",
    "صح او خطا": "true_false",
    "صواب وخطأ": "true_false",
}

_GROUP_ACTION_ALIASES = {
    "acknowledge": "acknowledge",
    "invite_peer": "invite_peer",
    "invite": "invite_peer",
    "explain": "explain",
    "ask_followup": "ask_followup",
    "followup": "ask_followup",
    "redirect": "redirect",
    "end_turn": "end_turn",
    "end": "end_turn",
}

_EVAL_ACTIONS = {"continue", "retry", "clarify", "review_lesson"}
_UNDERSTANDING_LEVELS = {"excellent", "good", "partial", "needs_support", "unclear"}


def _normalize_payload(schema_name: str, payload: dict[str, Any]) -> dict[str, Any]:
    data = dict(payload)

    if schema_name == "QuizResponse" and isinstance(data.get("questions"), list):
        normalized_questions = []
        for idx, q in enumerate(data["questions"], start=1):
            if not isinstance(q, dict):
                normalized_questions.append(q)
                continue
            item = dict(q)
            if "question_id" in item and not isinstance(item["question_id"], str):
                item["question_id"] = str(item["question_id"])
            elif not item.get("question_id"):
                item["question_id"] = f"q{idx}"
            raw_type = str(item.get("question_type", "")).strip().lower()
            if raw_type in _QUESTION_TYPE_ALIASES:
                item["question_type"] = _QUESTION_TYPE_ALIASES[raw_type]
            normalized_questions.append(item)
        data["questions"] = normalized_questions

    elif schema_name == "EvaluationResponse":
        raw_action = str(data.get("recommended_action", "")).strip().lower()
        if raw_action not in _EVAL_ACTIONS:
            if data.get("needs_clarification"):
                data["recommended_action"] = "clarify"
            elif data.get("is_correct"):
                data["recommended_action"] = "continue"
            else:
                data["recommended_action"] = "retry"
        raw_level = str(data.get("understanding_level", "")).strip().lower()
        if raw_level not in _UNDERSTANDING_LEVELS:
            data["understanding_level"] = "excellent" if data.get("is_correct") else "needs_support"

    elif schema_name == "GroupModerationResponse":
        raw_action = str(data.get("action", "")).strip().lower()
        if raw_action in _GROUP_ACTION_ALIASES:
            data["action"] = _GROUP_ACTION_ALIASES[raw_action]

    return data


def validate_response(schema: type[BaseModel], payload: dict):
    try:
        normalized = _normalize_payload(schema.__name__, payload)
        return schema.model_validate(normalized)
    except ValidationError as exc:
        raise LLMError(f"Model response did not match {schema.__name__}: {exc}") from exc
