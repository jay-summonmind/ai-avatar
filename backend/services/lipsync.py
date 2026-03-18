from __future__ import annotations

import os
import subprocess
import uuid
from pathlib import Path


async def run_lipsync(image_path: Path, audio_path: Path, output_path: Path) -> None:
    provider = os.getenv("LIPSYNC_PROVIDER", "wav2lip").lower()
    print(f"[lipsync] provider={provider}", flush=True)

    if provider == "wav2lip":
        _wav2lip(image_path, audio_path, output_path)
        return

    if provider == "musetalk":
        _musetalk(image_path, audio_path, output_path)
        return

    if provider == "none":
        _static_video(image_path, audio_path, output_path)
        return

    raise RuntimeError(
        "Unsupported LIPSYNC_PROVIDER. Set LIPSYNC_PROVIDER=wav2lip, musetalk, or none."
    )


def _wav2lip(image_path: Path, audio_path: Path, output_path: Path) -> None:
    wav2lip_dir = os.getenv("WAV2LIP_DIR", "")
    checkpoint = os.getenv("WAV2LIP_CHECKPOINT", "")
    python_bin = os.getenv("PYTHON_BIN", "python")
    timeout_sec = int(os.getenv("LIPSYNC_TIMEOUT_SEC", "600"))

    if not wav2lip_dir or not checkpoint:
        raise RuntimeError(
            "Wav2Lip not configured. Set WAV2LIP_DIR and WAV2LIP_CHECKPOINT in backend/.env"
        )

    inference_py = Path(wav2lip_dir) / "inference.py"
    if not inference_py.exists():
        raise RuntimeError("Wav2Lip inference.py not found in WAV2LIP_DIR")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    print("[lipsync] Wav2Lip start", flush=True)
    subprocess.run(
        [
            python_bin,
            str(inference_py),
            "--checkpoint_path",
            checkpoint,
            "--face",
            str(image_path),
            "--audio",
            str(audio_path),
            "--outfile",
            str(output_path),
        ],
        check=True,
        cwd=str(Path(wav2lip_dir)),
        timeout=timeout_sec,
    )
    print("[lipsync] Wav2Lip done", flush=True)


def _static_video(image_path: Path, audio_path: Path, output_path: Path) -> None:
    ffmpeg_bin = os.getenv("FFMPEG_BIN", "ffmpeg")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-loop",
            "1",
            "-i",
            str(image_path),
            "-i",
            str(audio_path),
            "-shortest",
            "-c:v",
            "libx264",
            "-tune",
            "stillimage",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-pix_fmt",
            "yuv420p",
            str(output_path),
        ],
        check=True,
    )


def _musetalk(image_path: Path, audio_path: Path, output_path: Path) -> None:
    muse_dir = os.getenv("MUSE_TALK_DIR", "").strip()
    python_bin = os.getenv("MUSE_TALK_PYTHON", os.getenv("PYTHON_BIN", "python"))
    version = os.getenv("MUSE_TALK_VERSION", "v15").strip() or "v15"
    result_dir = os.getenv("MUSE_TALK_RESULT_DIR", "").strip()
    ffmpeg_path = os.getenv("MUSE_TALK_FFMPEG_PATH", "").strip()

    if not muse_dir:
        raise RuntimeError("MuseTalk not configured. Set MUSE_TALK_DIR in backend/.env")

    muse_dir_path = Path(muse_dir)
    if not muse_dir_path.exists():
        raise RuntimeError("MUSE_TALK_DIR does not exist")

    if not result_dir:
        result_dir = str(output_path.parent / "musetalk_runs")

    # Try to derive ffmpeg path from FFMPEG_BIN if not provided
    if not ffmpeg_path:
        ffmpeg_bin = os.getenv("FFMPEG_BIN", "").strip()
        if ffmpeg_bin:
            ffmpeg_path = str(Path(ffmpeg_bin).parent)

    unet_model_path = os.getenv("MUSE_TALK_UNET_MODEL", "").strip()
    unet_config_path = os.getenv("MUSE_TALK_UNET_CONFIG", "").strip()
    whisper_dir = os.getenv("MUSE_TALK_WHISPER_DIR", "").strip()
    vae_type = os.getenv("MUSE_TALK_VAE_TYPE", "sd-vae").strip() or "sd-vae"
    fps = os.getenv("MUSE_TALK_FPS", "25").strip()
    use_fp16 = os.getenv("MUSE_TALK_USE_FP16", "").strip().lower() in {"1", "true", "yes"}
    batch_size = os.getenv("MUSE_TALK_BATCH_SIZE", "").strip()
    extra_margin = os.getenv("MUSE_TALK_EXTRA_MARGIN", "").strip()
    audio_pad_left = os.getenv("MUSE_TALK_AUDIO_PAD_LEFT", "").strip()
    audio_pad_right = os.getenv("MUSE_TALK_AUDIO_PAD_RIGHT", "").strip()
    parsing_mode = os.getenv("MUSE_TALK_PARSING_MODE", "").strip()
    left_cheek_width = os.getenv("MUSE_TALK_LEFT_CHEEK_WIDTH", "").strip()
    right_cheek_width = os.getenv("MUSE_TALK_RIGHT_CHEEK_WIDTH", "").strip()
    timeout_sec = int(os.getenv("LIPSYNC_TIMEOUT_SEC", "600"))

    if not unet_model_path:
        candidate = muse_dir_path / ("models/musetalkV15/unet.pth" if version == "v15" else "models/musetalk/pytorch_model.bin")
        if candidate.exists():
            unet_model_path = str(candidate)
    if not unet_config_path:
        candidate = muse_dir_path / ("models/musetalkV15/musetalk.json" if version == "v15" else "models/musetalk/musetalk.json")
        if candidate.exists():
            unet_config_path = str(candidate)
    if not whisper_dir:
        candidate = muse_dir_path / "models/whisper"
        if candidate.exists():
            whisper_dir = str(candidate)

    if not unet_model_path or not unet_config_path:
        raise RuntimeError(
            "MuseTalk models not configured. Set MUSE_TALK_UNET_MODEL and MUSE_TALK_UNET_CONFIG in backend/.env"
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)

    task_id = uuid.uuid4().hex[:8]
    inference_config = output_path.parent / f"musetalk_task_{task_id}.yaml"
    inference_config.write_text(
        f'task_0:\n  video_path: "{image_path.as_posix()}"\n  audio_path: "{audio_path.as_posix()}"\n  result_name: "{output_path.name}"\n',
        encoding="utf-8",
    )

    cmd = [
        python_bin,
        "-m",
        "scripts.inference",
        "--inference_config",
        str(inference_config),
        "--result_dir",
        str(result_dir),
        "--unet_model_path",
        str(unet_model_path),
        "--unet_config",
        str(unet_config_path),
        "--whisper_dir",
        str(whisper_dir),
        "--version",
        version,
        "--vae_type",
        vae_type,
        "--fps",
        fps,
    ]
    if batch_size:
        cmd.extend(["--batch_size", batch_size])
    if extra_margin:
        cmd.extend(["--extra_margin", extra_margin])
    if audio_pad_left:
        cmd.extend(["--audio_padding_length_left", audio_pad_left])
    if audio_pad_right:
        cmd.extend(["--audio_padding_length_right", audio_pad_right])
    if parsing_mode:
        cmd.extend(["--parsing_mode", parsing_mode])
    if left_cheek_width:
        cmd.extend(["--left_cheek_width", left_cheek_width])
    if right_cheek_width:
        cmd.extend(["--right_cheek_width", right_cheek_width])
    if ffmpeg_path:
        cmd.extend(["--ffmpeg_path", ffmpeg_path])
    if use_fp16 and not _musetalk_has_cuda(python_bin):
        print("[lipsync] FP16 requested but CUDA not available. Disabling FP16.", flush=True)
        use_fp16 = False
    if use_fp16:
        cmd.append("--use_float16")

    print("[lipsync] MuseTalk start", flush=True)
    result = subprocess.run(
        cmd,
        cwd=str(muse_dir_path),
        capture_output=True,
        text=True,
        timeout=timeout_sec,
    )
    if result.returncode != 0:
        stderr_tail = (result.stderr or "").strip().splitlines()[-20:]
        stdout_tail = (result.stdout or "").strip().splitlines()[-20:]
        details = "\n".join(
            ["MuseTalk failed with exit code " + str(result.returncode), "--- stdout ---"]
            + stdout_tail
            + ["--- stderr ---"]
            + stderr_tail
        ).strip()
        raise RuntimeError(details)

    produced = Path(result_dir) / version / output_path.name
    if not produced.exists():
        stderr_tail = (result.stderr or "").strip().splitlines()[-20:]
        stdout_tail = (result.stdout or "").strip().splitlines()[-20:]
        details = "\n".join(
            ["MuseTalk did not produce output video.", "--- stdout ---"]
            + stdout_tail
            + ["--- stderr ---"]
            + stderr_tail
        ).strip()
        raise RuntimeError(details)

    if produced.resolve() != output_path.resolve():
        output_path.write_bytes(produced.read_bytes())
    print("[lipsync] MuseTalk done", flush=True)


def _musetalk_has_cuda(python_bin: str) -> bool:
    try:
        result = subprocess.run(
            [python_bin, "-c", "import torch; print(torch.cuda.is_available())"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        return result.returncode == 0 and result.stdout.strip().lower() == "true"
    except Exception:
        return False
