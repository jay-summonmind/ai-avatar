from __future__ import annotations

import os
import subprocess
import wave
from io import BytesIO
from pathlib import Path

from .phonemes import write_visemes, write_visemes_from_phonemes


async def synthesize_speech(text: str, output_path: Path) -> dict:
    provider = os.getenv("TTS_PROVIDER", "piper").lower()

    if provider == "piper":
        _piper_tts(text, output_path)
        return {}

    if provider == "espeak":
        return _espeak_tts(text, output_path)

    if provider == "none":
        _write_silence(output_path)
        return {}

    raise RuntimeError(
        "Unsupported TTS_PROVIDER. Set TTS_PROVIDER=piper, espeak, or none."
    )


def _piper_tts(text: str, output_path: Path) -> None:
    piper_bin = os.getenv("PIPER_BIN", "piper")
    model_path = os.getenv("PIPER_MODEL", "")
    config_path = os.getenv("PIPER_CONFIG", "")

    if not model_path or not config_path:
        raise RuntimeError(
            "Piper model not configured. Set PIPER_MODEL and PIPER_CONFIG in backend/.env"
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)

    proc = subprocess.run(
        [
            piper_bin,
            "--model",
            model_path,
            "--config",
            config_path,
            "--output_file",
            str(output_path),
        ],
        input=text.encode("utf-8"),
        check=True,
    )


def _write_silence(output_path: Path, seconds: int = 1, sample_rate: int = 22050) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    frames = b"\x00\x00" * sample_rate * seconds
    with wave.open(str(output_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(frames)


def _espeak_tts(text: str, output_path: Path) -> dict:
    espeak_bin = os.getenv("ESPEAK_BIN", "espeak-ng")
    voice = os.getenv("ESPEAK_VOICE", "en-us")
    speed = os.getenv("ESPEAK_SPEED", "175")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path = output_path.resolve()
    pho_path = output_path.with_suffix(".pho")
    viseme_path = output_path.with_suffix(".visemes.json")
    text_path = output_path.with_suffix(".txt")
    text_path.write_text(text, encoding="utf-8")

    tts_result = subprocess.run(
        [
            espeak_bin,
            "-v",
            voice,
            "-s",
            str(speed),
            "--stdout",
            "-f",
            str(text_path),
        ],
        cwd=str(output_path.parent),
        capture_output=True,
    )
    if tts_result.returncode != 0:
        raise RuntimeError(
            "eSpeak NG failed to synthesize audio. "
            f"stdout: {tts_result.stdout!r} stderr: {tts_result.stderr!r}"
        )

    if not tts_result.stdout:
        raise RuntimeError(
            "eSpeak NG did not produce audio output. "
            f"stdout: {tts_result.stdout!r} stderr: {tts_result.stderr!r}"
        )

    _write_espeak_stdout_wav(output_path, tts_result.stdout)

    pho_result = subprocess.run(
        [
            espeak_bin,
            "-q",
            "-v",
            voice,
            "-s",
            str(speed),
            "--pho",
            f"--phonout={pho_path}",
            "-f",
            str(text_path),
        ],
        cwd=str(output_path.parent),
        capture_output=True,
        text=True,
    )
    if pho_result.returncode != 0:
        raise RuntimeError(
            "eSpeak NG failed to generate phoneme output. "
            f"stdout: {pho_result.stdout.strip()} stderr: {pho_result.stderr.strip()}"
        )

    if pho_path.exists() and pho_path.stat().st_size > 0:
        write_visemes(pho_path, viseme_path)
        return {"viseme_path": viseme_path}

    # Fallback: use -x phoneme mnemonics and spread timings across audio duration
    sep_path = output_path.with_suffix(".phonemes.txt")
    sep_result = subprocess.run(
        [
            espeak_bin,
            "-q",
            "-v",
            voice,
            "-s",
            str(speed),
            "-x",
            f"--phonout={sep_path}",
            "--sep=|",
            "-f",
            str(text_path),
        ],
        cwd=str(output_path.parent),
        capture_output=True,
        text=True,
    )
    if sep_result.returncode != 0:
        raise RuntimeError(
            "eSpeak NG did not produce phoneme output. "
            f"stdout: {sep_result.stdout.strip()} stderr: {sep_result.stderr.strip()}"
        )

    if not sep_path.exists() or sep_path.stat().st_size == 0:
        raise RuntimeError(
            "eSpeak NG did not produce phoneme output. "
            f"stdout: {sep_result.stdout.strip()} stderr: {sep_result.stderr.strip()}"
        )

    phoneme_text = sep_path.read_text(encoding="utf-8").strip()
    phonemes = [p for p in phoneme_text.replace("\n", " ").split("|") if p.strip()]

    # Compute total duration from wav
    with wave.open(str(output_path), "rb") as wf:
        total_duration = wf.getnframes() / float(wf.getframerate())

    write_visemes_from_phonemes(phonemes, viseme_path, total_duration)
    return {"viseme_path": viseme_path}


def _write_espeak_stdout_wav(output_path: Path, stdout_bytes: bytes) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if stdout_bytes.startswith(b"RIFF") and b"WAVE" in stdout_bytes[:16]:
        # If stdout contains multiple RIFF chunks, keep only the first chunk.
        if len(stdout_bytes) >= 8:
            riff_size = int.from_bytes(stdout_bytes[4:8], "little") + 8
            if 8 < riff_size <= len(stdout_bytes):
                stdout_bytes = stdout_bytes[:riff_size]
        try:
            with wave.open(BytesIO(stdout_bytes), "rb") as wf:
                channels = wf.getnchannels()
                sampwidth = wf.getsampwidth()
                framerate = wf.getframerate()
                frames = wf.readframes(wf.getnframes())
            with wave.open(str(output_path), "wb") as out_wf:
                out_wf.setnchannels(channels)
                out_wf.setsampwidth(sampwidth)
                out_wf.setframerate(framerate)
                out_wf.writeframes(frames)
            return
        except (wave.Error, EOFError):
            pass

    # Fallback: treat stdout as raw PCM (16-bit mono @ 22050 Hz).
    with wave.open(str(output_path), "wb") as out_wf:
        out_wf.setnchannels(1)
        out_wf.setsampwidth(2)
        out_wf.setframerate(22050)
        out_wf.writeframes(stdout_bytes)
