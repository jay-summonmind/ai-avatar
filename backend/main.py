from __future__ import annotations

import base64
import os
import uuid
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from .services.llm import generate_answer
from .services.lipsync import run_lipsync
from .services.tts import synthesize_speech

BASE_DIR = Path(__file__).resolve().parent
UPLOADS_DIR = BASE_DIR / "uploads"
OUTPUTS_DIR = BASE_DIR / "outputs"
STATIC_DIR = BASE_DIR / "static"

load_dotenv(BASE_DIR / ".env")

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STATIC_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def root():
    return {"status": "ok", "message": "Avatar API is running"}


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return Response(status_code=204)


@app.post("/api/ask")
async def ask(image: UploadFile = File(...), question: str = Form(...)):
    if not question.strip():
        raise HTTPException(status_code=400, detail="Question is required")

    enable_video = os.getenv("ENABLE_VIDEO", "").strip().lower() in {"1", "true", "yes"}
    print(f"[ask] enable_video={enable_video}", flush=True)

    request_id = uuid.uuid4().hex
    image_ext = Path(image.filename or "upload.png").suffix or ".png"
    image_path = UPLOADS_DIR / f"{request_id}{image_ext}"

    with image_path.open("wb") as f:
        f.write(await image.read())
    print(f"[ask] image saved: {image_path}", flush=True)

    try:
        print("[ask] generating answer...", flush=True)
        answer_text = await generate_answer(question, image_path)
        print("[ask] answer generated", flush=True)

        audio_path = OUTPUTS_DIR / f"{request_id}.wav"
        print(f"[ask] synthesizing audio: {audio_path}", flush=True)
        tts_meta = await synthesize_speech(answer_text, audio_path)
        print("[ask] audio ready", flush=True)

        video_url = None
        viseme_url = None
        if enable_video:
            video_path = OUTPUTS_DIR / f"{request_id}.mp4"
            print(f"[ask] lipsync start: {video_path}", flush=True)
            await run_lipsync(image_path, audio_path, video_path)
            print("[ask] lipsync done", flush=True)
            video_url = f"/api/video/{request_id}"

        if tts_meta.get("viseme_path"):
            viseme_url = f"/api/visemes/{request_id}"
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return {
        "id": request_id,
        "answer": answer_text,
        "audio_url": f"/api/audio/{request_id}",
        "video_url": video_url,
        "viseme_url": viseme_url,
    }


@app.get("/api/audio/{request_id}")
async def get_audio(request_id: str):
    audio_path = OUTPUTS_DIR / f"{request_id}.wav"
    if not audio_path.exists():
        raise HTTPException(status_code=404, detail="Audio not found")
    return FileResponse(audio_path)


@app.get("/api/video/{request_id}")
async def get_video(request_id: str):
    video_path = OUTPUTS_DIR / f"{request_id}.mp4"
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Video not found")
    return FileResponse(video_path)


@app.get("/api/visemes/{request_id}")
async def get_visemes(request_id: str):
    viseme_path = OUTPUTS_DIR / f"{request_id}.visemes.json"
    if not viseme_path.exists():
        raise HTTPException(status_code=404, detail="Visemes not found")
    return FileResponse(viseme_path, media_type="application/json")
