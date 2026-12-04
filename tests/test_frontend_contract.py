"""
Frontend <-> backend contract tests.

Every request mirrors what the React app (`frontend/src/api/*.js`)
actually sends, and verifies every response field and error code the UI reads,
using real `ai_core` engines + `CurriculumCatalog` backed by `SmartFakeLLM`.

Run with:
    python -m unittest tests.test_frontend_contract -v
"""
from __future__ import annotations

import unittest
import warnings

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

warnings.filterwarnings("ignore", category=DeprecationWarning, module="starlette")

from starlette.testclient import TestClient  # noqa: E402
from starlette.websockets import WebSocketDisconnect  # noqa: E402

from backend.app.core.dependencies import get_db  # noqa: E402
from backend.app.db import models as _db_models  # noqa: E402, F401
from backend.app.db import session as db_session_mod  # noqa: E402
from backend.app.db.base import Base  # noqa: E402
from backend.app.services.ai_runtime import AIRuntime, get_ai_runtime  # noqa: E402
from backend.main import app  # noqa: E402
try:  # noqa: E402
    from tests.test_ai_integration import SmartFakeLLM
except ImportError:
    from test_ai_integration import SmartFakeLLM

PW = "parentpass1"


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class _ContractTestBase(unittest.TestCase):
    client: TestClient

    @classmethod
    def setUpClass(cls) -> None:
        cls._orig_engine = db_session_mod.engine
        cls._orig_session_local = db_session_mod.SessionLocal

        cls.test_engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=cls.test_engine)
        cls.TestingSessionLocal = sessionmaker(
            autocommit=False, autoflush=False, bind=cls.test_engine
        )
        db_session_mod.engine = cls.test_engine
        db_session_mod.SessionLocal = cls.TestingSessionLocal

        cls.fake_llm = SmartFakeLLM()
        cls.runtime = AIRuntime.from_settings(llm=cls.fake_llm)

        def _override_db():
            db = cls.TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = _override_db
        app.dependency_overrides[get_ai_runtime] = lambda: cls.runtime
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.__exit__(None, None, None)
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=cls.test_engine)
        cls.test_engine.dispose()
        db_session_mod.engine = cls._orig_engine
        db_session_mod.SessionLocal = cls._orig_session_local

    def register(self, n: int, grade: int = 4, accessibility: str = "dyslexia"):
        return self.client.post(
            "/api/auth/register",
            json={
                "parentName": f"Parent {n}",
                "email": f"parent{n}@example.com",
                "password": PW,
                "childName": f"Child {n}",
                "username": f"kid_{n}",
                "grade": grade,
                "accessibility": accessibility,
            },
        )


class TestAuthContract(_ContractTestBase):
    def test_register_login_me_logout(self) -> None:
        res = self.register(1)
        self.assertEqual(res.status_code, 201, res.text)
        data = res.json()
        self.assertTrue(data["token"])
        u = data["user"]
        self.assertEqual((u["name"], u["username"], u["grade"]), ("Child 1", "kid_1", 4))
        self.assertEqual(u["accessibility"], "dyslexia")
        self.assertEqual(u["parent"], {"name": "Parent 1", "email": "parent1@example.com"})

        for ident in ("parent1@example.com", "PARENT1@example.com", "kid_1", "@Kid_1"):
            r = self.client.post("/api/auth/login", json={"identifier": ident, "password": PW})
            self.assertEqual(r.status_code, 200, (ident, r.text))
            self.assertTrue(r.json()["token"])
            self.assertEqual(r.json()["user"]["username"], "kid_1")

        bad = self.client.post(
            "/api/auth/login", json={"identifier": "kid_1", "password": "wrong-password"}
        )
        self.assertEqual(bad.status_code, 401)
        self.assertEqual(bad.json()["code"], "invalid_credentials")

        me = self.client.get("/api/me", headers=auth(data["token"]))
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["id"], u["id"])
        self.assertEqual(me.json()["parent"]["name"], "Parent 1")

        out = self.client.post("/api/auth/logout", headers=auth(data["token"]))
        self.assertEqual(out.status_code, 204)

    def test_blind_and_both_roundtrip(self) -> None:
        for n, need in ((2, "blind"), (3, "both")):
            res = self.register(n, accessibility=need)
            self.assertEqual(res.status_code, 201, res.text)
            self.assertEqual(res.json()["user"]["accessibility"], need)
            me = self.client.get("/api/me", headers=auth(res.json()["token"]))
            self.assertEqual(me.json()["accessibility"], need)

    def test_only_grades_4_and_5(self) -> None:
        bad = self.register(4, grade=3)
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(bad.json()["code"], "unsupported_grade")
        ok = self.register(5, grade=5)
        self.assertEqual(ok.status_code, 201, ok.text)
        self.assertEqual(ok.json()["user"]["grade"], 5)

    def test_duplicates_return_codes(self) -> None:
        self.assertEqual(self.register(6).status_code, 201)
        dup_email = self.client.post(
            "/api/auth/register",
            json={
                "parentName": "X", "email": "PARENT6@example.com", "password": PW,
                "childName": "X", "username": "someone_else", "grade": 4, "accessibility": "dyslexia",
            },
        )
        self.assertEqual((dup_email.status_code, dup_email.json()["code"]), (409, "email_taken"))
        dup_user = self.client.post(
            "/api/auth/register",
            json={
                "parentName": "X", "email": "other6@example.com", "password": PW,
                "childName": "X", "username": "KID_6", "grade": 4, "accessibility": "dyslexia",
            },
        )
        self.assertEqual((dup_user.status_code, dup_user.json()["code"]), (409, "username_taken"))

    def test_check_username(self) -> None:
        self.register(7)
        for name, free in (("kid_7", False), ("KID_7", False), ("brand_new_name", True), ("admin", False)):
            r = self.client.get("/api/users/check-username", params={"u": name})
            self.assertEqual(r.json(), {"available": free}, name)

    def test_add_child_needs_parent_password(self) -> None:
        token = self.register(8).json()["token"]
        body = {"name": "Sib", "username": "kid_8b", "grade": 5, "accessibility": "blind"}
        wrong = self.client.post(
            "/api/children", json={**body, "parentPassword": "wrong-pass"}, headers=auth(token)
        )
        self.assertEqual((wrong.status_code, wrong.json()["code"]), (401, "wrong_parent_password"))
        grade3 = self.client.post(
            "/api/children", json={**body, "grade": 3, "parentPassword": PW}, headers=auth(token)
        )
        self.assertEqual((grade3.status_code, grade3.json()["code"]), (400, "unsupported_grade"))
        ok = self.client.post(
            "/api/children", json={**body, "parentPassword": PW}, headers=auth(token)
        )
        self.assertEqual(ok.status_code, 201, ok.text)
        self.assertEqual(ok.json()["username"], "kid_8b")
        sibling_id = ok.json()["id"]
        children = self.client.get("/api/children", headers=auth(token)).json()
        self.assertEqual([c["username"] for c in children], ["kid_8", "kid_8b"])
        for ident, username in (("parent8@example.com", "kid_8"), ("kid_8b", "kid_8b")):
            logged_in = self.client.post("/api/auth/login", json={"identifier": ident, "password": PW})
            self.assertEqual(logged_in.json()["user"]["username"], username)
        switch_path = f"/api/auth/children/{sibling_id}/select"
        parent_token = logged_in.json()["parentToken"]
        self.assertEqual(self.client.post(switch_path, headers=auth(parent_token), json={}).status_code, 422)
        self.assertEqual(self.client.post(switch_path, headers=auth(token), json={"parentPassword": "wrong"}).status_code, 401)
        switched = self.client.post(switch_path, headers=auth(token), json={"parentPassword": PW})
        self.assertEqual(self.client.get("/api/me", headers=auth(switched.json()["token"])).json()["id"], sibling_id)
        foreign_token = self.register(81).json()["token"]
        self.assertEqual(self.client.post(switch_path, headers=auth(foreign_token), json={"parentPassword": PW}).status_code, 404)

    def test_save_settings(self) -> None:
        token = self.register(9).json()["token"]
        r = self.client.patch(
            "/api/me/settings",
            json={"lang": "en", "highContrast": True, "dyslexiaFont": False},
            headers=auth(token),
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual((r.json()["lang"], r.json()["highContrast"]), ("en", True))
        parent = {"name": "Updated name", "parentPassword": PW}
        self.assertEqual(self.client.patch("/api/parent/settings", headers=auth(token), json={**parent, "parentPassword": "wrong"}).status_code, 401)
        saved = self.client.patch("/api/parent/settings", headers=auth(token), json=parent)
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(self.client.get("/api/me", headers=auth(token)).json()["parent"]["name"], parent["name"])


class TestStudyContract(_ContractTestBase):
    def test_study_flow_chat_and_progress(self) -> None:
        token = self.register(20).json()["token"]
        h = auth(token)
        catalog = self.client.get("/api/study/catalog", headers=h).json()
        self.assertEqual({lesson["subject"] for lesson in catalog}, {"ict", "english", "science"})
        self.assertTrue(all("Prim5" not in lesson["id"] for lesson in catalog))

        r = self.client.post(
            "/api/study/lesson",
            json={"subject": "ict", "query": "أجهزة الحاسب", "lang": "ar"},
            headers=h,
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["found"])
        lesson_id = r.json()["lesson"]["id"]

        nope = self.client.post(
            "/api/study/lesson",
            json={"subject": "ict", "query": "zzz", "lang": "en"},
            headers=h,
        ).json()
        self.assertFalse(nope["found"])
        self.assertTrue(nope["suggestions"])

        ex = self.client.post(
            "/api/study/explain",
            json={"lessonId": lesson_id, "subject": "ict", "lang": "ar"},
            headers=h,
        )
        self.assertEqual(ex.status_code, 200, ex.text)
        self.assertTrue(ex.json()["sections"])

        # Frontend reads q.id and posts to /exercises/:id/check
        qs = self.client.post(
            "/api/study/exercises",
            json={"lessonId": lesson_id, "subject": "ict", "lang": "ar"},
            headers=h,
        )
        self.assertEqual(qs.status_code, 200, qs.text)
        questions = qs.json()["questions"]
        self.assertTrue(questions)
        for q in questions:
            self.assertIn("id", q)
            self.assertIn("options", q)
            self.assertNotIn("expected_answer", q)
        chk = self.client.post(
            f"/api/exercises/{questions[0]['id']}/check", json={"answerId": "a", "activeSeconds": 60}, headers=h
        )
        self.assertEqual(chk.status_code, 200)
        self.assertTrue(chk.json()["correct"])

        # Retrying a checked exercise does not increment counters twice.
        self.client.post(f"/api/exercises/{questions[0]['id']}/check", json={"answerId": "a", "activeSeconds": 60}, headers=h)

        # Chat + history asked by lessonId (App.jsx / api/chat.js)
        c = self.client.post(
            "/api/chat/messages",
            json={"message": "Could you explain the lesson again?", "lessonId": lesson_id, "lang": "ar"},
            headers=h,
        )
        self.assertEqual(c.status_code, 200, c.text)
        self.assertTrue(c.json()["reply"] and c.json()["conversationId"])
        hist = self.client.get("/api/chat/history", params={"lessonId": lesson_id, "includeThread": True}, headers=h)
        self.assertEqual(hist.json()["conversationId"], c.json()["conversationId"])
        self.assertEqual([m["from"] for m in hist.json()["messages"]], ["user", "ai"])
        self.assertEqual(
            self.client.get("/api/chat/history", params={"lessonId": "never"}, headers=h).json(),
            [],
        )

        # Progress deduplication
        for _ in range(2):
            self.assertEqual(
                self.client.post(
                    "/api/progress/activities",
                    json={"activityId": f"lesson:{lesson_id}", "activeSeconds": 120},
                    headers=h,
                ).status_code,
                204,
            )
        p = self.client.get("/api/progress", headers=h).json()
        self.assertEqual(p["activities"], [f"exercise:{questions[0]['id']}", f"lesson:{lesson_id}"])
        self.assertEqual((p["lessons"], p["exercises"], p["hours"]), (1, 1, 0.05))
        unstudied = next(item["id"] for item in catalog if item["id"] != lesson_id)
        self.assertEqual(self.client.post("/api/progress/activities", headers=h, json={"activityId": f"lesson:{unstudied}"}).status_code, 404)


class TestSocialContract(_ContractTestBase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.a = cls.client.post(
            "/api/auth/register",
            json={
                "parentName": "P31", "email": "p31@example.com", "password": PW,
                "childName": "Child 31", "username": "kid_31", "grade": 4, "accessibility": "dyslexia",
            },
        ).json()["token"]
        cls.b = cls.client.post(
            "/api/auth/register",
            json={
                "parentName": "P32", "email": "p32@example.com", "password": PW,
                "childName": "Child 32", "username": "kid_32", "grade": 4, "accessibility": "dyslexia",
            },
        ).json()["token"]
        cls.c = cls.client.post(
            "/api/auth/register",
            json={
                "parentName": "P33", "email": "p33@example.com", "password": PW,
                "childName": "Child 33", "username": "kid_33", "grade": 4, "accessibility": "dyslexia",
            },
        ).json()["token"]
        cls.b_id = cls.client.get("/api/me", headers=auth(cls.b)).json()["id"]
        cls.a_id = cls.client.get("/api/me", headers=auth(cls.a)).json()["id"]

    def test_1_friend_request_flow(self) -> None:
        a, b = auth(self.a), auth(self.b)
        path = "/api/friends/requests"
        self.assertEqual(self.client.post(path, json={"username": "KID_32"}, headers=a).status_code, 422)
        bad_send = self.client.post(path, json={"username": "KID_32", "parentPassword": "wrong"}, headers=a)
        self.assertEqual((bad_send.status_code, bad_send.json()["code"]), (401, "wrong_parent_password"))
        self.assertEqual(self.client.get(path, headers=b).json(), [])
        sent = self.client.post(path, json={"username": "KID_32", "parentPassword": PW}, headers=a)
        self.assertEqual(sent.status_code, 201, sent.text)
        req_id = sent.json()["id"]
        self.assertEqual(sent.json()["status"], "pending_recipient_parent")

        inbox = self.client.get("/api/friends/requests", headers=b).json()
        self.assertEqual(len(inbox), 1)
        self.assertEqual((inbox[0]["id"], inbox[0]["username"], inbox[0]["name"]), (req_id, "kid_31", "Child 31"))

        bad = self.client.post(
            f"/api/friends/requests/{req_id}/accept",
            json={"parentPassword": "wrong-pass"},
            headers=b,
        )
        self.assertEqual((bad.status_code, bad.json()["code"]), (401, "wrong_parent_password"))

        ok = self.client.post(
            f"/api/friends/requests/{req_id}/accept",
            json={"parentPassword": PW},
            headers=b,
        )
        self.assertEqual(ok.status_code, 200, ok.text)

        self.assertEqual([f["username"] for f in self.client.get("/api/friends", headers=a).json()], ["kid_32"])
        self.assertEqual([f["username"] for f in self.client.get("/api/friends", headers=b).json()], ["kid_31"])
        self.assertEqual(self.client.get("/api/friends/requests", headers=b).json(), [])

    def test_2_decline(self) -> None:
        a, c = auth(self.a), auth(self.c)
        req_id = self.client.post("/api/friends/requests", json={"username": "kid_33", "parentPassword": PW}, headers=a).json()["id"]
        self.assertEqual(len(self.client.get("/api/friends/requests", headers=c).json()), 1)
        d = self.client.post(f"/api/friends/requests/{req_id}/decline", headers=c)
        self.assertEqual(d.status_code, 200, d.text)
        self.assertEqual(self.client.get("/api/friends/requests", headers=c).json(), [])

    def test_3_sessions_and_private_group(self) -> None:
        a = auth(self.a)
        listing = self.client.get("/api/sessions", headers=a)
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.json(), [])
        self.assertEqual(self.client.post("/api/sessions/space/join", headers=a).status_code, 404)

        ok = self.client.post("/api/sessions/private", json={"usernames": ["kid_32"]}, headers=a)
        self.assertEqual((ok.status_code, ok.json()["code"]), (409, "friend_offline"))
        self.assertEqual(
            self.client.post("/api/sessions/private", json={"usernames": ["kid_33"]}, headers=a).status_code,
            403,
        )
        self.assertEqual(
            self.client.post("/api/sessions/private", json={"usernames": ["ghost"]}, headers=a).status_code,
            404,
        )
        self.assertEqual(
            self.client.post("/api/sessions/private", json={"usernames": ["kid_32", "kid_33"]}, headers=a).status_code,
            400,
        )

    def test_4_websockets_presence_invitation_room(self) -> None:
        a, b = auth(self.a), auth(self.b)
        with self.client.websocket_connect(f"/ws/presence?token={self.b}") as ws_b:
            with self.client.websocket_connect(f"/ws/presence?token={self.a}") as _ws_a:
                ev = ws_b.receive_json()
                self.assertEqual(ev, {"type": "presence", "userId": self.a_id, "online": True})
                self.assertTrue([f for f in self.client.get("/api/friends", headers=b).json() if f["online"]])

                created = self.client.post("/api/sessions/private", json={"usernames": ["kid_32"]}, headers=a)
                self.assertEqual(created.status_code, 201, created.text)
                made = created.json()
                inv = ws_b.receive_json()
                self.assertEqual(inv["type"], "invitation")
                self.assertEqual(inv["sessionId"], made["id"])
                self.assertEqual(inv["from"]["name"], "Child 31")

                r = self.client.post(
                    f"/api/sessions/{made['id']}/invitations",
                    json={"friendId": self.b_id},
                    headers=a,
                )
                self.assertEqual(r.status_code, 200, r.text)
                self.assertEqual(ws_b.receive_json()["type"], "invitation")

                join_url = f"/api/sessions/{made['id']}/join"
                self.assertEqual(self.client.post(join_url, headers=auth(self.c)).status_code, 404)
                self.assertEqual(self.client.post(join_url, headers=b).status_code, 200)
                room = f"/ws/sessions/{made['id']}"
                with self.client.websocket_connect(f"{room}?token={self.a}") as ra:
                    first = ra.receive_json()
                    self.assertEqual(first["type"], "participants")
                    self.assertEqual([p["name"] for p in first["list"]], ["Child 31", "Wusool AI"])
                    ra.send_json({"type": "message", "text": "Hello"})
                    self.assertEqual(ra.receive_json()["code"], "friend_unavailable")
                    with self.client.websocket_connect(f"{room}?token={self.b}") as rb:
                        both = rb.receive_json()
                        self.assertEqual(both["type"], "participants")
                        self.assertEqual(
                            [p["name"] for p in both["list"]], ["Child 31", "Child 32", "Wusool AI"]
                        )
                        self.assertEqual(ra.receive_json()["type"], "participants")
                        self.assertEqual(ra.receive_json()["type"], "joined")

                        ra.send_json({"type": "message", "text": "I like cats"})
                        heard = rb.receive_json()
                        self.assertEqual(
                            (heard["type"], heard["from"]["name"], heard["text"]),
                            ("message", "Child 31", "I like cats"),
                        )
                        for sock in (ra, rb):
                            self.assertEqual(sock.receive_json(), {"type": "ai_typing", "value": True})
                            ai = sock.receive_json()
                            self.assertTrue(ai["from"]["isAI"])
                            self.assertEqual(sock.receive_json(), {"type": "ai_typing", "value": False})

                with self.assertRaises(WebSocketDisconnect):
                    with self.client.websocket_connect(f"{room}?token={self.c}"):
                        pass
                with self.assertRaises(WebSocketDisconnect):
                    with self.client.websocket_connect("/ws/presence?token=garbage"):
                        pass

        self.assertFalse([f for f in self.client.get("/api/friends", headers=b).json() if f["online"]])

    def test_5_voice_contracts_are_explicitly_unavailable(self) -> None:
        a = auth(self.a)
        self.assertFalse(any(self.client.get("/api/voice/capabilities", headers=a).json().values()))
        for path in ("stt", "chat"):
            r = self.client.post(f"/api/voice/{path}", files={"audio": ("s.webm", b"x", "audio/webm")}, headers=a)
            self.assertEqual((r.status_code, r.json()["code"]), (501, "voice_unavailable"))
        r = self.client.post("/api/voice/tts", json={"text": "Hello", "lang": "en"}, headers=a)
        self.assertEqual((r.status_code, r.json()["code"]), (501, "voice_unavailable"))

    def test_6_cancel_requests_and_remove_friend(self) -> None:
        a, c = auth(self.a), auth(self.c)
        path = "/api/friends/requests"
        req = self.client.post(path, json={"username": "kid_33", "parentPassword": PW}, headers=a).json()
        self.assertEqual(self.client.delete(f"{path}/{req['id']}", headers=c).status_code, 404)
        self.assertEqual(self.client.delete(f"{path}/{req['id']}", headers=a).status_code, 204)
        self.assertEqual(self.client.get(path, headers=c).json(), [])
        self.assertEqual(self.client.get(f"{path}/all", headers=a).json()["sent"], [])
        self.assertEqual(self.client.delete(f"/api/friends/{self.b_id}", headers=a).status_code, 204)
        self.assertEqual(self.client.get("/api/friends", headers=auth(self.b)).json(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
