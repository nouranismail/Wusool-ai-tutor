# Wusool AI Tutor

Wusool (وصول) is an accessible, bilingual tutor for grades 4 and 5. It uses the checked-in English, ICT, and Science textbook catalog for explanations, follow-up chat, and practice questions. Children can also practice written English with one approved, online friend and the AI tutor.

## Run locally

From the repository root, with Python 3.11+ and Ollama installed:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
ollama pull qwen3:1.7b
```

Start Ollama with `ollama serve` if it isn't already running. Then start the backend:

```bash
uvicorn backend.main:app --reload
```

In a separate terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open **http://localhost:5173**. API documentation is at **http://localhost:8000/docs**. Local development defaults to SQLite and Ollama at `http://localhost:11434`. For a different setup, see [`backend/.env.example`](backend/.env.example) and [`frontend/.env.example`](frontend/.env.example). Set a deployment-specific `JWT_SECRET_KEY` and `ADMIN_TOKEN` outside local development. Run one backend worker for live presence and rooms; connections and live room history are held in that worker's memory.

### Upgrade an existing PostgreSQL database

If you already ran an older version of Wusool with PostgreSQL, stop the backend and run this once from the project root with your virtual environment active:

```bash
python -m backend.app.db.upgrade_study_schema
```

It uses the same `DATABASE_URL` as the backend and upgrades the lesson and question tables in place, preserving existing records. Restart the backend afterward. New databases do not need this step.

### If AI requests fail

Check that `curl http://localhost:11434/api/tags` responds and lists `qwen3:1.7b`, or set `WUSOOL_OLLAMA_BASE_URL` and `WUSOOL_OLLAMA_MODEL` to match your Ollama installation. Restart the backend after changing environment settings. If the AI provider is unavailable, the app shows a retryable message and the backend logs the provider error.

## Features and API contracts

- Use the parent's password to sign in with a parent email or a child's username. Email sign-in opens the first child profile. Switching profiles and sending or accepting friend requests require parent confirmation.
- Progress reports completed lessons, checked exercises, and estimated active learning hours. Repeated submissions for the same lesson or question don't double-count completion.
- Chat and English sessions are text-based. STT, TTS, and voice-message endpoints are reserved for the upcoming provider integration.

See [Frontend API integration](frontend/BACKEND_INTEGRATION.md) for endpoint payloads and WebSocket events. The backend wires `ai_core/` and the textbook corpus into FastAPI; `frontend/` holds the React app, and `ai_voice/` is the home of future voice providers. The new `lesson_explanations` and `session_invitations` tables are created on development startup; deployments that manage their own schema must create the matching tables before rolling out the app.

## Verify

```bash
python -m unittest discover -s tests -v
# From frontend/:
npm run build
```
