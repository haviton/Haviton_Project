"""GodotLink: Haviton запускає Godot і тримає з ним живий зв'язок через локальний WebSocket.

Сигнали:
  state_changed(str)  — «зупинено», «запуск…», «на зв'язку», «помилка: …»
  frame(QImage)       — новий кадр сцени
  message(dict)       — повідомлення від Godot (hello, spawned, error, …)
  log_line(str, bool) — рядок виводу Godot (True — помилка)
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QTimer, Signal
from PySide6.QtGui import QImage
from PySide6.QtNetwork import QHostAddress
from PySide6.QtWebSockets import QWebSocketServer

from ..core.issues import ERROR, WARNING, Issue
from ..core.scene import SceneState
from .godot_files import GAME_SCENE, VIEWER_SCENE, ensure_viewer

ERR_START = re.compile(r"^\s*(SCRIPT ERROR|USER ERROR|ERROR|WARNING|USER WARNING|SCRIPT WARNING):\s*(.*)$")
ERR_AT = re.compile(r"\((res://[^():]+):(\d+)\)")


class GodotLink(QObject):
    state_changed = Signal(str)
    frame = Signal(QImage)
    message = Signal(dict)
    log_line = Signal(str, bool)
    issues_changed = Signal()

    def __init__(self, orchestrator, parent=None, mode: str = "viewer"):
        super().__init__(parent)
        self.orc = orchestrator
        self.mode = mode                      # viewer — сцена для редагування, game — гра
        self.scene_path = GAME_SCENE if mode == "game" else VIEWER_SCENE
        self.hidden_override: bool | None = None
        self.server: QWebSocketServer | None = None
        self.socket = None
        self.proc: QProcess | None = None
        self.state = "зупинено"
        self.godot_version = ""
        self.scene = SceneState(None)
        self.fps = 0.0
        self._frames: list[float] = []
        self._restarts = 0
        self._simple = False                  # простий режим графіки (OpenGL): повний на цій відеокарті не пішов
        self._was_connected = False
        self._since = 0.0
        self._stopping = False
        self._pending_issue: tuple[str, str] | None = None
        self._buf = ""
        self._watchdog = QTimer(self)
        self._watchdog.setSingleShot(True)
        self._watchdog.timeout.connect(self._connect_timeout)

    # ------------------------------------------------------------------ стан
    @property
    def connected(self) -> bool:
        return self.socket is not None and self.state == "на зв'язку"

    def _set_state(self, s: str):
        self.state = s
        try:
            self.state_changed.emit(s)
        except RuntimeError:
            pass        # програма вже закривається

    # ------------------------------------------------------------------ запуск і зупинка
    def start(self, hidden: bool | None = None) -> bool:
        if hidden is not None:
            self.hidden_override = hidden
        orc = self.orc
        if not orc.project:
            self._set_state("помилка: спершу відкрийте гру")
            return False
        godot = orc.connector("godot")
        exe = godot.value("godot_path")
        if not exe or not Path(exe).is_file():
            self._set_state("помилка: вкажіть шлях до Godot у роз'ємі «Рушій Godot»")
            return False
        self.stop()
        self._stopping = False
        proj_dir = ensure_viewer(orc.project.root / "godot", orc.project.name)
        self.scene = SceneState(orc.project.root)

        self.server = QWebSocketServer("Haviton", QWebSocketServer.NonSecureMode, self)
        if not self.server.listen(QHostAddress(QHostAddress.LocalHost), 0):
            self._set_state(f"помилка: не вдалося відкрити канал ({self.server.errorString()})")
            return False
        self.server.newConnection.connect(self._on_connection)
        port = self.server.serverPort()

        args = ["--path", str(proj_dir)]
        driver = godot.value("render_driver").strip()
        if driver:
            args += ["--rendering-driver", driver]
        elif self._simple:
            args += ["--rendering-method", "gl_compatibility"]
        if self.mode == "game" and not (orc.project.root / "godot" / "haviton" / "level.json").exists():
            self.server.close()
            self._set_state("помилка: рівня ще немає — запустіть агента (▶ Старт), він збудує рівень")
            return False
        args += ["--resolution", "960x540", self.scene_path, "--", f"--haviton-port={port}"]
        if self.mode == "game" and getattr(self, "start_level", 0):
            args.append(f"--haviton-level={int(self.start_level)}")
        hide = self.hidden_override
        if hide is None:
            hide = godot.value("hide_window").strip().lower() not in ("ні", "no", "0")
        if hide:
            args.append("--haviton-hidden")

        self._was_connected = False
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self._read_output)
        self.proc.finished.connect(self._on_finished)
        self.proc.errorOccurred.connect(self._on_proc_error)
        self.log_line.emit(f"▶ {exe} {' '.join(args)}", False)
        self.proc.start(exe, args)
        self._set_state("запуск…")
        self._watchdog.start(60000)
        return True

    def _on_proc_error(self, err):
        if not self._stopping:
            self._set_state(f"помилка: Godot не запустився ({getattr(err, 'name', err)})")

    def stop(self):
        self._stopping = True
        self._watchdog.stop()
        if self.socket is not None:
            try:
                self.send({"cmd": "quit"})
                self.socket.flush()
            except RuntimeError:
                pass
        if self.proc is not None:
            for sig, slot in ((self.proc.finished, self._on_finished),
                              (self.proc.readyReadStandardOutput, self._read_output),
                              (self.proc.errorOccurred, self._on_proc_error)):
                try:
                    sig.disconnect(slot)
                except (RuntimeError, TypeError):
                    pass
            if self.proc.state() != QProcess.NotRunning:
                if not self.proc.waitForFinished(3000):
                    self.proc.kill()
                    self.proc.waitForFinished(2000)
            self.proc.deleteLater()
            self.proc = None
        if self.socket is not None:
            self.socket.close()
            self.socket.deleteLater()
            self.socket = None
        if self.server is not None:
            self.server.close()
            self.server.deleteLater()
            self.server = None
        if self.state != "зупинено":
            self._set_state("зупинено")

    # ------------------------------------------------------------------ зв'язок
    def _on_connection(self):
        sock = self.server.nextPendingConnection()
        if self.socket is not None:
            # Godot перезавантажив рівень і під'єднався знову, а старе з'єднання ще не встигло закритися:
            # новому — перевага (Godot у нас один), старе тихо закриваємо, щоб його «відключення» нічого не зламало.
            old = self.socket
            for sig in (old.textMessageReceived, old.binaryMessageReceived, old.disconnected):
                try:
                    sig.disconnect()
                except (RuntimeError, TypeError):
                    pass
            old.close()
            old.deleteLater()
        self.socket = sock
        sock.textMessageReceived.connect(self._on_text)
        sock.binaryMessageReceived.connect(self._on_binary)
        sock.disconnected.connect(self._on_disconnected)

    def _on_text(self, text: str):
        try:
            msg = json.loads(text)
        except ValueError:
            return
        t = msg.get("type")
        if t == "hello":
            self._watchdog.stop()
            self._was_connected = True
            self._since = time.monotonic()
            self.godot_version = msg.get("godot", "")
            if self._simple and not self.orc.connector("godot").value("render_driver").strip():
                # простий режим спрацював — запам'ятовуємо, щоб знімки, гра й наступний запуск не падали
                self.orc.connector("godot").values["render_driver"] = "opengl3"
                self.orc.save_settings()
                self.log_line.emit("✓ Простий режим працює — записано в роз'єм «Рушій Godot» (драйвер графіки: opengl3)", False)
            self._set_state("на зв'язку")
            self.log_line.emit(f"✓ Godot {self.godot_version} на зв'язку", False)
            if self.mode == "game":
                self.send({"cmd": "stream", "on": bool(self.hidden_override is not False), "fps": 15})
            else:
                self.send({"cmd": "stream", "on": True, "fps": 10})
                for item in self._restore():       # відновлюємо сцену після перезапуску
                    self.send(item)
                if self.scene.items:
                    self.send({"cmd": "focus"})
        elif t == "error":
            self.log_line.emit(f"⚠ {msg.get('message')}", True)
            self.orc.add_issue(Issue(ERROR, "Godot", msg.get("message", "")))
            self.issues_changed.emit()
        elif t == "spawned":
            size = msg.get("size", [0, 0, 0])
            self.log_line.emit(f"✓ У сцені: {msg.get('id')} · розмір {size[0]}×{size[1]}×{size[2]} м", False)
        self.message.emit(msg)

    def _on_binary(self, data):
        img = QImage.fromData(bytes(data), "JPG")
        if img.isNull():
            return
        now = time.monotonic()
        self._frames = [t for t in self._frames if now - t < 2.0] + [now]
        self.fps = len(self._frames) / 2.0
        self.frames_received = getattr(self, "frames_received", 0) + 1
        self.frame.emit(img)
        self.send({"cmd": "ack"})      # готові до наступного кадру

    def _on_disconnected(self):
        if self.socket is not None:
            self.socket.deleteLater()
            self.socket = None
        if not self._stopping:
            if self.proc is not None and self.proc.state() != QProcess.NotRunning:
                self._set_state("запуск…")        # Godot перезавантажує рівень і зараз під'єднається знову
            else:
                self._set_state("помилка: зв'язок з Godot перервано")

    def send(self, cmd: dict) -> bool:
        if self.socket is None:
            return False
        self.socket.sendTextMessage(json.dumps(cmd, ensure_ascii=False))
        return True

    # ------------------------------------------------------------------ вивід і завершення Godot
    def _read_output(self):
        if not self.proc:
            return
        self._buf += bytes(self.proc.readAllStandardOutput()).decode("utf-8", "replace")
        *lines, self._buf = self._buf.split("\n")
        for raw in lines:
            line = raw.rstrip("\r")
            if not line.strip():
                continue
            m = ERR_START.match(line)
            at = ERR_AT.search(line)
            if m:
                self._flush_issue()
                self._pending_issue = (m.group(1), m.group(2))
                self.log_line.emit(line, True)
            elif at and self._pending_issue:
                level, text = self._pending_issue
                self._add_issue(level, text, at.group(1), int(at.group(2)))
                self._pending_issue = None
                self.log_line.emit(line, True)
            else:
                self._flush_issue()
                self.log_line.emit(line, False)

    def _flush_issue(self):
        if self._pending_issue:
            self._add_issue(*self._pending_issue)
            self._pending_issue = None

    def _add_issue(self, level: str, text: str, res_path: str = "", line: int = 0):
        if "audio driver" in text.lower():
            return      # немає звукової карти (наприклад, на сервері) — не заважає роботі
        file = ("godot/" + res_path[len("res://"):]) if res_path.startswith("res://") else ""
        lvl = WARNING if "WARNING" in level else ERROR
        issue = Issue(lvl, "Godot", text.strip(), file, line)
        if issue not in self.orc.external_issues:
            self.orc.add_issue(issue)
            self.issues_changed.emit()

    def _on_finished(self, code, _status):
        self._flush_issue()
        self._watchdog.stop()
        self.log_line.emit(f"■ Godot завершив роботу (код {code})", code != 0)
        if self.socket is not None:
            self.socket.deleteLater()
            self.socket = None
        if self._stopping:
            return
        if self._was_connected and time.monotonic() - self._since > 300:      # довго працював — збій випадковий
            self._restarts = 0
        if self._restarts < 3:
            self._restarts += 1
            if code != 0 and self._restarts >= 2 and not self._simple:      # двічі впав — пробуємо без Vulkan
                self._use_simple()
            self.log_line.emit("↻ Перезапускаю Godot…", False)
            QTimer.singleShot(1000, self._again)
        else:
            self._set_state(f"помилка: Godot зупинився (код {code})")

    def _connect_timeout(self):
        if self.state != "запуск…":
            return
        if not self._simple and not self._was_connected:      # завис на старті — ще раз у простому режимі
            self._use_simple()
            self._again()
            return
        self._set_state("помилка: Godot не вийшов на зв'язок за 60 с")

    def _use_simple(self):
        self._simple = True
        self.log_line.emit("⚠ Повна графіка Godot на цьому комп'ютері не запускається — пробую простий режим (OpenGL)", True)

    def _again(self):
        if self.state != "зупинено" and self.orc.project:      # поки чекали, гру могли закрити
            self.start()

    def revive(self) -> bool:
        """Підняти Godot після помилки: з кнопки вгорі або коли агент переходить до будівництва."""
        if self.connected or self.state == "запуск…":
            return False
        self._restarts = 0
        return self.start()

    # ------------------------------------------------------------------ сцена
    def spawn_model(self, path: Path) -> bool:
        if not self.orc.project:
            return False
        item = self.scene.add(path)
        return self.send(item)

    def _restore(self) -> list[dict]:
        """Після запуску Godot — рівень гри з level.json (з усім світом довкола), а не його старий відбиток у scene.json."""
        items = self.scene.items
        if self.orc.project and any(i.get("cmd") == "spawn_shape" for i in items):
            from .level_view import load_levels, view_commands
            godot_dir = self.orc.project.root / "godot"
            levels = load_levels(godot_dir)
            if levels:
                cmds = view_commands(levels[0], godot_dir)
                self.scene.replace(cmds)
                return cmds
        return items

    def apply_level(self, commands: list[dict]):
        """Агент збудував рівень: запам'ятати й показати в Godot (якщо він на зв'язку)."""
        self.scene.replace(commands)
        for c in commands:
            self.send(c)

    def key(self, action: str, pressed: bool):
        self.send({"cmd": "key", "action": action, "pressed": pressed})

    def restart_level(self):
        self.send({"cmd": "restart"})

    def clear_scene(self):
        self.scene.clear()
        self.send({"cmd": "clear"})

    def orbit(self, dx: float, dy: float):
        self.send({"cmd": "orbit", "dx": dx, "dy": dy})

    def zoom(self, steps: float):
        self.send({"cmd": "zoom", "steps": steps})

    def focus(self):
        self.send({"cmd": "focus"})

    def pick(self, u: float, v: float):
        self.send({"cmd": "pick", "u": u, "v": v})

    def drag(self, u: float, v: float):
        self.send({"cmd": "drag", "u": u, "v": v})

    def drop(self):
        self.send({"cmd": "drop"})
