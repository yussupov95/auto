"""Поддержка: обращения пользователей к владельцу."""
import time
import config as cfg
from db import db, U, S
from core import send, tkb, MENU, uname, photo_str

EXIT = [["❌ Выйти"]]


def enter(uid):
    S(uid, state="support", data={})
    send(uid, "🆘 Поддержка\nОпишите, что случилось (можно прикрепить фото). Сообщение получит владелец.\n"
              "Для выхода нажмите «❌ Выйти».", EXIT)


def close(tid):
    if tid: db.execute("UPDATE tickets SET status='closed' WHERE id=?", (tid,)); db.commit()


def user_msg(uid, m, t, us):
    d = us["data"]
    if t == "❌ Выйти":
        close(d.get("t")); S(uid, state="menu", data={})
        return send(uid, "Вы вышли из поддержки.", MENU)
    atts = [photo_str(a["photo"]) for a in m.get("attachments", []) if a["type"] == "photo"]
    if not t and not atts: return send(uid, "Отправьте текст или фото.", EXIT)
    if not d.get("t"):
        d["t"] = db.execute("INSERT INTO tickets(uid,status,ts) VALUES(?,?,?)", (uid, "open", time.time())).lastrowid
        db.commit(); S(uid, data=d)
        send(uid, "✅ Ваша жалоба отправлена в модерацию. Ожидайте, пока владелец не ответит.", EXIT)
    send(cfg.ADMIN_ID, f"🆘 Обращение #{d['t']} от [id{uid}|{uname(uid)}] (ID {uid})\n\n{t}",
         att=",".join(atts), keyboard=tkb(d["t"]))


def admin_cb(p):
    """Кнопки админа под обращением. Возвращает текст всплывашки."""
    tid = p["id"]
    r = db.execute("SELECT * FROM tickets WHERE id=?", (tid,)).fetchone()
    if not r or r["status"] != "open": return "Обращение уже закрыто"
    uid = r["uid"]; op = p["op"]
    if op == "reply":
        U(cfg.ADMIN_ID); S(cfg.ADMIN_ID, state="reply", data={"t": tid})
        send(cfg.ADMIN_ID, f"✍ Напишите ответ на обращение #{tid} — следующее сообщение уйдёт пользователю. «отмена» — выйти.")
        return "Жду ваш ответ"
    close(tid); us = U(uid)
    if us["state"] == "support": S(uid, state="menu", data={})
    if op == "close":
        send(uid, "✅ Обращение закрыто. Если понадобится помощь — нажмите «🆘 Поддержка».", MENU)
        return "Разговор закончен"
    S(uid, banned=1, state="menu", data={})
    send(uid, "🚫 Вы заблокированы владельцем.")
    return "Пользователь заблокирован"


def admin_reply(m, t, us):
    tid = us["data"]["t"]; S(cfg.ADMIN_ID, state="menu", data={})
    if t.lower() == "отмена": return send(cfg.ADMIN_ID, "Отменено.")
    r = db.execute("SELECT * FROM tickets WHERE id=?", (tid,)).fetchone()
    if not r or r["status"] != "open": return send(cfg.ADMIN_ID, "Обращение уже закрыто.")
    atts = [photo_str(a["photo"]) for a in m.get("attachments", []) if a["type"] == "photo"]
    send(r["uid"], "💬 Ответ поддержки:\n\n" + t, EXIT, att=",".join(atts))
    send(cfg.ADMIN_ID, f"✅ Ответ на #{tid} отправлен.", keyboard=tkb(tid))
