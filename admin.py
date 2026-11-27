"""Админ: текстовые команды и обработка инлайн-кнопок."""
import json, vk_api
import config as cfg
from db import db, U, S
from core import vk, send
import sell, payment, support


def cmd(t):
    w = t.lower().split()
    if w[:1] == ["стат"]:
        n = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        s = {r[0]: r[1] for r in db.execute("SELECT status, COUNT(*) FROM posts GROUP BY status")}
        tk = db.execute("SELECT COUNT(*) FROM tickets WHERE status='open'").fetchone()[0]
        send(cfg.ADMIN_ID, f"👥 Пользователей: {n}\n📊 Объявления: {s}\n🆘 Открытых обращений: {tk}"); return True
    if len(w) == 2 and w[0] in ("бан", "разбан") and w[1].isdigit():
        U(int(w[1])); S(int(w[1]), banned=int(w[0] == "бан"))
        send(cfg.ADMIN_ID, "Готово"); return True
    return False


def on_cb(o):
    if o["user_id"] != cfg.ADMIN_ID: return
    p = o["payload"]; a = p["a"]
    if a == "pay": txt = payment.decide(p["id"], p["ok"])
    elif a == "post": txt = sell.approve(p["id"], p["ok"])
    elif a == "done": txt = sell.done(p["id"])
    elif a == "sup": txt = support.admin_cb(p)
    else: txt = "?"
    try:
        vk.messages.sendMessageEventAnswer(event_id=o["event_id"], user_id=o["user_id"], peer_id=o["peer_id"],
                                           event_data=json.dumps({"type": "show_snackbar", "text": txt}))
    except vk_api.ApiError: pass
