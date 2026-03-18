# Talking Avatar Project

This project lets you upload an image, ask a question, and generate a lip-synced talking avatar video.

Important: **Do not hardcode API keys.** The key you pasted should be revoked and regenerated. Use `.env` files or environment variables.

## Stack
- Backend: FastAPI
- LLM: OpenAI (Responses API)
- TTS: Piper (open-source)
- Lip sync: Wav2Lip (open-source)
- Frontend: Vanilla HTML/CSS/JS

## Setup

### 1) Install Python dependencies

```bash
pip install -r requirements.txt
```

### 2) Configure environment

Copy the example file:

```bash
copy backend\.env.example backend\.env
```

Then edit `backend\.env` with your local paths.

### 3) Configure OpenAI

Set your key in `backend\\.env` as `OPENAI_API_KEY`. Pick a vision-capable model, e.g. `gpt-4.1-mini`.

### 4) TTS (Piper)

Download a Piper model and set:
- `PIPER_MODEL`
- `PIPER_CONFIG`

### 5) Lip Sync (Wav2Lip or MuseTalk)

Clone Wav2Lip and download the checkpoint. Then set:
- `WAV2LIP_DIR`
- `WAV2LIP_CHECKPOINT`

If you prefer MuseTalk, set:
- `LIPSYNC_PROVIDER=musetalk`
- `MUSE_TALK_DIR`
- `MUSE_TALK_UNET_MODEL`
- `MUSE_TALK_UNET_CONFIG`
- `MUSE_TALK_WHISPER_DIR`
- `MUSE_TALK_FFMPEG_PATH` (directory containing ffmpeg.exe)

### 6) Start the API

```bash
uvicorn backend.main:app --reload
```

Open `http://localhost:8000/static/index.html`.

## Fallback modes
If you want to test without TTS or Wav2Lip:

```
TTS_PROVIDER=none
LIPSYNC_PROVIDER=none
```

This will still return an answer and produce a static video with audio (or silence).
