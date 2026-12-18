"""Роз'єми, що раніше були «Незабаром»: Tripo (текст → 3D), OpenAI Images і Stability AI (текстури),
Blender (переведення FBX/OBJ у glTF і спрощення важких моделей на вашому ПК).

Ключі — власні ключі людини; оплата — напряму сервісу. Blender безкоштовний і працює локально.
"""

from __future__ import annotations

import base64
import glob
import os
import shutil
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from ..core import proc
from ..core.connector import FREE, FREEMIUM, PAID, CheckResult, Connector, Kind, Setting, Status
from .generators import _http, _slug
from .library import USER_AGENT, add_credit

TEXTURE_HINT = ", seamless tileable texture, top-down flat lighting, no shadows, no text"


def _ready_with_key(conn: Connector, hint: str) -> CheckResult:
    if not conn.enabled:
        return CheckResult(Status.OFF, "Вимкнено в каталозі роз'ємів")
    if not conn.value("api_key"):
        return CheckResult(Status.NOT_CONFIGURED, hint)
    return CheckResult(Status.READY, "Ключ є")


def _save(project_root: Path, sub: str, name: str, data: bytes, credit: dict) -> Path:
    dest = Path(project_root) / "assets" / sub / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    add_credit(project_root, {"file": str(dest.relative_to(project_root)).replace("\\", "/"), **credit})
    return dest


# ------------------------------------------------------------------ Tripo: текст → 3D
@dataclass
class TripoConnector(Connector):
    id: str = "tripo"
    name: str = "Tripo"
    kind: Kind = Kind.MODELS_3D
    description: str = "Генерація 3D-моделей і персонажів з тексту: опишіть — отримайте модель .glb з текстурами."
    capabilities: list[str] = field(default_factory=lambda: ["текст → 3D", "персонажі"])
    icon: str = "🔺"
    pricing: str = FREEMIUM
    website: str = "https://www.tripo3d.ai"
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("api_key", "Ключ API Tripo", secret=True),
    ])
    GENERATES = "models"
    API = "https://api.tripo3d.ai/v2/openapi"

    def check(self) -> CheckResult:
        return _ready_with_key(self, "Вставте ключ Tripo (platform.tripo3d.ai → API keys)")

    def generate(self, prompt: str, project_root: Path, progress=lambda _t: None, poll: float = 5.0,
                 **_kw) -> list[Path]:
        key = self.value("api_key")
        if not key:
            raise RuntimeError("вставте ключ Tripo у налаштуваннях роз'єму")
        auth = {"Authorization": f"Bearer {key}"}
        task = _http(f"{self.API}/task", {"type": "text_to_model", "prompt": prompt[:1000]}, auth)
        if task.get("code", 0) != 0:
            raise RuntimeError(f"Tripo не прийняв завдання: {task.get('message', task)}")
        tid = (task.get("data") or {}).get("task_id")
        if not tid:
            raise RuntimeError("Tripo не повернув номер завдання")
        progress(f"Tripo прийняв завдання {tid}, генерую…")
        started = time.monotonic()
        while True:
            time.sleep(poll)
            data = _http(f"{self.API}/task/{tid}", headers=auth).get("data") or {}
            st = str(data.get("status", ""))
            progress(f"Tripo: {st} {data.get('progress', '')}%".strip())
            if st == "success":
                break
            if st in ("failed", "cancelled", "banned", "expired", "unknown"):
                raise RuntimeError(f"Tripo не зміг згенерувати модель ({st})")
            if time.monotonic() - started > 900:
                raise RuntimeError("Tripo генерує надто довго (понад 15 хв)")
        out = data.get("output") or {}
        url = out.get("pbr_model") or out.get("model") or out.get("base_model")
        if not url:
            raise RuntimeError("Tripo не повернув файл моделі")
        name = _slug(prompt)
        return [_save(project_root, f"models/{name}", f"{name}.glb", _http(url, timeout=300, raw=True),
                      {"name": prompt[:80], "source": "Tripo (згенеровано)", "url": self.website,
                       "author": "haviton", "license": "згенеровано — див. умови Tripo"})]


# ------------------------------------------------------------------ OpenAI Images: текст → текстура
@dataclass
class OpenAIImagesConnector(Connector):
    id: str = "openai_images"
    name: str = "OpenAI Images"
    kind: Kind = Kind.GRAPHICS
    description: str = "Генерація зображень: безшовні текстури для землі, стін, ящиків, а також концепт-арт."
    capabilities: list[str] = field(default_factory=lambda: ["текстури", "картинки"])
    icon: str = "🖼"
    pricing: str = PAID
    website: str = "https://platform.openai.com"
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("api_key", "Ключ API OpenAI", secret=True),
        Setting("model", "Модель", default="gpt-image-1"),
        Setting("size", "Розмір", default="1024x1024"),
    ])
    GENERATES = "textures"

    def check(self) -> CheckResult:
        return _ready_with_key(self, "Вставте ключ OpenAI (platform.openai.com → API keys)")

    def generate(self, prompt: str, project_root: Path, progress=lambda _t: None, texture: bool = True,
                 **_kw) -> list[Path]:
        key = self.value("api_key")
        if not key:
            raise RuntimeError("вставте ключ OpenAI у налаштуваннях роз'єму")
        progress("OpenAI малює зображення…")
        data = _http("https://api.openai.com/v1/images/generations",
                     {"model": self.value("model") or "gpt-image-1",
                      "prompt": (prompt + (TEXTURE_HINT if texture else ""))[:3000],
                      "size": self.value("size") or "1024x1024", "n": 1},
                     {"Authorization": f"Bearer {key}"}, timeout=300)
        item = (data.get("data") or [{}])[0]
        if item.get("b64_json"):
            png = base64.b64decode(item["b64_json"])
        elif item.get("url"):
            png = _http(item["url"], timeout=120, raw=True)
        else:
            raise RuntimeError("OpenAI не повернув зображення")
        name = _slug(prompt)
        return [_save(project_root, f"textures/{name}", f"{name}.png", png,
                      {"name": prompt[:80], "source": "OpenAI Images (згенеровано)", "url": self.website,
                       "author": "haviton", "license": "згенеровано — див. умови OpenAI"})]


# ------------------------------------------------------------------ Stability AI: текст → текстура
def _multipart(fields: dict) -> tuple[bytes, str]:
    boundary = "----haviton" + uuid.uuid4().hex
    out = b""
    for k, v in fields.items():
        out += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n").encode("utf-8")
    out += f"--{boundary}--\r\n".encode("utf-8")
    return out, f"multipart/form-data; boundary={boundary}"


def _post_form(url: str, fields: dict, headers: dict, timeout: int = 180) -> bytes:
    body, ctype = _multipart(fields)
    req = Request(url, data=body, method="POST",
                  headers={"User-Agent": USER_AGENT, "Content-Type": ctype, **headers})
    try:
        with urlopen(req, timeout=timeout) as resp:  # noqa: S310 — фіксована адреса сервісу
            return resp.read()
    except HTTPError as exc:
        if exc.code in (401, 403):
            raise RuntimeError("ключ не прийнято — перевірте його в налаштуваннях роз'єму") from exc
        if exc.code == 402:
            raise RuntimeError("недостатньо кредитів на рахунку сервісу") from exc
        raise RuntimeError(f"сервіс відповів помилкою {exc.code}: {exc.read().decode('utf-8', 'replace')[:300]}") from exc


@dataclass
class StabilityConnector(Connector):
    id: str = "stability"
    name: str = "Stability AI"
    kind: Kind = Kind.GRAPHICS
    description: str = "Генерація зображень і безшовних текстур (Stable Image Core)."
    capabilities: list[str] = field(default_factory=lambda: ["текстури", "картинки"])
    icon: str = "🎨"
    pricing: str = PAID
    website: str = "https://stability.ai"
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("api_key", "Ключ API Stability", secret=True),
    ])
    GENERATES = "textures"

    def check(self) -> CheckResult:
        return _ready_with_key(self, "Вставте ключ Stability (platform.stability.ai → API keys)")

    def generate(self, prompt: str, project_root: Path, progress=lambda _t: None, texture: bool = True,
                 **_kw) -> list[Path]:
        key = self.value("api_key")
        if not key:
            raise RuntimeError("вставте ключ Stability у налаштуваннях роз'єму")
        progress("Stability малює зображення…")
        png = _post_form("https://api.stability.ai/v2beta/stable-image/generate/core",
                         {"prompt": (prompt + (TEXTURE_HINT if texture else ""))[:2000], "output_format": "png",
                          "aspect_ratio": "1:1"},
                         {"Authorization": f"Bearer {key}", "Accept": "image/*"})
        if not png.startswith(b"\x89PNG"):
            raise RuntimeError("Stability повернув не зображення")
        name = _slug(prompt)
        return [_save(project_root, f"textures/{name}", f"{name}.png", png,
                      {"name": prompt[:80], "source": "Stability AI (згенеровано)", "url": self.website,
                       "author": "haviton", "license": "згенеровано — див. умови Stability AI"})]


# ------------------------------------------------------------------ Blender: конвертація й оптимізація
BLENDER_SCRIPT = r'''
import bpy, sys
args = sys.argv[sys.argv.index("--") + 1:]
src, dst, ratio = args[0], args[1], float(args[2])
bpy.ops.wm.read_factory_settings(use_empty=True)
low = src.lower()
if low.endswith((".glb", ".gltf")):
    bpy.ops.import_scene.gltf(filepath=src)
elif low.endswith(".fbx"):
    bpy.ops.import_scene.fbx(filepath=src)
elif low.endswith(".obj"):
    if hasattr(bpy.ops.wm, "obj_import"):
        bpy.ops.wm.obj_import(filepath=src)
    else:
        bpy.ops.import_scene.obj(filepath=src)
tris = 0
for ob in bpy.context.scene.objects:
    if ob.type == "MESH":
        tris += sum(len(p.vertices) - 2 for p in ob.data.polygons)
        if ratio < 0.999:
            m = ob.modifiers.new("HavitonDecimate", "DECIMATE")
            m.ratio = ratio
print("HAVITON_TRIS_BEFORE", tris)
bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", export_apply=True)
print("HAVITON_BLENDER_OK")
'''


@dataclass
class BlenderConnector(Connector):
    id: str = "blender"
    name: str = "Blender"
    kind: Kind = Kind.MODELS_3D
    description: str = ("Безкоштовна програма на вашому ПК. Майстерня: агент сам будує в Blender моделі світу "
                        "(хати, криниці, паркани, меблі, дерева) в одному стилі гри. Ще переводить моделі FBX і OBJ "
                        "у формат гри (.glb) і спрощує надто важкі.")
    capabilities: list[str] = field(default_factory=lambda: ["Майстерня моделей світу", "FBX/OBJ → glTF",
                                                             "спрощення моделей"])
    icon: str = "🟠"
    pricing: str = FREE
    website: str = "https://www.blender.org"
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("blender_path", "Шлях до blender.exe", default=""),
        Setting("max_triangles", "Найбільше трикутників у моделі", default="50000"),
        Setting("workshop", "Майстерня: агент будує моделі світу (так / ні)", default="так"),
    ])

    def find(self) -> str:
        p = self.value("blender_path").strip()
        if p and Path(p).is_file():
            return p
        found = shutil.which("blender")
        if found:
            return found
        for pattern in (r"C:\Program Files\Blender Foundation\Blender*\blender.exe",
                        os.path.expanduser(r"~\AppData\Local\Programs\Blender Foundation\Blender*\blender.exe"),
                        "/Applications/Blender.app/Contents/MacOS/Blender"):
            hits = sorted(glob.glob(pattern))
            if hits:
                return hits[-1]
        return ""

    def check(self) -> CheckResult:
        if not self.enabled:
            return CheckResult(Status.OFF, "Вимкнено в каталозі роз'ємів")
        exe = self.find()
        if not exe:
            return CheckResult(Status.NOT_CONFIGURED, "Blender не знайдено — встановіть з blender.org або вкажіть шлях")
        return CheckResult(Status.READY, f"Blender: {exe}")

    def candidates(self, project_root: Path) -> list[Path]:
        models = Path(project_root) / "assets" / "models"
        if not models.exists():
            return []
        out = []
        for p in sorted(models.rglob("*")):
            ext = p.suffix.lower()
            if ext in (".fbx", ".obj") and not p.with_suffix(".glb").exists():
                out.append(p)          # гра читає лише glTF — FBX/OBJ треба перевести
            elif ext in (".glb", ".gltf") and "_opt" not in p.stem and not p.with_name(p.stem + "_opt.glb").exists():
                size = p.stat().st_size
                if ext == ".gltf":      # у .gltf геометрія лежить окремими .bin поруч
                    size += sum(b.stat().st_size for b in p.parent.glob("*.bin"))
                if size > 8_000_000:
                    out.append(p)      # важка модель — спрощуємо
        return out

    def process(self, project_root: Path, progress=lambda _t: None) -> list[Path]:
        exe = self.find()
        if not exe:
            raise RuntimeError("Blender не знайдено — встановіть з blender.org або вкажіть шлях у роз'ємі")
        script = Path(project_root) / "logs" / "haviton_blender.py"
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text(BLENDER_SCRIPT, encoding="utf-8")
        try:
            limit = max(int(self.value("max_triangles") or 50000), 1000)
        except ValueError:
            limit = 50000
        done = []
        for src in self.candidates(project_root):
            heavy = src.suffix.lower() in (".glb", ".gltf")
            dst = src.with_name(src.stem + ("_opt" if heavy else "") + ".glb")
            ratio = 1.0
            if heavy:          # спершу дізнаємося кількість трикутників, потім спрощуємо до межі
                rc, out = proc.run([exe, "--background", "--python", str(script), "--", str(src), str(dst), "1.0"],
                                   timeout=600)
                tris = next((int(x.split()[-1]) for x in out.splitlines() if x.startswith("HAVITON_TRIS_BEFORE")), 0)
                if tris <= limit:
                    dst.unlink(missing_ok=True)
                    continue
                ratio = max(limit / tris, 0.02)
            progress(f"Blender: {src.name} → {dst.name}" + (f" (спрощення до {ratio:.0%})" if ratio < 1 else ""))
            rc, out = proc.run([exe, "--background", "--python", str(script), "--", str(src), str(dst), str(ratio)],
                               timeout=900)
            if "HAVITON_BLENDER_OK" not in out or not dst.exists():
                raise RuntimeError(f"Blender не обробив {src.name}: " + " ".join(out.strip().splitlines()[-3:])[:300])
            done.append(dst)
        return done


def maker_connectors() -> list[Connector]:
    return [TripoConnector(), BlenderConnector(), OpenAIImagesConnector(), StabilityConnector()]
