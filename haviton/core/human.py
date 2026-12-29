"""Риси людини-персонажа з опису — щоб фігура відповідала героєві (дід — старий чоловік із бородою,
баба — стара жінка в хустці, хлопчик, дівчинка). Передаються в level.json → гра/viewer будують фігуру
з цими рисами. Визначаємо за назвою та описом (укр + англ); нічого не вигадуємо понад сказане.
"""

from __future__ import annotations

_FEM = ("баб", "бабус", "бабц", "жінк", "дівч", "доньк", "дочк", "матус", "мати", "мама", "внучк", "онучк",
        "цариц", "принцес", "королев", "відьм", "woman", "girl", "grandmother", "granny", "queen", "princess", "witch")
_MASC = ("дід", "дідус", "чолов", "хлопч", "хлопе", "син", "батьк", "тато", "цар", "король", "князь", "богатир",
         "man", "boy", "grandfather", "grandpa", "king", "prince", "father", "son")
_OLD = ("дід", "баб", "дідус", "бабус", "стар", "сив", "old", "grandfather", "grandmother", "grandpa", "granny", "elder")
_CHILD = ("хлопч", "дівч", "дитин", "мал", "онук", "внук", "внучк", "онучк", "boy", "girl", "child", "kid", "little")
_BEARD = ("борода", "бородат", "вус", "beard", "bearded", "mustache")
_KERCHIEF = ("хустк", "хустин", "платок", "kerchief", "headscarf")


def features(name: str, desc: str = "", role: str = "") -> dict:
    """Стать/вік/борода/хустка/колір волосся з назви й опису. Порожнє — коли підказок нема."""
    low = f"{name} {desc}".lower()
    out: dict = {}
    sex = ""
    if any(k in low for k in _FEM):
        sex = "f"
    if any(k in low for k in _MASC):      # чоловічі маркери сильніші (дід, цар…)
        sex = "m"
    if sex:
        out["sex"] = sex
    age = ""
    if any(k in low for k in _OLD):
        age = "old"
    elif any(k in low for k in _CHILD):
        age = "child"
    if age:
        out["age"] = age
    if age == "old":
        out["hair"] = "#d9d9d9"           # сивина
    if (sex == "m" and age == "old") or any(k in low for k in _BEARD):
        out["beard"] = True
    if (sex == "f" and age == "old") or any(k in low for k in _KERCHIEF):
        out["kerchief"] = True
    return out
