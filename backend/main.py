import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from backend.app.api.audio_routes import router as audio_router
from backend.app.api.evaluation_routes import router as eval_router
from backend.app.api.session_routes import router as session_router, ws_router

app = FastAPI(title="Wusool AI Tutor API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs("backend/static/audio", exist_ok=True)
app.mount("/static", StaticFiles(directory="backend/static"), name="static")

app.include_router(audio_router, prefix="/api")
app.include_router(eval_router, prefix="/api")
app.include_router(session_router, prefix="/api")
app.include_router(ws_router, prefix="/ws")


@app.get("/")
def health_check():
    return {"status": "ok", "service": "Wusool AI Tutor Backend"}