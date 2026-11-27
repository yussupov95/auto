"""Оплата публикации: выбор способа, приём чека, решение админа."""
import config as cfg
from db import U, S
from core import send, akb, MENU, CANCEL, uname, photo_str, money
import sell

GAME_BTN = f"🎮 {money(cfg.PRICE)} ₽ игровых"
REAL_BTN = f"💳 {cfg.PRICE_REAL} ₽ реальных"
LABEL = {"game": f"{money(cfg.PRICE)} ₽ (игровых)", "real": f"{cfg.PRICE_REAL} ₽ (реальных)"}


def ask_method(uid):
    S(uid, state="pay_method", data={})
    send(uid, f"Здравствуйте! Чтобы закинуть пост продажи сервера {cfg.SERVER}, выберите способ оплаты:\n"
              f"🎮 {LABEL['game']}\n💳 {LABEL['real']}\n\nПервое объявление — бесплатно.",
         [[GAME_BTN], [REAL_BTN], ["❌ Отмена"]])


def method(uid, t):
    if t == GAME_BTN:
        m = "game"
        txt = (f"Переведите на игровой банк «{cfg.BANK}» {LABEL['game']} и отправьте скриншот чека сюда.")
    elif t == REAL_BTN:
        m = "real"
        c = cfg.CARD; c = " ".join(c[i:i + 4] for i in range(0, len(c), 4))
        txt = f"Переведите {LABEL['real']} на карту Сбербанка:\n💳 {c}\nи отправьте скриншот чека сюда."
    else:
        return ask_method(uid)
    S(uid, state="wait_receipt", data={"m": m})
    send(uid, txt + "\nЗатем ожидайте подтверждения владельца.", CANCEL)


def receipt(uid, m):
    ph = [a["photo"] for a in m.get("attachments", []) if a["type"] == "photo"]
    if not ph: return send(uid, "Пришлите скриншот чека (фото).", CANCEL)
    meth = U(uid)["data"].get("m", "game")
    S(uid, state="wait_pay")
    send(cfg.ADMIN_ID, f"💳 Чек от [id{uid}|{uname(uid)}] (ID {uid}). Способ: {LABEL[meth]}. Подтвердить?",
         att=",".join(photo_str(p) for p in ph), keyboard=akb("pay", uid))
    send(uid, "✅ Чек отправлен. Ожидайте подтверждения владельца.")


def decide(uid, ok):
    us = U(uid)
    if us["state"] != "wait_pay": return "Уже обработано"
    if ok:
        S(uid, credits=us["credits"] + 1, state="menu"); send(uid, "✅ Оплата подтверждена!"); sell.start(uid)
        return "Оплата подтверждена"
    S(uid, state="menu", data={}); send(uid, "❌ Оплата не найдена. Проверьте перевод и попробуйте снова.", MENU)
    return "Отклонено"
