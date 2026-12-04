"""
Integration tests for the backend + AI Core + textbook corpus pipeline.

Uses:
  - In-memory SQLite database (no external PostgreSQL required for tests)
  - Real `CurriculumCatalog` and `ai_core` `LocalJsonRAGService` over the
    validated textbooks in `data_pipeline/database/textbooks`
  - Real `ai_core` engines (`LessonEngine`, `AssessmentEngine`, `TutorEngine`,
    `GroupEngine`, `FeedbackEngine`) backed by a deterministic `FakeLLM`

Run with:
    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import asyncio
import unittest
import warnings

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

warnings.filterwarnings("ignore", category=DeprecationWarning, module="starlette")

from starlette.testclient import TestClient  # noqa: E402

from backend.app.core.dependencies import get_db  # noqa: E402
from backend.app.db.base import Base  # noqa: E402
from backend.app.db import models as _db_models  # noqa: E402, F401
from backend.app.db.models.child import Child  # noqa: E402
from backend.app.services.ai_runtime import AIRuntime, LLMError, get_ai_runtime  # noqa: E402
from backend.app.services.curriculum_catalog import get_curriculum_catalog  # noqa: E402
from backend.app.services.session_ai_service import generate_session_ai_reply  # noqa: E402
from backend.main import app  # noqa: E402


class SmartFakeLLM:
    """Deterministic LLM double returning valid AI Core JSON payloads per prompt type."""

    def __init__(self, fail_next: bool = False) -> None:
        self.fail_next = fail_next
        self.calls: list[dict] = []

    async def generate_json(self, system: str, prompt: str) -> dict:
        self.calls.append({"system": system, "prompt": prompt})
        if self.fail_next:
            self.fail_next = False
            raise LLMError("Simulated Ollama offline failure")

        if "NUMBER OF QUESTIONS:" in prompt:
            # Extract requested number of questions
            count = 3
            for line in prompt.splitlines():
                if line.startswith("NUMBER OF QUESTIONS:"):
                    count = int(line.split(":", 1)[1].strip())
                    break
            return {
                "title": "Lesson Quiz",
                "instructions": "Choose the correct answer.",
                "questions": [
                    {
                        "question_id": f"q{i+1}",
                        "question": f"Sample curriculum question {i+1}?",
                        "question_type": "multiple_choice",
                        "choices": ["Option A", "Option B", "Option C"],
                        "expected_answer": "Option A",
                        "explanation": "Option A matches the textbook passage.",
                        "points": 1,
                    }
                    for i in range(count)
                ],
            }

        if "STUDENT ANSWER:" in prompt:
            student_ans = ""
            for line in prompt.splitlines():
                if line.startswith("STUDENT ANSWER:"):
                    student_ans = line.split(":", 1)[1].strip()
                    break
            is_right = student_ans == "Option A"
            return {
                "is_correct": is_right,
                "score": 1.0 if is_right else 0.0,
                "understanding_level": "excellent" if is_right else "needs_support",
                "identified_mistake": None if is_right else "Selected wrong choice.",
                "explanation": "Option A is supported by the textbook." if is_right else "Review the lesson.",
                "hint": None if is_right else "Try Option A next time.",
                "recommended_action": "continue" if is_right else "retry",
                "needs_clarification": False,
            }

        if "Return JSON with title, introduction, explanation" in prompt:
            return {
                "title": "Healthy Habits",
                "introduction": "Let's learn about healthy habits from your book.",
                "explanation": "Washing hands and eating good food keep us healthy. Exercise every day!",
                "example": "Sarah does exercises in the garden every morning.",
                "check_question": "Where does Sarah exercise?",
                "expected_concept": "Healthy daily routine",
            }

        if "ELIGIBLE PEER IDS:" in prompt:
            return {
                "moderator_message": "Great English sentence! Let's practice one more together.",
                "action": "acknowledge",
                "invited_participant_id": None,
                "reason": "Student answered well.",
            }

        if "STUDENT MESSAGE:" in prompt:
            return {
                "message": "Based on the textbook, healthy habits include eating vegetables.",
                "intent": "answer",
                "ask_question": True,
                "next_step": "Ask the student for an example.",
            }

        raise AssertionError(f"Unexpected prompt in FakeLLM: {prompt[:120]}")


class TestAIIntegration(unittest.TestCase):
    """End-to-end tests covering auth grades, study flow, chat, and group AI."""

    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.TestingSessionLocal = sessionmaker(
            autocommit=False, autoflush=False, bind=self.engine
        )

        self.fake_llm = SmartFakeLLM()
        self.runtime = AIRuntime.from_settings(llm=self.fake_llm)

        def _override_get_db():
            db = self.TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = _override_get_db
        app.dependency_overrides[get_ai_runtime] = lambda: self.runtime

        self.client = TestClient(app, raise_server_exceptions=True)

        # Register a Grade 4 child with dyslexia + readAloud accessibility settings
        reg = self.client.post(
            "/api/auth/register",
            json={
                "parent": {
                    "name": "Ahmed",
                    "email": "ahmed@example.com",
                    "password": "password123",
                },
                "child": {
                    "name": "Layan",
                    "username": "layan_g4",
                    "grade": 4,
                    "lang": "ar",
                    "accessibility": {
                        "dyslexiaFont": True,
                        "highContrast": False,
                        "readAloud": True,
                    },
                },
            },
        )
        self.assertEqual(reg.status_code, 201, reg.text)
        self.child_token = reg.json()["childToken"]
        self.headers = {"Authorization": f"Bearer {self.child_token}"}

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=self.engine)
        self.engine.dispose()

    def test_grade_3_rejected_and_grade_5_accepted(self) -> None:
        bad = self.client.post(
            "/api/auth/register",
            json={
                "parent": {"name": "P3", "email": "p3@example.com", "password": "password123"},
                "child": {"name": "Kid3", "username": "kid_g3", "grade": 3},
            },
        )
        self.assertEqual(bad.status_code, 400)

        good5 = self.client.post(
            "/api/auth/register",
            json={
                "parent": {"name": "P5", "email": "p5@example.com", "password": "password123"},
                "child": {"name": "Kid5", "username": "kid_g5", "grade": 5},
            },
        )
        self.assertEqual(good5.status_code, 201)

    def test_study_lesson_match_across_english_ict_science(self) -> None:
        # English Grade 4 (Arabic UI)
        r_en = self.client.post(
            "/api/study/lesson",
            headers=self.headers,
            json={"subject": "english", "query": "five senses", "lang": "ar"},
        )
        self.assertEqual(r_en.status_code, 200)
        self.assertTrue(r_en.json()["found"])
        self.assertEqual(r_en.json()["lesson"]["id"], "English_Prim4_TR1:U1:L1")

        # ICT Grade 4
        r_ict = self.client.post(
            "/api/study/lesson",
            headers=self.headers,
            json={"subject": "ict", "query": "لوحة المفاتيح", "lang": "ar"},
        )
        self.assertEqual(r_ict.status_code, 200)
        self.assertTrue(r_ict.json()["found"])

        # Science Grade 4
        r_sci = self.client.post(
            "/api/study/lesson",
            headers=self.headers,
            json={"subject": "science", "query": "شدة الصوت", "lang": "ar"},
        )
        self.assertEqual(r_sci.status_code, 200)
        self.assertTrue(r_sci.json()["found"])

        # No match returns suggestions
        r_miss = self.client.post(
            "/api/study/lesson",
            headers=self.headers,
            json={"subject": "science", "query": "zzzznothing", "lang": "ar"},
        )
        self.assertEqual(r_miss.status_code, 200)
        self.assertFalse(r_miss.json()["found"])
        self.assertTrue(len(r_miss.json()["suggestions"]) >= 1)

    def test_unsupported_subject_returns_400(self) -> None:
        resp = self.client.post(
            "/api/study/lesson",
            headers=self.headers,
            json={"subject": "history", "query": "pyramids", "lang": "ar"},
        )
        self.assertEqual(resp.status_code, 400)

    def test_study_explain_uses_lesson_engine_and_real_context(self) -> None:
        resp = self.client.post(
            "/api/study/explain",
            headers=self.headers,
            json={"lessonId": "English_Prim4_TR1:U1:L2", "subject": "english", "lang": "ar"},
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        data = resp.json()
        self.assertEqual(data["title"], "Healthy Habits")
        self.assertGreaterEqual(len(data["sections"]), 3)
        # Verify textbook context was actually passed to the LLM prompt
        self.assertIn("Healthy Habits", self.fake_llm.calls[-1]["prompt"])

    def test_study_exercises_and_check_answer_flow(self) -> None:
        gen = self.client.post(
            "/api/study/exercises",
            headers=self.headers,
            json={
                "lessonId": "English_Prim4_TR1:U1:L2",
                "subject": "english",
                "lang": "en",
                "count": 2,
            },
        )
        self.assertEqual(gen.status_code, 200, gen.text)
        questions = gen.json()["questions"]
        self.assertEqual(len(questions), 2)
        for q in questions:
            self.assertNotIn("expected_answer", q)
            self.assertNotIn("correctId", q)
            self.assertEqual([o["id"] for o in q["options"]], ["a", "b", "c"])

        qid = questions[0]["questionId"]

        # Correct answer
        right = self.client.post(
            f"/api/exercises/{qid}/check",
            headers=self.headers,
            json={"answerId": "a"},
        )
        self.assertEqual(right.status_code, 200)
        self.assertTrue(right.json()["correct"])
        self.assertTrue(len(right.json()["feedback"]) > 0)

        # Wrong answer
        wrong = self.client.post(
            f"/api/exercises/{qid}/check",
            headers=self.headers,
            json={"answerId": "b"},
        )
        self.assertEqual(wrong.status_code, 200)
        self.assertFalse(wrong.json()["correct"])

        # Invalid option ID -> 400
        bad_opt = self.client.post(
            f"/api/exercises/{qid}/check",
            headers=self.headers,
            json={"answerId": "z"},
        )
        self.assertEqual(bad_opt.status_code, 400)

        # Unknown question -> 404
        missing_q = self.client.post(
            "/api/exercises/q_doesnotexist/check",
            headers=self.headers,
            json={"answerId": "a"},
        )
        self.assertEqual(missing_q.status_code, 404)

    def test_get_lesson_content_generates_and_caches_exercises(self) -> None:
        resp = self.client.get(
            "/api/lessons/English_Prim4_TR1:U1:L2?lang=en",
            headers=self.headers,
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertEqual(body["id"], "English_Prim4_TR1:U1:L2")
        self.assertTrue(len(body["sentences"]) >= 1)
        self.assertEqual(len(body["exercises"]), 3)

        # Verify the returned exercise is immediately checkable
        qid = body["exercises"][0]["questionId"]
        chk = self.client.post(
            f"/api/exercises/{qid}/check",
            headers=self.headers,
            json={"answerId": "a"},
        )
        self.assertEqual(chk.status_code, 200)
        self.assertTrue(chk.json()["correct"])

        # Unknown lesson -> 404
        not_found = self.client.get("/api/lessons/nonexistent-lesson", headers=self.headers)
        self.assertEqual(not_found.status_code, 404)

    def test_chat_messages_and_history_with_rag_sources(self) -> None:
        r1 = self.client.post(
            "/api/chat/messages",
            headers=self.headers,
            json={
                "message": "What are healthy habits?",
                "lessonId": "English_Prim4_TR1:U1:L2",
                "lang": "en",
            },
        )
        self.assertEqual(r1.status_code, 200, r1.text)
        data = r1.json()
        self.assertIn("conversationId", data)
        self.assertTrue(len(data["reply"]) > 0)
        self.assertIsNotNone(data["sources"])
        self.assertGreaterEqual(len(data["sources"]), 1)

        conv_id = data["conversationId"]
        hist = self.client.get(
            f"/api/chat/history?conversationId={conv_id}",
            headers=self.headers,
        )
        self.assertEqual(hist.status_code, 200)
        self.assertEqual(len(hist.json()), 2)
        self.assertEqual(hist.json()[0]["from"], "user")
        self.assertEqual(hist.json()[1]["from"], "ai")

    def test_llm_error_reports_service_unavailable(self) -> None:
        self.fake_llm.fail_next = True
        resp = self.client.post(
            "/api/study/explain",
            headers=self.headers,
            json={"lessonId": "English_Prim4_TR1:U1:L2", "subject": "english", "lang": "ar"},
        )
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.json()["code"], "ai_unavailable")
        self.assertNotIn("Ollama", resp.json()["detail"])

    def test_session_ai_solo_and_group_modes(self) -> None:
        catalog = get_curriculum_catalog()
        child1 = Child(
            id=1, parent_id=1, name="Layan", username="layan_g4",
            grade=4, lang="ar", dyslexia_font=False, high_contrast=False, read_aloud=False,
        )

        # Solo mode -> TutorEngine
        solo_reply = asyncio.run(
            generate_session_ai_reply(
                self.runtime,
                catalog,
                session_id="space",
                session_title="Healthy Habits",
                speaker_child=child1,
                participants=[(1, "Layan")],
                message_text="I brush my teeth every morning.",
            )
        )
        self.assertIn("healthy habits", solo_reply.lower())

        # Group mode (2 human children) -> GroupEngine
        group_reply = asyncio.run(
            generate_session_ai_reply(
                self.runtime,
                catalog,
                session_id="space",
                session_title="Healthy Habits",
                speaker_child=child1,
                participants=[(1, "Layan"), (2, "Sara")],
                message_text="I eat fruit for breakfast.",
            )
        )
        self.assertIn("Great English sentence", group_reply)


if __name__ == "__main__":
    unittest.main(verbosity=2)
