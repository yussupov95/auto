"""Общее: подключение к VK, отправка сообщений, клавиатуры."""
import logging, vk_api
from vk_api.keyboard import VkKeyboard, VkKeyboardColor as C
from vk_api.utils import get_random_id
import config as cfg

log = logging.getLogger("bot")
vk_session = vk_api.VkApi(token=cfg.TOKEN)
vk = vk_session.get_api()

MENU = [["📝 Закинуть продажу"], ["📋 Мои объявления", "📜 Правила"], ["🆘 Поддержка"]]
CANCEL = [["❌ Отмена"]]
_names = {}


def money(v): return f"{v:,}".replace(",", " ")


def uname(uid):
    if uid not in _names:
        try: _names[uid] = vk.users.get(user_ids=uid)[0]["first_name"]
        except Exception: _names[uid] = "Пользователь"
    return _names[uid]


def photo_str(p):
    return f"photo{p['owner_id']}_{p['id']}" + (f"_{p['access_key']}" if p.get("access_key") else "")


def kb(rows):
    k = VkKeyboard(one_time=False)
    for i, r in enumerate(rows):
        if i: k.add_line()
        for t in r:
            col = C.POSITIVE if t[0] in "✅📝" else C.NEGATIVE if t[0] == "❌" else C.PRIMARY
            k.add_button(t, col)
    return k.get_keyboard()


def akb(a, i):
    """Инлайн-кнопки Да/Нет для админа."""
    k = VkKeyboard(inline=True)
    k.add_callback_button("✅ Да", C.POSITIVE, {"a": a, "ok": 1, "id": i})
    k.add_callback_button("❌ Нет", C.NEGATIVE, {"a": a, "ok": 0, "id": i})
    return k.get_keyboard()


def dkb(pid):
    """Инлайн-кнопка «Опубликовал» под готовым постом для админа."""
    k = VkKeyboard(inline=True)
    k.add_callback_button("✅ Опубликовал", C.POSITIVE, {"a": "done", "id": pid})
    return k.get_keyboard()


def tkb(tid):
    """Инлайн-кнопки обращения в поддержку для админа."""
    k = VkKeyboard(inline=True)
    k.add_callback_button("✉ Ответить", C.PRIMARY, {"a": "sup", "op": "reply", "id": tid}); k.add_line()
    k.add_callback_button("✅ Закончить разговор", C.POSITIVE, {"a": "sup", "op": "close", "id": tid}); k.add_line()
    k.add_callback_button("🚫 Заблокировать", C.NEGATIVE, {"a": "sup", "op": "ban", "id": tid})
    return k.get_keyboard()


def send(uid, text, rows=None, att=None, keyboard=None):
    try:
        vk.messages.send(user_id=uid, message=text, random_id=get_random_id(),
                         keyboard=keyboard or (kb(rows) if rows else None), attachment=att or None)
    except vk_api.ApiError as e:
        log.warning("send %s: %s", uid, e)
