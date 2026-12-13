"""Компілятор гри: Godot-проєкт → Гра.exe (+ .pck) → інсталятор Inno Setup з номером версії.

Кроки:
  1. Godot (PCKPacker) пакує файли проєкту в <Гра>.pck — без редактора й без шаблонів експорту
  2. <Гра>.exe — рушій Godot; пакет з такою ж назвою поруч він підхоплює сам
  3. перевірка: пакет гри запускається з автотестом (бот має дійти до мети)
  4. ISCC (Inno Setup) → <Гра>_Setup_<версія>.exe
"""

from __future__ import annotations

import datetime as dt
import glob
import json
import sys
import os
import re
import shutil
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from ..core.connector import FREE, CheckResult, Connector, Kind, Setting, Status
from ..core import safe_io

PRESET = "Windows Desktop"

# Скрипт для Godot: складає .pck з переліку файлів (рядки «res://шлях<TAB>справжній шлях»).
PACKER_GD = """extends SceneTree


func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var lst := FileAccess.open(args[0], FileAccess.READ)
	var packer := PCKPacker.new()
	var err := packer.pck_start(args[1])
	if err != OK:
		print("HAVITON_PACK_FAIL pck_start ", err)
		quit(1)
		return
	var n := 0
	while not lst.eof_reached():
		var line := lst.get_line().strip_edges()
		if line.is_empty():
			continue
		var parts := line.split("\\t")
		if packer.add_file(parts[0], parts[1]) == OK:
			n += 1
		else:
			print("HAVITON_PACK_SKIP ", parts[0])
	packer.flush()
	print("HAVITON_PACK_OK ", n)
	quit(0)
"""
INCLUDE = "*.json, *.gltf, *.glb, *.bin, *.png, *.jpg, *.jpeg, *.webp, *.ogg, *.mp3, *.wav, *.txt"


def _run(args, cwd=None, timeout=600):
    from ..core import proc
    return proc.run([str(a) for a in args], cwd=cwd, timeout=timeout)


def safe_name(title: str) -> str:
    # коротко: назва повторюється в шляху тричі, а Windows обмежує шлях ~260 символами
    name = re.sub(r"[^\w\- ]+", "", title, flags=re.UNICODE).strip().replace(" ", "_")[:32].strip("_-")
    return name or "Game"


def export_presets(title: str) -> str:
    return f"""[preset.0]

name="{PRESET}"
platform="Windows Desktop"
runnable=true
dedicated_server=false
custom_features=""
export_filter="all_resources"
include_filter="{INCLUDE}"
exclude_filter="haviton/scene.json"
export_path=""
encryption_include_filters=""
encryption_exclude_filters=""
encrypt_pck=false
encrypt_directory=false

[preset.0.options]

custom_template/debug=""
custom_template/release=""
binary_format/embed_pck=false
application/product_name="{title}"
"""


# Куди класти зібрані ігри, якщо людина не вибрала іншу теку (на Windows)
DEFAULT_OUTPUT = r"C:\Мої ігри" if sys.platform == "win32" else ""

@dataclass
class CompilerConnector(Connector):
    id: str = "compiler"
    name: str = "Компілятор гри"
    kind: Kind = Kind.COMPILER
    description: str = ("Пакує гру в .exe з рушієм Godot і збирає інсталятор для Windows з номером версії. "
                        "Потрібен лише Inno Setup (безкоштовний); шаблони експорту Godot не потрібні.")
    capabilities: list[str] = field(default_factory=lambda: ["експорт .exe", "інсталятор", "номер версії"])
    icon: str = "🏗"
    pricing: str = FREE
    website: str = "https://jrsoftware.org/isinfo.php"
    default_on: bool = True
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("iscc_path", "Inno Setup (ISCC.exe)", is_path=True,
                default=r"C:\Program Files\Inno Setup 7\ISCC.exe"),
        Setting("templates_dir", "Папка шаблонів експорту Godot (порожньо — шукати автоматично)", is_folder=True),
        Setting("publisher", "Автор гри (для інсталятора)", default="haviton"),
        Setting("output_dir", "Тека для готових ігор (типово C:\\Мої ігри)", is_folder=True,
                default=DEFAULT_OUTPUT),
    ])

    def is_configured(self) -> bool:
        return True

    # ---------------------------------------------------------------- пошук інструментів
    def find_iscc(self) -> str:
        p = self.value("iscc_path")
        if p and Path(p).is_file():
            return p
        for pattern in (r"C:\Program Files*\Inno Setup*\ISCC.exe",):
            found = sorted(glob.glob(pattern), reverse=True)
            if found:
                return found[0]
        return shutil.which("iscc") or ""

    def find_template(self, godot_version: str) -> str:
        """Шаблон запуску гри windows_release_x86_64.exe для цієї версії Godot."""
        base = self.value("templates_dir")
        dirs = [base] if base else []
        ver = ".".join(godot_version.split(".")[:4]) if godot_version else ""   # 4.7.2.stable
        for root in (os.environ.get("APPDATA", ""), str(Path.home() / "AppData" / "Roaming"),
                     str(Path.home() / ".local" / "share")):
            if root:
                dirs += [str(Path(root) / "Godot" / "export_templates" / ver)]
                dirs += sorted(glob.glob(str(Path(root) / "Godot" / "export_templates" / "*")), reverse=True)
        for d in dirs:
            for name in ("windows_release_x86_64.exe", "windows_debug_x86_64.exe"):
                f = Path(d) / name
                if f.is_file():
                    return str(f)
        return ""

    def check(self) -> CheckResult:
        if not self.enabled:
            return CheckResult(Status.OFF, "Вимкнено в каталозі роз'ємів")
        if not self.find_iscc():
            return CheckResult(Status.NOT_CONFIGURED, "Inno Setup не знайдено — встановіть з jrsoftware.org")
        return CheckResult(Status.READY, "Inno Setup знайдено")

    # ---------------------------------------------------------------- збирання
    def build(self, project_root: Path, godot_exe: str, title: str, log=print, info: dict | None = None) -> dict:
        """Повертає {"ok", "exe", "installer", "version", "report"}."""
        root = Path(project_root)
        godot_dir = root / "godot"
        from ..bridge.godot_files import ensure_viewer
        ensure_viewer(godot_dir, title)
        if not (godot_dir / "haviton" / "level.json").exists():
            return {"ok": False, "report": "Рівня ще немає — спершу агент має збудувати гру"}
        if not godot_exe or not Path(godot_exe).is_file():
            return {"ok": False, "report": "Не знайдено Godot — вкажіть шлях у роз'ємі «Рушій Godot»"}
        gui_exe = godot_exe.replace("_console.exe", ".exe")
        if not Path(gui_exe).is_file():
            gui_exe = godot_exe

        # номер версії гри: порядковий номер збірки + дата ДДММРРРР
        meta_path = root / "haviton.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        n = int(meta.get("builds", 0)) + 1
        version = f"{n:02d}{dt.date.today():%d%m%Y}"
        name = safe_name(title)
        custom = str(self.value("output_dir") or "").strip() or DEFAULT_OUTPUT
        out_base = Path(custom).expanduser() if custom else root / "builds"
        try:
            out_base.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            return {"ok": False, "report": f"Не вдалося створити теку для готових ігор {out_base}: {exc}"}
        out_dir = out_base / f"{name}_{version}"
        game_dir = out_dir / name
        if out_dir.exists():
            shutil.rmtree(out_dir, ignore_errors=True)
        game_dir.mkdir(parents=True, exist_ok=True)

        # Значок гри: вікно гри, ярлики й інсталятор (власний godot/icon.png людини не чіпаємо)
        from ..core import game_icon
        ico = game_dir / "game.ico"
        game_icon.ensure(godot_dir, title, ico)
        proj = godot_dir / "project.godot"
        proj.write_text(game_icon.project_settings(proj.read_text(encoding="utf-8")), encoding="utf-8")

        # Пакет гри складає сам Godot (клас PCKPacker) з файлів проєкту — без редактора й без шаблонів експорту.
        # <Гра>.exe — рушій Godot; поруч <Гра>.pck: Godot сам підхоплює пакет з такою ж назвою.
        files = []
        for f in sorted(godot_dir.rglob("*")):
            rel = f.relative_to(godot_dir).as_posix()
            if f.is_file() and not rel.startswith((".godot/", ".import/")) and rel != "export_presets.cfg" \
                    and not f.suffix.lower() in (".tmp", ".log", ".import"):
                files.append(f"res://{rel}\t{f.resolve().as_posix()}")
        lst = out_dir / "files.txt"
        lst.write_text("\n".join(files), encoding="utf-8")
        packer = out_dir / "pack.gd"
        packer.write_text(PACKER_GD, encoding="utf-8")
        pck = game_dir / f"{name}.pck"
        log(f"1/4 Пакую файли гри ({len(files)})…")
        code, out = _run([godot_exe, "--headless", "--script", packer.as_posix(), "--", lst.as_posix(), pck.as_posix()],
                         timeout=180)
        if not pck.exists():
            return {"ok": False, "report": "Godot не створив пакет гри: " + " ".join(out.strip().splitlines()[-4:])[:400]}
        log(f"1/4 Пакет гри: {pck.name} ({pck.stat().st_size / 1e6:.1f} МБ)")

        exe = game_dir / f"{name}.exe"
        shutil.copy2(gui_exe, exe)
        log(f"2/4 Запуск гри: {exe.name} (рушій Godot) + {pck.name}")

        try:
            n_levels = max(1, len(json.loads((godot_dir / "haviton" / "level.json").read_text(encoding="utf-8"))
                                  .get("levels") or [1]))
        except (OSError, ValueError, AttributeError):
            n_levels = 1
        limit = min(60 + 30 * n_levels, 1800)       # бот проходить усі рівні підряд, до 20 с на кожен
        log(f"2/4 Перевіряю зібрану гру: бот проходить {n_levels} рівн. (до {limit // 60} хв)")
        code, out = _run([godot_exe, "--headless", "--main-pack", str(pck), "--", "--haviton-autotest"], timeout=limit)
        line = next((ln for ln in out.splitlines() if "HAVITON_AUTOTEST_" in ln), "")
        if "HAVITON_AUTOTEST_OK" not in line:
            if code == 124 and not line:
                return {"ok": False, "report": f"Зібрана гра не завершила перевірку за {limit} с — спробуйте ще раз "
                                               "або напишіть агенту, що рівні задовгі"}
            tail = " ".join(out.strip().splitlines()[-3:])[:300]
            return {"ok": False, "report": "Зібрана гра не пройшла перевірку: " + (line or tail or f"код {code}")}
        log("3/4 Зібрана гра запускається, автотест пройдено")
        credits = root / "assets" / "credits.json"
        if credits.exists():
            shutil.copy2(credits, game_dir / "credits.json")

        iscc = self.find_iscc()
        installer = ""
        if iscc:
            iss = out_dir / "installer.iss"
            iss.write_text(self._iss(title, name, version, game_dir, out_dir, info), encoding="utf-8-sig")
            code, out = _run([iscc, str(iss)], cwd=str(out_dir), timeout=900)
            found = sorted(out_dir.glob(f"{name}_Setup_{version}.exe"))
            if found:
                installer = str(found[0])
                log(f"4/4 Інсталятор: {found[0].name} ({found[0].stat().st_size / 1e6:.1f} МБ)")
            else:
                log("4/4 Inno Setup не створив інсталятор: " + " ".join(out.strip().splitlines()[-3:])[:300])
        else:
            log("4/4 Inno Setup не знайдено — є лише папка з грою, без інсталятора")

        meta["builds"] = n
        meta.setdefault("build_history", []).append({"version": version, "date": dt.datetime.now().isoformat(timespec="seconds"),
                                                     "exe": _rel(exe, root),
                                                     "installer": _rel(Path(installer), root) if installer else ""})
        safe_io.write_json(meta_path, meta, backup=True)
        return {"ok": True, "exe": str(exe), "installer": installer, "version": version, "folder": str(out_dir),
                "report": f"Гру зібрано: версія {version}" + (" · є інсталятор" if installer else "")}

    def _iss(self, title: str, name: str, version: str, game_dir: Path, out_dir: Path, info: dict | None = None) -> str:
        app_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"haviton-game:{name}")).upper()
        info = info or {}
        clean = lambda t: str(t).replace('"', "'").replace("\n", " ").replace("{", "(").replace("}", ")")  # noqa: E731
        publisher = clean(info.get("owner") or self.value("publisher") or "haviton")
        extra = f"AppCopyright=© {clean(info.get('year', ''))} {publisher}. {clean(info.get('rights', ''))}\n".strip() + "\n"
        if info.get("site"):
            extra += f"AppPublisherURL={clean(info['site'])}\nAppSupportURL={clean(info['site'])}\n"
        return f"""; Інсталятор гри «{title}», створений станцією Haviton
[Setup]
AppId={{{{{app_id}}}
AppName={title}
AppVersion={version}
AppVerName={title} {version}
AppPublisher={publisher}
{extra}DefaultDirName={{autopf}}\\{name}
DefaultGroupName={title}
OutputDir={out_dir}
OutputBaseFilename={name}_Setup_{version}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={{app}}\\game.ico
SetupIconFile={game_dir}\\game.ico
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "ukrainian"; MessagesFile: "compiler:Languages\\Ukrainian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{{cm:CreateDesktopIcon}}"; GroupDescription: "{{cm:AdditionalIcons}}"

[Files]
Source: "{game_dir}\\*"; DestDir: "{{app}}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{{group}}\\{title}"; Filename: "{{app}}\\{name}.exe"; Parameters: "--main-pack {name}.pck"; WorkingDir: "{{app}}"; IconFilename: "{{app}}\\game.ico"
Name: "{{autodesktop}}\\{title}"; Filename: "{{app}}\\{name}.exe"; Parameters: "--main-pack {name}.pck"; WorkingDir: "{{app}}"; IconFilename: "{{app}}\\game.ico"; Tasks: desktopicon

[Run]
Filename: "{{app}}\\{name}.exe"; Parameters: "--main-pack {name}.pck"; WorkingDir: "{{app}}"; Description: "{{cm:LaunchProgram,{title}}}"; Flags: nowait postinstall skipifsilent
"""


def _rel(p: Path, root: Path) -> str:
    """Шлях відносно теки гри, а якщо файл поза нею (своя тека для готових ігор) — повний."""
    try:
        return str(Path(p).resolve().relative_to(Path(root).resolve()))
    except ValueError:
        return str(p)
