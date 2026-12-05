import os
import json
import uuid
import sqlite3
import hashlib
from typing import Dict, List, Optional, Any
from ai_voice.stt.speech_to_text import SpeechToTextEngine
from ai_voice.tts.text_to_speech import TextToSpeechEngine
from rag_engine.tutor_brain import WusoolTutorBrain
from rag_engine.retriever import Retriever

DB_PATH = "backend/wusool.db"
AUDIO_OUT_DIR = "backend/static/audio"


class WusoolOrchestrator:
    def __init__(self):
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        os.makedirs(AUDIO_OUT_DIR, exist_ok=True)
        self.stt = SpeechToTextEngine()
        self.tts = TextToSpeechEngine()
        self.brain = WusoolTutorBrain()
        self.retriever = Retriever()
        self.exercise_answers: Dict[str, Dict[str, Any]] = {}
        self.active_rooms: Dict[str, Dict[str, Any]] = {
            "space": {"id": "space", "title": "Space Adventure", "titleAr": "مغامرة في الفضاء", "level": "beginner", "max": 6, "time": "4:30", "participants": []},
            "animals": {"id": "animals", "title": "Favourite Animals", "titleAr": "الحيوانات المفضلة", "level": "intermediate", "max": 8, "time": "5:15", "participants": []},
            "daily": {"id": "daily", "title": "Daily Talk Challenge", "titleAr": "تحدّي المحادثة اليومية", "level": "beginner", "max": 5, "time": "6:00", "participants": []},
        }
        self._init_db()

    def _conn(self):
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._conn() as c:
            c.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    username TEXT UNIQUE NOT NULL,
                    grade INTEGER NOT NULL,
                    accessibility TEXT NOT NULL,
                    parent_name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    settings_json TEXT DEFAULT '{}'
                );
                CREATE TABLE IF NOT EXISTS children (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    parent_email TEXT NOT NULL,
                    name TEXT NOT NULL,
                    username TEXT UNIQUE NOT NULL,
                    grade INTEGER NOT NULL,
                    accessibility TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS tokens (
                    token TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS chat_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    lesson_id TEXT NOT NULL,
                    sender TEXT NOT NULL,
                    text TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS activities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    activity_id TEXT NOT NULL,
                    UNIQUE(user_id, activity_id)
                );
            """)

    def hash_pw(self, pw: str) -> str:
        return hashlib.sha256(pw.encode("utf-8")).hexdigest()

    def _parse_grade(self, grade: Optional[int]) -> Optional[int]:
        return grade if grade in (4, 5) else None

    def _normalize_subject(self, subject: Optional[str]) -> Optional[str]:
        if not subject:
            return None
        s = subject.lower()
        if "eng" in s:
            return "English"
        if "ict" in s or "comp" in s:
            return "ICT"
        if "sci" in s:
            return "Science"
        return subject

    def synthesize_to_url(self, text: str, lang: str = "ar") -> str:
        filename = f"{uuid.uuid4().hex}.mp3"
        out_path = os.path.join(AUDIO_OUT_DIR, filename)
        self.tts.synthesize(text=text, lang=lang, output_path=out_path)
        return f"http://localhost:8000/static/audio/{filename}"

    def ask_tutor(
        self,
        message: str,
        lang: str = "ar",
        lesson_id: Optional[str] = None,
        grade: Optional[int] = None,
        subject: Optional[str] = None,
        user_id: Optional[int] = None,
    ) -> str:
        clean_lesson = (lesson_id or "").replace("_", " ").strip()
        full_query = f"{clean_lesson}: {message}" if clean_lesson and clean_lesson.lower() not in message.lower() else message
        reply = self.brain.answer(
            question=full_query,
            lang=lang,
            grade=self._parse_grade(grade),
            subject=self._normalize_subject(subject),
        )
        if user_id and lesson_id:
            with self._conn() as c:
                c.execute("INSERT INTO chat_history (user_id, lesson_id, sender, text) VALUES (?, ?, 'user', ?)", (user_id, lesson_id, message))
                c.execute("INSERT INTO chat_history (user_id, lesson_id, sender, text) VALUES (?, ?, 'ai', ?)", (user_id, lesson_id, reply))
        return reply


orchestrator = WusoolOrchestrator()