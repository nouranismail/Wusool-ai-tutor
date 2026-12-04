"""Run with WUSOOL_TEST_POSTGRES=1 against PostgreSQL using an isolated schema."""
import os
import unittest
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from backend.app.core.dependencies import get_db
from backend.app.db.base import Base
from backend.app.db.models.lesson import Lesson, Question
from backend.app.db.session import engine
from backend.app.db.upgrade_study_schema import upgrade_study_schema
from backend.app.services.ai_runtime import AIRuntime, get_ai_runtime
from backend.main import app


@unittest.skipUnless(os.getenv("WUSOOL_TEST_POSTGRES") == "1", "Requires PostgreSQL")
class TestPostgresStudyUpgrade(unittest.TestCase):
    def setUp(self):
        self.assertEqual(engine.dialect.name, "postgresql")
        schema = f"wusool_study_test_{uuid4().hex}"
        with engine.begin() as conn:
            conn.execute(CreateSchema(schema))
        self.addCleanup(self.drop_schema, schema)
        self.engine = create_engine(engine.url, connect_args={"options": f"-c search_path={schema}"})
        self.addCleanup(self.engine.dispose)

        with self.engine.begin() as conn:
            conn.exec_driver_sql("""CREATE TABLE lessons (
                id VARCHAR(100) PRIMARY KEY, title VARCHAR(255) NOT NULL,
                subject VARCHAR(50) NOT NULL, grade INTEGER NOT NULL)""")
            conn.exec_driver_sql("""CREATE TABLE questions (
                id VARCHAR(50) PRIMARY KEY, lesson_id VARCHAR(100) NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
                text TEXT NOT NULL, correct_option_id VARCHAR(10) NOT NULL)""")
            conn.exec_driver_sql("""CREATE TABLE question_options (
                id VARCHAR(10), question_id VARCHAR(50) REFERENCES questions(id) ON DELETE CASCADE,
                label TEXT NOT NULL, PRIMARY KEY (id, question_id))""")
            conn.exec_driver_sql("INSERT INTO lessons VALUES ('old-lesson', 'Legacy lesson', 'ict', 4)")
            conn.exec_driver_sql("INSERT INTO questions VALUES ('old-question', 'old-lesson', 'Which is correct?', 'a')")
            conn.exec_driver_sql("INSERT INTO question_options VALUES ('a', 'old-question', 'Existing answer')")
        Base.metadata.create_all(self.engine)

    @staticmethod
    def drop_schema(schema):
        with engine.begin() as conn:
            conn.execute(DropSchema(schema, cascade=True))

    def test_upgraded_exercises_preserve_answers_and_accept_new_short_answers(self):
        self.assertTrue(upgrade_study_schema(self.engine))
        self.assertFalse(upgrade_study_schema(self.engine))
        with Session(self.engine) as db:
            lesson = db.get(Lesson, "old-lesson")
            question = db.get(Question, "old-question")
            self.assertEqual((lesson.title, question.lesson_title, question.expected_answer),
                             ("Legacy lesson", "Legacy lesson", "Existing answer"))

        class ShortAnswerLLM:
            async def generate_json(self, system, prompt):
                if "NUMBER OF QUESTIONS:" in prompt:
                    return {"title": "Review", "instructions": "Write an answer.", "questions": [{
                        "question_id": "q1", "question": "What tool finds information on the internet?",
                        "question_type": "short_answer", "expected_answer": "Search engine",
                        "explanation": "It finds information online.",
                    }]}
                self_answer = "STUDENT ANSWER: Search engine\n" in prompt
                return {"is_correct": self_answer, "score": float(self_answer),
                        "understanding_level": "good", "explanation": "It finds information online.",
                        "recommended_action": "continue"}

        def db_dependency():
            with Session(self.engine) as db:
                yield db

        runtime = AIRuntime.from_settings(llm=ShortAnswerLLM())
        app.dependency_overrides[get_db] = db_dependency
        app.dependency_overrides[get_ai_runtime] = lambda: runtime
        self.addCleanup(app.dependency_overrides.pop, get_db)
        self.addCleanup(app.dependency_overrides.pop, get_ai_runtime)
        with TestClient(app) as client:
            reg = client.post("/api/auth/register", json={
                "parentName": "Test Parent", "email": "parent@example.test", "password": "test-password",
                "childName": "Test Child", "username": "study_child", "grade": 4,
            })
            self.assertEqual(reg.status_code, 201, reg.text)
            headers = {"Authorization": f"Bearer {reg.json()['token']}"}
            legacy = client.post("/api/exercises/old-question/check", json={"answerId": "a"}, headers=headers)
            self.assertEqual(legacy.status_code, 200, legacy.text)
            self.assertTrue(legacy.json()["correct"])

            quiz = client.post("/api/study/exercises", json={
                "lessonId": "ICT_ARABIC_Prim4_TR1:U2:L5", "subject": "ict", "lang": "en", "count": 1,
            }, headers=headers)
            self.assertEqual(quiz.status_code, 200, quiz.text)
            new_question = quiz.json()["questions"][0]
            self.assertEqual(new_question["options"], [])
            result = client.post(f"/api/exercises/{new_question['id']}/check",
                                 json={"answerId": "Search engine"}, headers=headers)
            self.assertEqual(result.status_code, 200, result.text)
            self.assertTrue(result.json()["correct"])
