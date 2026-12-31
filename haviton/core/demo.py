"""Демо-рівні: усе нове в грі, зібране руками — щоб перевірити без ШІ й без витрат."""
from __future__ import annotations

import json
from pathlib import Path

NAME = "Демо можливостей"


def _o(ident, role, pos, size, **more):
    return {"id": ident, "role": role, "shape": more.pop("shape", "box"), "position": pos, "size": size, **more}


def level() -> dict:
    hero = lambda: _o("geroi", "player", [0, 0.8, 0], [0.6, 1.6, 0.6], shape="character")
    pond = {"title": "Вечір біля ставу", "sky": "day", "objects": [
        hero(),
        _o("zhaba", "npc", [2, 0, -6], [0.7, 0.7, 0.7], shape="animal", name="Жаба", animal="frog", dialog=["Ква! Ходімо зі мною!"]),
        _o("mysha", "npc", [-3, 0, -13], [0.5, 0.5, 0.5], shape="animal", name="Миша", animal="mouse",
           dialog=["Я така рада гостям!", "Та мені час іти."]),
        _o("hlechyk_1", "decor", [-1.5, 0.3, -3], [0.45, 0.6, 0.45], shape="cylinder"),
        _o("hlechyk_2", "decor", [-2.2, 0.3, -3.4], [0.45, 0.6, 0.45], shape="cylinder"),
        _o("harbuz", "obstacle", [1.8, 0.35, -2.5], [0.7, 0.7, 0.7], shape="sphere"),
        _o("lastivka", "ride", [3, 0, -17], [1.6, 0.4, 1.6], ride="bird", to=[0, 0, -30]),
        _o("meta", "goal", [0, 0.6, -36], [1.2, 1.2, 1.2])],
        "events": [{"who": "Жаба", "act": "grab", "when": "near", "text": "Жаба хапає дівчинку й несе геть"},
                   {"who": "Миша", "act": "leave", "when": "talk", "text": "Миша тікає у свою нору"}],
        "shots": [{"text": "Увечері біля ставу жаба чатує на гостю", "who": "Жаба"},
                  {"text": "Миша радіє, що хтось прийшов", "who": "Миша"}]}
    house = {"title": "Зимовий вечір у хаті", "floor_area": [-5, -9, 5, 4], "objects": [
        hero(),
        _o("stina_liva", "obstacle", [-4.85, 1.3, -2.5], [0.3, 2.6, 13]),
        _o("stina_prava", "obstacle", [4.85, 1.3, -2.5], [0.3, 2.6, 13]),
        _o("stina_dalnia", "obstacle", [0, 1.3, -8.85], [10, 2.6, 0.3]),
        _o("zhinka", "npc", [-2.5, 0, -5], [0.6, 1.6, 0.6], shape="character", name="Жінка",
           dialog=["Як я чекала на тебе!"]),
        _o("hlechyk_3", "decor", [2, 0.3, -4], [0.45, 0.6, 0.45], shape="cylinder"),
        _o("meta_2", "goal", [2.5, 0.6, -7.5], [1.2, 1.2, 1.2])],
        "events": [{"who": "Жінка", "act": "appear", "when": "near", "text": "Жінка з'являється й усміхається"}],
        "shots": [{"text": "Зимовий вечір: жінка радіє гостям", "who": "Жінка"}]}
    return {"title": NAME, "levels": [pond, house]}


def write(godot_dir: Path) -> Path:
    path = Path(godot_dir) / "haviton" / "level.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(level(), ensure_ascii=False, indent=1), encoding="utf-8")
    return path
