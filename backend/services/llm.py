from __future__ import annotations

import base64
import os
from pathlib import Path

from openai import OpenAI


async def generate_answer(question: str, image_path: Path) -> str:
    provider = os.getenv("LLM_PROVIDER", "openai").lower()
    if provider == "openai":
        return await _openai_generate(question, image_path)

    raise RuntimeError("Unsupported LLM_PROVIDER. Set LLM_PROVIDER=openai.")


async def _openai_generate(question: str, image_path: Path) -> str:
    model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    image_url = _as_data_url(image_path)

    client = OpenAI()
    if not hasattr(client, "responses"):
        raise RuntimeError(
            "OpenAI SDK too old. Run: pip install -U openai (version 1.0+ required)."
        )
    response = client.responses.create(
        model=model,
        input=[
            {
                "role": "user",
                "content": [
                    {"type": "input_text", "text": question},
                    {"type": "input_image", "image_url": image_url},
                ],
            }
        ],
    )

    output_text = getattr(response, "output_text", "") or ""
    output_text = output_text.strip()
    if not output_text:
        raise RuntimeError("Empty response from OpenAI")
    return output_text


def _as_data_url(image_path: Path) -> str:
    suffix = image_path.suffix.lower()
    mime = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".gif": "image/gif",
    }.get(suffix, "image/png")
    image_b64 = base64.b64encode(image_path.read_bytes()).decode("utf-8")
    return f"data:{mime};base64,{image_b64}"
