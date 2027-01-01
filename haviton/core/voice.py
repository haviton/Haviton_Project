"""Озвучення гри через ElevenLabs: репліки персонажів, кадри сценок і підсумки розділів стають mp3 у грі.

Кожен персонаж отримує свій голос (стабільно за ім'ям), сценки читає оповідач. Уже озвучене не генерується
вдруге (файл за хешем тексту й голосу), тож після нового кола витрачаються кредити лише на нові рядки.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from . import safe_io

LEVEL_JSON = Path("godot") / "haviton" / "level.json"
TTS_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_64"
MODEL = "eleven_multilingual_v2"            # говорить і українською, і англійською
# Стандартні голоси ElevenLabs (доступні кожному акаунту)
VOICES = ["pNInz6obpgDQGcFmaJgB", "EXAVITQu4vr4xnSDxMaL", "ErXwobaYiN019PkySvjV", "21m00Tcm4TlvDq8ikWAM",
          "TxGEqnHWrfWFTfGW9XjX", "VR6AewLTigWG4xSOukaG", "AZnzlk1XvdvUeBnXmlld", "yoZ06aMxZJJ28mfd3POQ"]
NARRATOR = "onwK4e9ZLuTAKqWW03F9"


def voice_for(name: str) -> str:
    return VOICES[int(hashlib.md5(name.encode("utf-8")).hexdigest(), 16) % len(VOICES)]


def _suffix(lang: str) -> str:
    return "_en" if lang == "en" else ""


def _said(lines: list, name: str) -> list[tuple[str, str]]:
    """Рядки розмови → (голос, текст). Рядок буває простим текстом або {who, text}: тоді говорить саме той, хто каже."""
    out = []
    for x in lines:
        who, text = (str(x.get("who") or name), str(x.get("text") or "")) if isinstance(x, dict) else (name, str(x))
        out.append((voice_for(who), text))
    return out


def _jobs(doc: dict, sfx: str) -> list[tuple[dict, str, list[tuple[str, str]], bool]]:
    """(словник, поле для шляхів, [(голос, текст)], список чи один файл) — що треба озвучити."""
    out = []
    for lv in doc.get("levels") or []:
        cs, ot = lv.get("cutscene" + sfx), lv.get("outro" + sfx)
        if isinstance(cs, list) and cs:
            out.append((lv, "cutscene_voice" + sfx, [(NARRATOR, str(x)) for x in cs], True))
        if isinstance(ot, str) and ot.strip():
            out.append((lv, "outro_voice" + sfx, [(NARRATOR, ot)], False))
        for o in lv.get("objects") or []:
            dl = o.get("dialog" + sfx) if o.get("role") == "npc" else None
            if isinstance(dl, list) and dl:
                out.append((o, "dialog_voice" + sfx, _said(dl, str(o.get("name", ""))), True))
        for st in lv.get("quest_steps") or []:          # розмови сцен: герой, суперник, друзі
            for key in ("before", "lines", "after") if isinstance(st, dict) and not sfx else ():
                if isinstance(st.get(key), list) and st[key]:
                    out.append((st, key + "_voice", _said(st[key], str(st.get("talk") or st.get("defeat") or "")), True))
    return out


def count_lines(root: Path, lang: str = "uk") -> int:
    try:
        doc = json.loads((Path(root) / LEVEL_JSON).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    return sum(len(x[2]) for x in _jobs(doc, _suffix(lang)))


def voice_game(root: Path, api_key: str, lang: str = "uk", progress=lambda _t: None, http=None) -> tuple[int, str]:
    """Озвучує всі репліки й сценки гри. Повертає (нових файлів, звіт)."""
    from ..connectors.generators import _http
    from ..connectors.library import add_credit
    http = http or _http
    root = Path(root)
    path = root / LEVEL_JSON
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0, "Гри ще немає — спершу агент має збудувати рівні"
    if lang == "en" and "_en" not in path.read_text(encoding="utf-8"):
        return 0, "Англійських текстів ще немає — спершу «Перекласти гру англійською»"
    jobs = _jobs(doc, _suffix(lang))
    if not jobs:
        return 0, "У грі немає реплік і сценок, які можна озвучити"
    vdir = root / "godot" / "assets" / "voice"
    vdir.mkdir(parents=True, exist_ok=True)
    total = sum(len(j[2]) for j in jobs)
    made = done = 0
    for d, key, texts, as_list in jobs:
        paths = []
        for voice, t in texts:
            done += 1
            name = hashlib.sha1(f"{voice}|{lang}|{t}".encode("utf-8")).hexdigest()[:14] + ".mp3"
            f = vdir / name
            if not f.exists():
                progress(f"Озвучую {done} з {total}: «{t[:40]}»")
                audio = http(TTS_URL.format(voice=voice), {"text": t[:900], "model_id": MODEL},
                             {"xi-api-key": api_key, "Accept": "audio/mpeg"}, timeout=120, raw=True)
                if not audio or len(audio) < 200:
                    raise RuntimeError("ElevenLabs повернув порожній звук")
                f.write_bytes(audio)
                made += 1
            paths.append(f"res://assets/voice/{name}")
        d[key] = paths if as_list else paths[0]
    if doc.get("levels"):
        doc["objects"] = doc["levels"][0].get("objects", [])
    safe_io.write_text(path, json.dumps(doc, ensure_ascii=False, indent=2))
    if made:
        add_credit(root, {"file": "godot/assets/voice/", "name": "Озвучення реплік і сценок",
                          "source": "ElevenLabs (згенеровано)", "url": "https://elevenlabs.io", "author": "haviton",
                          "license": "згенеровано — див. умови ElevenLabs"})
    return made, f"Озвучено: {total} рядків ({made} нових файлів, решта вже були)" + (" · англійська" if lang == "en" else "")
