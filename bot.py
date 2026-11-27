"""Точка входа: python bot.py"""
import time, logging
from vk_api.bot_longpoll import VkBotLongPoll, VkBotEventType
import config as cfg
from db import U, S
from core import vk_session, send, MENU, log
import sell, payment, support, admin, chat

logging.basicConfig(level=logging.INFO)


def on_message(m):
    uid = m["from_id"]
    if m["peer_id"] >= chat.CHAT_BASE: return chat.on_chat(m)  # беседа — свои правила (chat.py)
    if uid < 0 or m["peer_id"] != uid: return
    t = (m.get("text") or "").strip()
    if uid == cfg.ADMIN_ID:
        if admin.cmd(t): return
        us = U(uid)
        if us["state"] == "reply": return support.admin_reply(m, t, us)
    us = U(uid)
    if us["banned"]: return
    st = us["state"]
    if st == "support": return support.user_msg(uid, m, t, us)
    if st == "wait_pay": return send(uid, "⏳ Чек на проверке у владельца. Ожидайте подтверждения.")
    if t == "❌ Отмена" and st != "menu":
        S(uid, state="menu", data={}); return send(uid, "Отменено.", MENU)
    if st == "form": return sell.form(uid, m, t, us)
    if st == "pay_method": return payment.method(uid, t)
    if st == "wait_receipt": return payment.receipt(uid, m)
    if t == "📝 Закинуть продажу": return sell.start(uid)
    if t == "📋 Мои объявления": return sell.my_posts(uid)
    if t == "📜 Правила": return send(uid, sell.RULES, MENU)
    if t == "🆘 Поддержка": return support.enter(uid)
    if t.lower() in ("инфо", "помощь", "команды"): return chat.dm_help(uid)
    if t.lower() == "начать" or '"start"' in (m.get("payload") or ""):  # кнопка «Начать» в диалоге с сообществом
        send(uid, "👋 Привет! Это Авто Рынок Black Russia, сервер Grozny.\nЖми «📝 Закинуть продажу».", MENU)
    # всё остальное в личке бот игнорирует: отвечает только на кнопки


def main():
    lp = VkBotLongPoll(vk_session, cfg.GROUP_ID)
    log.info("Бот запущен")
    while True:
        try:
            for ev in lp.listen():
                try:
                    if ev.type == VkBotEventType.MESSAGE_NEW: on_message(ev.obj["message"])
                    elif ev.type == VkBotEventType.MESSAGE_EVENT:
                        if ev.obj["payload"].get("a") == "mods": chat.on_cb(ev.obj)  # кнопка в беседе
                        else: admin.on_cb(ev.obj)
                except Exception: log.exception("handler")
        except Exception:
            log.exception("longpoll"); time.sleep(5)


if __name__ == "__main__":
    main()
