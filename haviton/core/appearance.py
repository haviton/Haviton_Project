"""Вигляд об'єкта за описом — запасний варіант на першу збірку.

Коли ШІ не дав кольору чи розміру, беремо їх зі слів у назві/виді («великий сірий вовк» → більший і сірий;
«руда лисиця» → помаранчева). Так перша ж гра ближча до казки — менше кіл на виправлення. Нічого не
перекриває: спрацьовує лише там, де ШІ значення не задав, і ручні правки завжди головніші.
"""

from __future__ import annotations

import re

# слово в назві → колір (укр + англ)
_COLOR_WORDS = [
    (("сір", "сив", "grey", "gray"), "#8a8d93"),
    (("чорн", "вороно", "black"), "#2d2d33"),
    (("біл", "білосніж", "white"), "#e9e9ec"),
    (("руд", "оранж", "помаранч", "orange"), "#c8702f"),
    (("бур", "корич", "каштан", "brown"), "#6b4a2f"),
    (("червон", "багрян", "red", "crimson"), "#c0392b"),
    (("зелен", "смарагд", "green"), "#3f8c43"),
    (("син", "блакит", "лазур", "blue"), "#3f7fd9"),
    (("жовт", "золот", "yellow", "gold"), "#e8c24b"),
    (("рожев", "pink"), "#e58fb0"),
    (("фіолет", "бузков", "purple", "violet"), "#8e5bd0"),
]
# колір за видом тварини (коли колір словами не вказано)
_KIND_COLOR = {
    "wolf": "#7d7f86", "fox": "#c8702f", "bear": "#5b3f2a", "rabbit": "#e6e3dd", "hare": "#cfc7ba",
    "deer": "#a9825a", "mouse": "#9a8f86", "cat": "#8a8178", "dog": "#b08c5a", "pig": "#e2a6a6",
    "sheep": "#efeee9", "cow": "#d8d2c8", "horse": "#7a5436", "frog": "#5ba14a", "bird": "#7aa7d8",
    "squirrel": "#a6632f", "goat": "#d7cdbd", "chicken": "#efe6cf", "duck": "#e8d26a",
}
_BIG = ("величез", "велетен", "гігант", "крупн", "здоровен", "великий", "велика", "велике",
        "huge", "giant", "big", "large", "enormous", "massive")
_SMALL = ("маленьк", "малесеньк", "дрібн", "крихітн", "манюн", "малий", "мала", "мале",
          "tiny", "small", "little", "mini", "wee")


def _words(o: dict) -> str:
    parts = [str(o.get(k, "")) for k in ("name", "id", "kind", "look", "desc", "description")]
    return " ".join(parts).lower()


def color_for(o: dict) -> str:
    """Колір за словами в описі, інакше за видом тварини; "" якщо нічого не підказує."""
    low = _words(o)
    for keys, hexv in _COLOR_WORDS:
        if any(k in low for k in keys):
            return hexv
    kind = str(o.get("kind", "")).strip().lower()
    return _KIND_COLOR.get(kind, "")


def size_mul(o: dict) -> float:
    """Множник розміру за словами: великий → 1.4, маленький → 0.6, інакше 1.0."""
    low = _words(o)
    if any(k in low for k in _BIG):
        return 1.4
    if any(k in low for k in _SMALL):
        return 0.6
    return 1.0


_HEX = re.compile(r"^#?[0-9a-fA-F]{6}$")


def has_color(o: dict) -> bool:
    c = str(o.get("color") or "").strip()
    return bool(c) and bool(_HEX.match(c))


def has_size(o: dict) -> bool:
    s = o.get("size")
    return isinstance(s, (list, tuple)) and len(s) >= 1
