from __future__ import annotations

import json
from pathlib import Path


VOWEL_OPEN = {
    "a": 1.0,
    "a:": 1.0,
    "A": 0.95,
    "A:": 0.95,
    "e": 0.7,
    "e:": 0.7,
    "E": 0.75,
    "E:": 0.75,
    "i": 0.45,
    "i:": 0.45,
    "I": 0.5,
    "I:": 0.5,
    "o": 0.8,
    "o:": 0.8,
    "O": 0.85,
    "O:": 0.85,
    "u": 0.4,
    "u:": 0.4,
    "U": 0.45,
    "U:": 0.45,
    "@": 0.55,
    "@:": 0.55,
    "3": 0.6,
    "3:": 0.6,
    "V": 0.65,
    "aI": 0.85,
    "aU": 0.9,
    "OI": 0.8,
    "eI": 0.7,
    "oU": 0.7,
}

FRONT_VOWELS = {"i", "i:", "I", "I:", "e", "e:", "E", "E:", "aI", "eI"}
BACK_VOWELS = {"u", "u:", "U", "U:", "o", "o:", "O", "O:", "a", "a:", "A", "A:", "aU", "oU"}


def parse_pho(pho_path: Path) -> list[dict]:
    events: list[dict] = []
    current_ms = 0.0

    for raw in pho_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith(";"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        phoneme = parts[0]
        try:
            duration_ms = float(parts[1])
        except ValueError:
            continue

        start_ms = current_ms
        end_ms = current_ms + max(duration_ms, 1.0)
        current_ms = end_ms

        if phoneme in {"_", "pau", "sil"}:
            open_y = 0.0
            form = 0.0
        else:
            open_y = VOWEL_OPEN.get(phoneme, 0.2)
            if phoneme in FRONT_VOWELS:
                form = 0.6
            elif phoneme in BACK_VOWELS:
                form = -0.4
            else:
                form = 0.0

        events.append(
            {
                "phoneme": phoneme,
                "start": round(start_ms / 1000.0, 4),
                "end": round(end_ms / 1000.0, 4),
                "open": float(open_y),
                "form": float(form),
            }
        )

    return events


def write_visemes(pho_path: Path, output_json: Path) -> Path:
    events = parse_pho(pho_path)
    payload = {
        "phonemes": events,
        "duration": events[-1]["end"] if events else 0.0,
    }
    output_json.write_text(json.dumps(payload), encoding="utf-8")
    return output_json


def write_visemes_from_phonemes(
    phonemes: list[str],
    output_json: Path,
    total_duration: float,
) -> Path:
    if not phonemes:
        payload = {"phonemes": [], "duration": 0.0}
        output_json.write_text(json.dumps(payload), encoding="utf-8")
        return output_json

    weights: list[float] = []
    for ph in phonemes:
        ph_clean = ph.replace("'", "")
        weights.append(1.8 if ph_clean in VOWEL_OPEN else 1.0)

    weight_sum = sum(weights) or 1.0
    current = 0.0
    events: list[dict] = []
    for ph, w in zip(phonemes, weights):
        duration = total_duration * (w / weight_sum)
        start = current
        end = current + duration
        current = end

        ph_clean = ph.replace("'", "")
        if ph_clean in {"_", "pau", "sil"}:
            open_y = 0.0
            form = 0.0
        else:
            open_y = VOWEL_OPEN.get(ph_clean, 0.2)
            if ph_clean in FRONT_VOWELS:
                form = 0.6
            elif ph_clean in BACK_VOWELS:
                form = -0.4
            else:
                form = 0.0

        events.append(
            {
                "phoneme": ph_clean,
                "start": round(start, 4),
                "end": round(end, 4),
                "open": float(open_y),
                "form": float(form),
            }
        )

    payload = {"phonemes": events, "duration": round(total_duration, 4)}
    output_json.write_text(json.dumps(payload), encoding="utf-8")
    return output_json
