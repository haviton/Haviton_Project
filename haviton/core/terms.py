"""Умови використання й політика конфіденційності станції Haviton.

Платні сервіси (ключі API, підписка, Meshy, Tripo, ElevenLabs тощо) користувач підключає сам, за
власний рахунок. Поки він не прийняв умови, такі роз'єми не активуються. Згода зберігається з датою
й версією умов; якщо умови зміняться — вікно показується знову.
"""
from __future__ import annotations

from datetime import datetime, timezone

from . import config
from .connector import FREE

VERSION = "1.0"              # версія умов; зміна показує вікно знову
KEY = "terms_accepted"       # у налаштуваннях: {"version": ..., "date": ...}


def gated(connector) -> bool:
    """Чи потрібна згода, щоб увімкнути цей роз'єм: будь-який не безкоштовний (ключ, підписка, оплата)."""
    return getattr(connector, "pricing", FREE) != FREE


def accepted() -> bool:
    rec = config.load().get(KEY)
    return isinstance(rec, dict) and rec.get("version") == VERSION


def record() -> dict:
    rec = config.load().get(KEY)
    return rec if isinstance(rec, dict) else {}


def accept() -> None:
    data = config.load()
    data[KEY] = {"version": VERSION, "date": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    config.save(data)


# --- тексти (дві мови: зліва англійська, справа українська у вікні) --------------------------------
TERMS_EN = """HAVITON — TERMS OF USE

1. "AS IS". Haviton is provided "as is", without warranties of any kind, to the fullest extent permitted by law.

2. Third-party paid services. You connect paid services (AI API keys, your Claude subscription, Meshy, Tripo, ElevenLabs, usage credits, and others) yourself, under your own account, at your own expense and risk. Their prices, tariffs and charges are set by those services, not by Haviton.

3. Charges are your responsibility. Any spending of money, tokens, credits or quota by a connected service is a matter between you and that service. Haviton only forwards your requests to the services you chose and does not take, hold or set any payment. Haviton is not responsible for such charges.

4. Your keys stay with you. API keys and credentials are stored only on your computer and are sent only to the service they belong to.

5. Limitation of liability. To the extent permitted by law, the authors are not liable for damages arising from use of the program. This does not remove rights that applicable consumer-protection law grants you and that cannot be waived.

6. Governing language. In case of any discrepancy between the English and Ukrainian texts, the Ukrainian text prevails."""

TERMS_UK = """HAVITON — УМОВИ ВИКОРИСТАННЯ

1. «ЯК Є». Програму Haviton надано «як є», без жодних гарантій, у максимально дозволеному законом обсязі.

2. Платні сторонні сервіси. Платні сервіси (ключі API для ШІ, вашу підписку Claude, Meshy, Tripo, ElevenLabs, кредити використання тощо) ви підключаєте самостійно, під власним обліковим записом, за власний рахунок і на власний ризик. Їхні ціни, тарифи й списання встановлюють самі сервіси, а не Haviton.

3. Витрати — ваша відповідальність. Будь-яке списання коштів, токенів, кредитів чи ліміту підключеним сервісом — це справа між вами й цим сервісом. Haviton лише передає ваші запити обраним вами сервісам і не приймає, не утримує й не встановлює жодної оплати. Haviton не відповідає за такі списання.

4. Ваші ключі лишаються у вас. Ключі API й дані для входу зберігаються лише на вашому комп'ютері й надсилаються тільки тому сервісу, якому належать.

5. Обмеження відповідальності. У дозволеному законом обсязі автори не відповідають за збитки, що виникли внаслідок використання програми. Це не скасовує прав, які надає вам чинне законодавство про захист прав споживачів і від яких не можна відмовитися.

6. Мова, що переважає. У разі будь-яких розбіжностей між англійським і українським текстами переважає український текст."""

PRIVACY_EN = """HAVITON — PRIVACY

Haviton runs on your computer. Your games, passport, book text and settings are stored locally in your Haviton folder.

When you connect a service, the program sends to THAT service only the data a task needs — for example the text of your book or a request to generate a model — over an encrypted (HTTPS) connection, directly to the service. Nothing passes through any Haviton server.

API keys and credentials are stored only on your computer and are never shared, except with the service they belong to.

Haviton collects no personal data of its own and sends nothing anywhere except to the services you connect."""

PRIVACY_UK = """HAVITON — ПОЛІТИКА КОНФІДЕНЦІЙНОСТІ

Haviton працює на вашому комп'ютері. Ваші ігри, паспорт, текст книги й налаштування зберігаються локально у вашій теці Haviton.

Коли ви підключаєте сервіс, програма надсилає САМЕ ЦЬОМУ сервісу лише ті дані, що потрібні для завдання, — наприклад текст книги чи запит на створення моделі — захищеним (HTTPS) з'єднанням, напряму до сервісу. Ніщо не проходить через жоден сервер Haviton.

Ключі API й дані для входу зберігаються лише на вашому комп'ютері й нікуди не передаються, крім того сервісу, якому належать.

Haviton не збирає жодних власних персональних даних і нічого нікуди не надсилає, окрім сервісів, які ви підключаєте."""

REQUIREMENTS_UK = """СИСТЕМНІ ВИМОГИ

Мінімальні:
• Windows 10/11 (64-біт)
• Процесор 4 ядра (Intel Core i5 8-го покоління чи новіший, або рівноцінний)
• 16 ГБ оперативної пам'яті
• 10 ГБ вільного місця на диску (SSD бажано)
• Відеокарта з підтримкою Vulkan чи OpenGL 3.3

Рекомендовані (для повної графіки — Forward+):
• Окрема відеокарта NVIDIA GTX 1060 / RTX, або AMD RX 580 чи новіша
• 16–32 ГБ оперативної пам'яті
• SSD

Станція (створення гри ШІ) працює й на слабшому комп'ютері. Відеокарта потрібна насамперед для гарної картинки самої гри: на слабкій гра автоматично перемикається на простий режим графіки й не падає.

Для ШІ-агента потрібен один із платних сервісів (підписка Claude чи ключ API) — його ви підключаєте самі."""
