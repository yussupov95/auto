"""Продажа: анкета, модерация, выдача готового поста админу для ручной публикации."""
import re, json, time
import config as cfg
from db import db, U, S
from core import send, akb, dkb, MENU, CANCEL, uname, photo_str, money, log

RULES = ("📜 Правила:\n• Только Black Russia, сервер Grozny\n• Без мата, оскорблений и ссылок\n"
         "• Только по теме: дома, авто, гаражи, аксессуары, материалы, номерные знаки\n• Реальная цена и честное описание\n"
         f"• Первое объявление бесплатно, далее — {money(cfg.PRICE)} ₽ (игровых) или {cfg.PRICE_REAL} ₽ (реальных)")
PROMPTS = {
    "cat": "Что продаёте?",
    "price": "Цена? (например: 5000000, 5кк, 300к)",
    "mileage": "Пробег (км)?",
    "place": "Где находится? (район/адрес)",
    "contact": "Ваш игровой ник и номер телефона в игре для связи? (для авто укажите, когда бываете в сети)",
    "desc": "Описание (состояние, тюнинг, детали) до 500 символов",
    "photos": f"Пришлите до {cfg.MAX_PHOTOS} скриншотов и нажмите «✅ Готово» (можно без фото)",
}
TITLES = {
    "Дом": "Номер дома? (например: Дом №123)",
    "Автомобиль": "Марка и модель? (например: BMW M5 F90)",
    "Гараж": "Номер гаража? (например: Гараж №45)",
    "Аксессуар": "Название аксессуара? (например: Маска Гая Фокса)",
    "Материалы": "Что за материал и сколько? (например: Металл, 5000 шт.)",
    "Номерные знаки": "Какие номерные знаки? (например: А777АА 95)",
}
LIM = {"title": 60, "mileage": 20, "place": 60, "contact": 60, "desc": 500}


def steps(cat):
    s = ["title", "price"]
    if cat == "Автомобиль": s.append("mileage")
    if cat in ("Дом", "Гараж"): s.append("place")
    return ["cat"] + s + ["contact", "desc", "photos", "confirm"]


def price_parse(t):
    t = t.lower().replace(" ", "").replace(",", ".")
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(кк|к|млн)?", t)
    if not m: return None
    v = float(m[1]) * {"кк": 1e6, "млн": 1e6, "к": 1e3, None: 1}[m[2]]
    return int(v) if 0 < v < 10**12 else None


def build(d):
    l = [f"🏷 {d['cat']} | Сервер {cfg.SERVER}", f"📌 {d['title']}", f"💰 Цена: {money(d['price'])} ₽"]
    if d.get("mileage"): l.append(f"🛣 Пробег: {d['mileage']} км")
    if d.get("place"): l.append(f"📍 Где: {d['place']}")
    if d["cat"] == "Автомобиль": l.append("🤝 Продажа через инвентарь, когда оба игрока в сети")
    l += [f"👤 Связь: {d['contact']}", "", d["desc"], "", f"✉ Продавец: [id{d['uid']}|{d['name']}]", f"#{d['cat'].replace(' ', '_')} #{cfg.SERVER}"]
    return "\n".join(l)


def ask(uid, d):
    st = d["step"]
    if st == "cat": return send(uid, PROMPTS["cat"], [cfg.CATS[:3], cfg.CATS[3:], ["❌ Отмена"]])
    if st == "photos": return send(uid, PROMPTS["photos"], [["✅ Готово"], ["❌ Отмена"]])
    if st == "confirm":
        return send(uid, "Проверьте объявление:\n\n" + build(d), [["✅ Отправить"], ["❌ Отмена"]], att=",".join(d["photos"]))
    send(uid, TITLES[d["cat"]] if st == "title" else PROMPTS[st], CANCEL)


def go(uid, d):
    o = d["order"]; d["step"] = o[o.index(d["step"]) + 1]
    S(uid, data=d); ask(uid, d)


def start(uid):
    us = U(uid)
    if us["free_used"] == 0 or us["credits"] > 0:
        d = {"step": "cat", "order": ["cat"], "photos": [], "urls": [], "uid": uid, "name": uname(uid)}
        S(uid, state="form", data=d)
        if us["free_used"] == 0: send(uid, "🎁 Ваше первое объявление — бесплатно!")
        ask(uid, d)
    else:
        import payment  # выбор способа оплаты
        payment.ask_method(uid)


def form(uid, m, t, us):
    d = us["data"]; st = d["step"]
    if st == "cat":
        if t not in cfg.CATS: return ask(uid, d)
        d["cat"] = t; d["order"] = steps(t); return go(uid, d)
    if st == "photos":
        if t == "✅ Готово": return go(uid, d)
        n = 0
        for a in m.get("attachments", []):
            if a["type"] == "photo" and len(d["photos"]) < cfg.MAX_PHOTOS:
                p = a["photo"]; d["photos"].append(photo_str(p))
                d["urls"].append(max(p["sizes"], key=lambda s: s["width"] * s["height"])["url"]); n += 1
        S(uid, data=d)
        return send(uid, f"📷 Принято {len(d['photos'])}/{cfg.MAX_PHOTOS}. Ещё фото или «✅ Готово»." if n else "Пришлите фото или нажмите «✅ Готово».",
                    [["✅ Готово"], ["❌ Отмена"]])
    if st == "confirm":
        return submit(uid, d, us) if t == "✅ Отправить" else ask(uid, d)
    if not t or len(t) > LIM.get(st, 60): return send(uid, f"Введите текст до {LIM.get(st, 60)} символов.")
    if st == "price":
        v = price_parse(t)
        if not v: return send(uid, "Не понял цену. Пример: 5000000, 5кк, 300к")
        d["price"] = v
    elif st == "mileage":
        if not t.replace(" ", "").isdigit(): return send(uid, "Пробег — только число.")
        d["mileage"] = t
    else:
        d[st] = t
    go(uid, d)


def check(text):
    low = text.lower()
    if cfg.LINK.search(low): return "ссылки запрещены"
    if any(b in low for b in cfg.BAD): return "нецензурные/оскорбительные слова"
    return None


def submit(uid, d, us):
    free = us["free_used"] == 0
    if free: S(uid, free_used=1)
    elif us["credits"] > 0: S(uid, credits=us["credits"] - 1)
    else: return send(uid, "Нет оплаченных публикаций.", MENU)
    d["free"] = free; text = build(d)
    pid = db.execute("INSERT INTO posts(uid,data,status,ts) VALUES(?,?,?,?)", (uid, json.dumps(d, ensure_ascii=False), "new", time.time())).lastrowid
    db.commit(); S(uid, state="menu", data={})
    bad = check(text)
    if bad: return reject(pid, bad)
    send(uid, "✅ Объявление отправлено на модерацию. Мы сообщим результат.", MENU)
    send(cfg.ADMIN_ID, f"🆕 Объявление #{pid}. Одобрить?\n\n{text}", att=",".join(d["photos"]), keyboard=akb("post", pid))


def reject(pid, reason):
    r = db.execute("SELECT * FROM posts WHERE id=?", (pid,)).fetchone()
    if not r or r["status"] != "new": return False
    d = json.loads(r["data"]); uid = r["uid"]
    db.execute("UPDATE posts SET status='rejected' WHERE id=?", (pid,)); db.commit()
    if d.get("free"): S(uid, free_used=0)
    else: S(uid, credits=U(uid)["credits"] + 1)
    send(uid, f"❌ Объявление #{pid} отклонено: {reason}.\nПубликация возвращена — можете подать заново.", MENU)
    return True


def approve(i, ok):
    """Решение админа по объявлению. Возвращает текст для всплывашки.
    При одобрении бот НЕ публикует сам, а присылает админу готовый пост."""
    r = db.execute("SELECT * FROM posts WHERE id=?", (i,)).fetchone()
    if not r or r["status"] != "new": return "Уже обработано"
    if not ok:
        reject(i, "не прошло модерацию"); return "Отклонено"
    d = json.loads(r["data"])
    db.execute("UPDATE posts SET status='approved' WHERE id=?", (i,)); db.commit()
    # В сообщении [id|имя] превращается в обычное имя и при копировании теряет ссылку, поэтому даём прямую ссылку
    text = build(d).replace(f"[id{d['uid']}|{d['name']}]", f"https://vk.com/id{d['uid']}")
    send(cfg.ADMIN_ID, f"✅ Объявление #{i} одобрено. Скопируйте пост ниже и опубликуйте в группе "
                       f"(фото сохраните из сообщения), затем нажмите «Опубликовал».")
    send(cfg.ADMIN_ID, text, att=",".join(d["photos"]), keyboard=dkb(i))
    send(r["uid"], f"✅ Объявление #{i} одобрено! Владелец опубликует его в группе в ближайшее время — мы сообщим.", MENU)
    return "Одобрено — пост пришёл вам в сообщения"


def done(i):
    """Админ нажал «Опубликовал»: уведомляем продавца."""
    r = db.execute("SELECT * FROM posts WHERE id=?", (i,)).fetchone()
    if not r or r["status"] != "approved": return "Уже обработано"
    url = f"https://vk.com/club{cfg.GROUP_ID}"
    db.execute("UPDATE posts SET status='published', url=? WHERE id=?", (url, i)); db.commit()
    send(r["uid"], f"🎉 Ваше объявление #{i} опубликовано в группе!\n{url}", MENU)
    return "Продавец уведомлён"


def my_posts(uid):
    rows = db.execute("SELECT id,status,url FROM posts WHERE uid=? ORDER BY id DESC LIMIT 5", (uid,)).fetchall()
    em = {"new": "⏳ на модерации", "approved": "🕓 одобрено, скоро выйдет", "published": "✅ опубликовано", "rejected": "❌ отклонено"}
    send(uid, "\n".join(f"#{r['id']} {em.get(r['status'])} {r['url'] or ''}" for r in rows) or "Пока пусто.", MENU)
