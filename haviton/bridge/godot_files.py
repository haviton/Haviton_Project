"""Файли Godot-проєкту, які потрібні для живого зв'язку: project.godot (якщо немає) і переглядач Haviton."""

from __future__ import annotations

from pathlib import Path

HERE = Path(__file__).parent
VIEWER_SCENE = "res://haviton/viewer.tscn"
GAME_SCENE = "res://haviton/game.tscn"

VIEWER_TSCN = """[gd_scene load_steps=2 format=3]

[ext_resource type="Script" path="res://haviton/viewer.gd" id="1_viewer"]

[node name="HavitonViewer" type="Node3D"]
script = ExtResource("1_viewer")
"""


GAME_TSCN = VIEWER_TSCN.replace("viewer.gd", "game.gd").replace("1_viewer", "1_game").replace(
    "HavitonViewer", "HavitonGame")


# Голос системи: у Windows Godot 4.7 падає ще на старті (winrt::hresult_error, код 3), якщо голосова служба
# комп'ютера відповідає помилкою, — і не відкриваються ні сцена, ні готова гра. Тому лише на Mac;
# у Windows звучать згенеровані файли озвучення.
TTS = "general/text_to_speech=false\ngeneral/text_to_speech.macos=true"


def project_godot(name: str) -> str:
    safe = name.replace('"', "'")
    return f"""; Godot-проєкт гри, створений станцією Haviton.
config_version=5

[application]

config/name="{safe}"
run/main_scene="res://haviton/game.tscn"
config/features=PackedStringArray("4.3", "Forward Plus")

[display]

window/size/viewport_width=1280
window/size/viewport_height=720

[rendering]

; Повний режим (Forward+) — світло, тіні, обʼємне затінення, сяйво. На слабкій відеокарті
; без Vulkan Godot сам відкотиться на простий режим (gl_compatibility), гра не впаде.
renderer/rendering_method="forward_plus"
renderer/rendering_method.mobile="gl_compatibility"
textures/default_filters/anisotropic_filtering_level=4
lights_and_shadows/directional_shadow/size=4096
lights_and_shadows/directional_shadow/soft_shadow_filter_quality=3
anti_aliasing/quality/msaa_3d=2
anti_aliasing/quality/screen_space_aa=1

[audio]

{TTS}
"""


def ensure_viewer(godot_dir: Path, game_name: str) -> Path:
    """Готує папку Godot-проєкту гри до живого зв'язку. Повертає шлях до папки."""
    godot_dir = Path(godot_dir)
    godot_dir.mkdir(parents=True, exist_ok=True)
    proj = godot_dir / "project.godot"
    text = proj.read_text(encoding="utf-8") if proj.exists() else ""
    # перегенеровуємо, доки рядок рушія не стане повним режимом — щоб наявні ігри теж отримали
    # Forward+ і нове світло (ім'я гри беремо зі старого файлу, якщо воно там є)
    if "config_version" not in text or "forward_plus" not in text:
        name = game_name
        for line in text.splitlines():
            if line.startswith("config/name="):
                name = line.split("=", 1)[1].strip().strip('"') or game_name
                break
        proj.write_text(project_godot(name), encoding="utf-8")
    hv = godot_dir / "haviton"
    hv.mkdir(exist_ok=True)
    (hv / "viewer.gd").write_text((HERE / "viewer.gd").read_text(encoding="utf-8"), encoding="utf-8")
    (hv / "viewer.tscn").write_text(VIEWER_TSCN, encoding="utf-8")
    (hv / "game.gd").write_text((HERE / "game.gd").read_text(encoding="utf-8"), encoding="utf-8")
    (hv / "props.gd").write_text((HERE / "props.gd").read_text(encoding="utf-8"), encoding="utf-8")
    (hv / "world.gd").write_text((HERE / "world.gd").read_text(encoding="utf-8"), encoding="utf-8")
    (hv / "dress.gd").write_text((HERE / "dress.gd").read_text(encoding="utf-8"), encoding="utf-8")
    (hv / "events.gd").write_text((HERE / "events.gd").read_text(encoding="utf-8"), encoding="utf-8")
    (hv / "director.gd").write_text((HERE / "director.gd").read_text(encoding="utf-8"), encoding="utf-8")
    (hv / "ride_models.gd").write_text((HERE / "ride_models.gd").read_text(encoding="utf-8"), encoding="utf-8")
    (hv / "extras.gd").write_text((HERE / "extras.gd").read_text(encoding="utf-8"), encoding="utf-8")
    (hv / "house.gd").write_text((HERE / "house.gd").read_text(encoding="utf-8"), encoding="utf-8")
    kit = hv / "kit"                                 # виліплені фігури, листя, шум землі — двійкові файли
    kit.mkdir(exist_ok=True)
    for f in sorted((HERE / "kit").glob("*")):
        dst = kit / f.name
        if not dst.exists() or dst.stat().st_size != f.stat().st_size or dst.read_bytes() != f.read_bytes():
            dst.write_bytes(f.read_bytes())
    from ..core.casting import recast_file            # хата, тин, криниця, дід, вовк… — власними фігурами гри
    recast_file(godot_dir)
    (hv / "game.tscn").write_text(GAME_TSCN, encoding="utf-8")
    if "run/main_scene" not in proj.read_text(encoding="utf-8"):
        text = proj.read_text(encoding="utf-8").replace(
            "[application]\n", '[application]\n\nrun/main_scene="res://haviton/game.tscn"\n', 1)
        proj.write_text(text, encoding="utf-8")
    text = proj.read_text(encoding="utf-8")
    if "general/text_to_speech=true" in text:       # ігри версій 129–132: через це Godot падав у Windows
        proj.write_text(text.replace("general/text_to_speech=true", TTS), encoding="utf-8")
    elif "general/text_to_speech" not in text:
        line = TTS + "\n"
        text = (text.replace("[audio]\n", "[audio]\n\n" + line, 1) if "[audio]\n" in text
                else text.rstrip("\n") + "\n\n[audio]\n\n" + line)
        proj.write_text(text, encoding="utf-8")
    (hv / ".gdignore").unlink(missing_ok=True)
    return godot_dir
