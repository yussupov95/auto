"""Беседа: команды модерации, иерархия, анти-алл, анти-ссылки, вызов модераторов.
Команды беседы в личке бота не работают. Здесь же — «инфо / помощь / команды» для лички модераторов."""
import os, re, json, time
from types import SimpleNamespace as NS
import vk_api
from vk_api.keyboard import VkKeyboard, VkKeyboardColor as C
from vk_api.utils import get_random_id
import config as cfg
from db import db, U, S
from core import vk, send, log

CHAT_BASE = 2_000_000_000
CHAT_ID = int(os.getenv("VK_CHAT_ID") or 0)  # номер беседы (peer_id - 2000000000); 0 = любая беседа, где есть бот
BAN_BLOCKS_BOT = True       # бан/гбан блокирует и работу с ботом в личке (в тексте бана: «забанен в данном боте»)
INFO_REPLY_TO_USERS = True  # обычному пользователю в личке на «инфо» отвечать «не доступна»; False — игнорировать
API_V = "5.199"             # версия API для методов беседы
WEEK = 7 * 86400
HIDE = "\u2800"             # «невидимое» имя для скрытых упоминаний модераторов
EMPTY_KB = json.dumps({"buttons": [], "inline": True})

ROLE = {1: "Модератор", 2: "Ст. модератор", 3: "Администратор", 4: "Создатель"}
NO_RIGHT = "Вам не доступна данная команда."
LOW_RANK = "Нельзя применить к пользователю с равной или более высокой должностью."
NO_ADMIN = "Бот не смог убрать пользователя из беседы. Проверьте, что бот — администратор беседы."

ALL = re.compile(r"(?<![\w@*])[@*](?:all|everyone|online|here|все|онлайн|здесь)\b", re.I)
CALL = re.compile(r"созвать\s+модер(?:ов|аторов)")
TARGET = re.compile(
    r"^(?P<tok>\[id\d+\|[^\]]*\]|@?id\d+|(?:https?://)?(?:m\.)?(?:vk\.com|vk\.ru)/[\w.\-]+(?:\?\S*)?|\d+)"
    r"(?:\s+(?P<tail>.*))?$", re.S | re.I)
_full = {}
_seen = set()


# ───────────────────────── данные ─────────────────────────
def role(uid):
    if uid == cfg.ADMIN_ID: return 4
    r = db.execute("SELECT role FROM staff WHERE id=?", (uid,)).fetchone()
    return r["role"] if r else 0


def mget(uid):
    r = db.execute("SELECT * FROM members WHERE id=?", (uid,)).fetchone()
    return dict(r) if r else dict(id=uid, nick="", warns=0, warn_ts=0, muted=0, ban=0, all_n=0)


def mset(uid, **kw):
    db.execute("INSERT OR IGNORE INTO members(id) VALUES(?)", (uid,))
    db.execute(f"UPDATE members SET {','.join(k + '=?' for k in kw)} WHERE id=?", (*kw.values(), uid)); db.commit()


def warns(uid):
    """Текущие варны (w, ts). 1 варн снимается раз в неделю."""
    m = mget(uid); w, ts = m["warns"], m["warn_ts"]
    if w:
        n = int((time.time() - ts) // WEEK)
        if n:
            w = max(0, w - n); ts = ts + n * WEEK if w else 0
            mset(uid, warns=w, warn_ts=ts)
    return w, ts


def clean(s): return re.sub(r"[\[\]@*]", "", s or "").strip()[:200]


def note(c, act):
    db.execute("INSERT INTO mlog(actor,act,target,reason,ts) VALUES(?,?,?,?,?)", (c.uid, act, c.target, c.tail, time.time())); db.commit()


def fullnames(ids):
    need = [i for i in ids if i not in _full]
    if need:
        try:
            for u in vk.users.get(user_ids=",".join(map(str, need))):
                _full[u["id"]] = f"{u['first_name']} {u['last_name']}"
        except Exception: log.warning("users.get failed")
    return {i: _full.get(i, f"id{i}") for i in ids}


# ───────────────────────── API беседы ─────────────────────────
def say(peer, text, reply_to=None, keyboard=None, mentions=True):
    kw = dict(peer_id=peer, message=text, random_id=get_random_id(), v=API_V)
    if keyboard: kw["keyboard"] = keyboard
    if not mentions: kw["disable_mentions"] = 1
    if reply_to: kw["forward"] = json.dumps({"peer_id": peer, "conversation_message_ids": [reply_to], "is_reply": True})
    try: vk.messages.send(**kw)
    except vk_api.ApiError as e:
        log.warning("chat send %s: %s", peer, e)
        if reply_to:  # сообщение-команду могли уже удалить — шлём без цитаты
            kw.pop("forward"); kw["random_id"] = get_random_id()
            try: vk.messages.send(**kw)
            except vk_api.ApiError as e2: log.warning("chat send %s: %s", peer, e2)


def delete(peer, *cmids):
    ids = [c for c in cmids if c]
    if not ids: return False
    try:
        vk.messages.delete(peer_id=peer, cmids=",".join(map(str, ids)), delete_for_all=1, v=API_V); return True
    except vk_api.ApiError as e:
        log.warning("delete %s: %s", peer, e); return False


def kick(peer, uid):
    """True — пользователя убрали (или его уже нет в беседе)."""
    try:
        vk.messages.removeChatUser(chat_id=peer - CHAT_BASE, member_id=uid, v=API_V); return True
    except vk_api.ApiError as e:
        if getattr(e, "code", None) == 935: return True
        log.warning("kick %s: %s", uid, e); return False


def kick_say(peer, uid, text, reply_to=None):
    say(peer, text if kick(peer, uid) else NO_ADMIN, reply_to)


def edit(peer, cmid, text):
    for kb in (EMPTY_KB, None):
        try:
            kw = dict(peer_id=peer, conversation_message_id=cmid, message=text, v=API_V)
            if kb: kw["keyboard"] = kb
            vk.messages.edit(**kw); return
        except vk_api.ApiError as e: log.warning("edit %s: %s", peer, e)
    delete(peer, cmid)


# ───────────────────────── цель команды ─────────────────────────
def reply_target(m):
    rm = m.get("reply_message")
    if rm and rm.get("from_id", 0) > 0: return rm["from_id"]
    for f in m.get("fwd_messages") or []:
        if f.get("from_id", 0) > 0: return f["from_id"]
    return None


def to_uid(tok, has_reply):
    m = (re.match(r"\[id(\d+)\|", tok) or re.fullmatch(r"@?id(\d+)", tok, re.I)
         or re.search(r"(?:vk\.com|vk\.ru)/id(\d+)", tok, re.I))
    if m: return int(m[1])
    if tok.isdigit(): return None if has_reply else int(tok)  # при ответе на сообщение цифры — это причина
    m = re.search(r"(?:vk\.com|vk\.ru)/([\w.\-]+)", tok, re.I)
    if m:
        try:
            r = vk.utils.resolveScreenName(screen_name=m[1])
            if r and r.get("type") == "user": return r["object_id"]
        except Exception: log.warning("resolveScreenName failed")
    return None


# ───────────────────────── команды ─────────────────────────
def c_kick(c):
    note(c, "кик"); kick_say(c.peer, c.target, "Пользователь был кикнут за нарушение правил чата.", c.cmid)


def c_ban(c, hard=False):
    mset(c.target, ban=max(mget(c.target)["ban"], 2 if hard else 1), muted=0)
    if BAN_BLOCKS_BOT: U(c.target); S(c.target, banned=1)
    note(c, "гбан" if hard else "бан")
    kick_say(c.peer, c.target, "Пользователь забанен в данном боте " + ("без обжалования " if hard else "")
             + "за нарушение правил чата.", c.cmid)


def c_unban(c):
    if mget(c.target)["ban"] == 2 and c.r < 4:
        return say(c.peer, "Блокировку без обжалования может снять только создатель.", c.cmid)
    mset(c.target, ban=0)
    if BAN_BLOCKS_BOT: U(c.target); S(c.target, banned=0)
    note(c, "разбан"); say(c.peer, "Пользователь разбанен.", c.cmid)


def c_mute(c):
    mset(c.target, muted=1); note(c, "мут"); say(c.peer, "Пользователь получил мут за нарушение правил чата.", c.cmid)


def c_unmute(c):
    mset(c.target, muted=0); note(c, "размут"); say(c.peer, "С пользователя снят мут.", c.cmid)


def c_warn(c):
    w, ts = warns(c.target)
    if w == 0: ts = time.time()
    w += 1; note(c, "варн")
    if w >= 3:
        mset(c.target, warns=0, warn_ts=0)
        return kick_say(c.peer, c.target, "Пользователь получил предупреждение (3/3) и был кикнут за нарушение правил чата.", c.cmid)
    mset(c.target, warns=w, warn_ts=ts)
    say(c.peer, f"Пользователь получил предупреждение ({w}/3) за нарушение правил чата.", c.cmid)


def c_unwarn(c):
    w, ts = warns(c.target)
    if w == 0: return say(c.peer, "У пользователя нет предупреждений.", c.cmid)
    w -= 1; mset(c.target, warns=w, warn_ts=ts if w else 0); note(c, "унварн")
    say(c.peer, f"С пользователя снято предупреждение ({w}/3).", c.cmid)


def c_nick(c):
    if not c.tail:  # посмотреть
        n = mget(c.target)["nick"]
        return say(c.peer, f"Ник пользователя: {n}" if n else "У пользователя нет ника.", c.cmid)
    nick = c.tail[:30]; mset(c.target, nick=nick); note(c, "ник")
    say(c.peer, f"Пользователю установлен ник: {nick}", c.cmid)


def c_nick_del(c):
    mset(c.target, nick=""); note(c, "-ник"); say(c.peer, "Ник пользователя удалён.", c.cmid)


def c_id(c): say(c.peer, f"ID пользователя: {c.target}", c.cmid)


def c_watch(c):
    rows = db.execute("SELECT * FROM mlog WHERE actor=? ORDER BY id DESC LIMIT 10", (c.target,)).fetchall()
    name = fullnames([c.target])[c.target]
    if not rows: return say(c.peer, f"{name}: действий нет.", c.cmid)
    lines = [f"Последние действия — {name}:"]
    for r in rows:
        lines.append(f"{time.strftime('%d.%m %H:%M', time.localtime(r['ts']))} · {r['act']} · id{r['target']}"
                     + (f" · {r['reason']}" if r["reason"] else ""))
    say(c.peer, "\n".join(lines), c.cmid)


def c_role(level):
    def f(c):
        db.execute("INSERT OR REPLACE INTO staff(id, role) VALUES(?,?)", (c.target, level)); db.commit(); note(c, ROLE[level].lower())
        say(c.peer, "Пользователь назначен " + {1: "модератором", 2: "старшим модератором", 3: "администратором"}[level] + ".", c.cmid)
    return f


def c_demote(c):
    if not role(c.target): return say(c.peer, "У пользователя нет должности.", c.cmid)
    db.execute("DELETE FROM staff WHERE id=?", (c.target,)); db.commit(); note(c, "разжаловать")
    say(c.peer, "Пользователь снят с должности.", c.cmid)


def c_delete(m, peer, uid, r):
    items = ([m["reply_message"]] if m.get("reply_message") else []) + list(m.get("fwd_messages") or [])
    ok = [x for x in items if x.get("conversation_message_id") and (x.get("from_id") == uid or role(x.get("from_id", 0)) < r)]
    if not ok: return
    delete(peer, *[x["conversation_message_id"] for x in ok], m.get("conversation_message_id"))
    for x in ok:
        if x.get("from_id", 0) > 0: note(NS(uid=uid, target=x["from_id"], tail=""), "удалить")


# команда: (мин. должность, обработчик, применяется ли иерархия «нельзя трогать равных и выше»)
CMD = {
    "мут": (1, c_mute, True), "размут": (1, c_unmute, False), "варн": (1, c_warn, True), "унварн": (1, c_unwarn, False),
    "ник": (1, c_nick, False), "-ник": (2, c_nick_del, True), "айди": (1, c_id, False),
    "кик": (2, c_kick, True), "бан": (2, c_ban, True),
    "гбан": (3, lambda c: c_ban(c, True), True), "разбан": (3, c_unban, False), "слежка": (3, c_watch, True),
    "модер": (4, c_role(1), True), "модератор": (4, c_role(1), True),
    "стмодер": (4, c_role(2), True), "стмодератор": (4, c_role(2), True),
    "админ": (4, c_role(3), True), "администратор": (4, c_role(3), True),
    "разжаловать": (4, c_demote, True),
}


def command(m, peer, uid, r, t):
    parts = t.split(None, 1)
    cmd = parts[0].lower(); rest = parts[1].strip() if len(parts) > 1 else ""
    if cmd == "удалить": return c_delete(m, peer, uid, r)
    if cmd not in CMD: return                                   # неизвестная команда — молчим
    need, fn, guard = CMD[cmd]
    by_reply = reply_target(m)
    target, tail = None, rest
    mt = TARGET.match(rest)
    if mt:
        target = to_uid(mt["tok"], bool(by_reply))
        if target: tail = (mt["tail"] or "").strip()
    if not target: target = by_reply
    if not target or target < 0: return                         # цель не определена — молчим
    cmid = m.get("conversation_message_id")
    tail = clean(tail)
    if cmd == "ник" and tail: need, guard = 2, True             # «ник цель текст» — выдать, «ник цель» — посмотреть
    if r < need: return say(peer, NO_RIGHT, cmid)
    if guard and role(target) >= r: return say(peer, LOW_RANK, cmid)
    fn(NS(peer=peer, cmid=cmid, uid=uid, r=r, target=target, tail=tail))


# ───────────────────────── иерархия / вызов модераторов ─────────────────────────
def staff_ids():
    ids = [cfg.ADMIN_ID] + [r["id"] for r in db.execute("SELECT id FROM staff WHERE id<>? ORDER BY role DESC, id", (cfg.ADMIN_ID,))]
    return ids


def hierarchy(peer):
    groups = {4: [cfg.ADMIN_ID], 3: [], 2: [], 1: []}
    for r in db.execute("SELECT id, role FROM staff WHERE id<>? ORDER BY id", (cfg.ADMIN_ID,)): groups.get(r["role"], []).append(r["id"])
    names = fullnames([i for g in groups.values() for i in g])
    titles = {4: "⭐⭐⭐⭐ Создатель", 3: "⭐⭐⭐ Администраторы", 2: "⭐⭐ Старшие модераторы", 1: "⭐ Модераторы"}
    out = []
    for lvl in (4, 3, 2, 1):
        if groups[lvl]:
            out.append(titles[lvl])
            out += [f"• [id{i}|{mget(i)['nick'] or names[i]}]" for i in groups[lvl]]
            out.append("")
    say(peer, "\n".join(out).strip(), mentions=False)


def call_mods(peer, uid):
    ids = [i for i in staff_ids() if i != uid]
    if not ids: return
    name = fullnames([uid])[uid]
    kb = VkKeyboard(inline=True)
    kb.add_callback_button("Удалить упоминания", C.PRIMARY, {"a": "mods", "c": uid})
    say(peer, f"🗣 [id{uid}|{name}] вызывает модераторов чата" + "".join(f"[id{i}|{HIDE}]" for i in ids), keyboard=kb.get_keyboard())


def on_cb(o):
    """Кнопка «Удалить упоминания»: могут нажать модераторы и тот, кто вызвал."""
    p = o["payload"]; caller = p.get("c")
    if role(o["user_id"]) or o["user_id"] == caller:
        edit(o["peer_id"], o["conversation_message_id"], f"🗣 [id{caller}|{fullnames([caller])[caller]}] вызывает модераторов чата")
        txt = "Упоминания удалены"
    else: txt = "Недоступно"
    try:
        vk.messages.sendMessageEventAnswer(event_id=o["event_id"], user_id=o["user_id"], peer_id=o["peer_id"],
                                           event_data=json.dumps({"type": "show_snackbar", "text": txt}))
    except vk_api.ApiError: pass


# ───────────────────────── обработка сообщений беседы ─────────────────────────
def joined(m, peer):
    a = m["action"]; t = a.get("type")
    if t == "chat_invite_user": who = a.get("member_id")
    elif t in ("chat_invite_user_by_link", "chat_invite_user_by_message_request"): who = m["from_id"]
    else: return
    if who and who > 0 and mget(who)["ban"]: kick(peer, who)   # забаненный вернулся — выкидываем снова


def on_chat(m):
    peer = m["peer_id"]; uid = m["from_id"]
    if CHAT_ID and peer != CHAT_BASE + CHAT_ID: return
    if peer not in _seen: _seen.add(peer); log.info("Беседа: peer_id=%s (VK_CHAT_ID=%s)", peer, peer - CHAT_BASE)
    if m.get("action"): return joined(m, peer)
    if uid <= 0: return
    cmid = m.get("conversation_message_id")
    t = (m.get("text") or "").strip(); low = t.lower()
    r = role(uid)
    if not r:  # правила для обычных участников
        mem = mget(uid)
        if mem["ban"]: delete(peer, cmid); kick(peer, uid); return
        if mem["muted"]: delete(peer, cmid); return
        if ALL.search(t):
            delete(peer, cmid); n = mem["all_n"] + 1
            if n >= 2:
                mset(uid, all_n=0); return kick_say(peer, uid, "Пользователь был кикнут за нарушение правил чата.")
            mset(uid, all_n=n); return say(peer, "Алл запрещен в данном чате.")
        if cfg.LINK.search(t) or any(a.get("type") == "link" for a in m.get("attachments") or []):
            delete(peer, cmid); return say(peer, "Ссылки запрещены в данном чате.")
    if CALL.fullmatch(low): return call_mods(peer, uid)
    if low == "иерархия": return hierarchy(peer)
    if r and t: command(m, peer, uid, r, t)


# ───────────────────────── «инфо / помощь / команды» в личке ─────────────────────────
HELP = [
    (1, "мут [цель] [причина]", "запретить писать"),
    (1, "размут [цель]", "снять мут"),
    (1, "варн [цель] [причина]", "выдать предупреждение (3/3 — кик, 1 варн снимается раз в неделю)"),
    (1, "унварн [цель]", "снять предупреждение"),
    (1, "удалить", "удалить сообщение (ответом на него)"),
    (1, "ник [цель]", "посмотреть ник"),
    (1, "айди [цель]", "посмотреть ID"),
    (2, "ник [цель] [ник]", "выдать ник"),
    (2, "-ник [цель]", "забрать ник"),
    (2, "кик [цель] [причина]", "кикнуть из чата"),
    (2, "бан [цель] [причина]", "заблокировать"),
    (3, "гбан [цель] [причина]", "блокировка без обжалования"),
    (3, "разбан [цель]", "снять бан"),
    (3, "слежка [цель]", "последние действия младшего модератора"),
    (4, "модер / стмодер / админ [цель]", "назначить на должность"),
    (4, "разжаловать [цель]", "снять с должности"),
]


def dm_help(uid):
    r = role(uid)
    if not r:
        if INFO_REPLY_TO_USERS: send(uid, "Вам не доступна данная команда, она доступна с Модератора.")
        return
    lines = [f"📋 Команды ({ROLE[r]})", "[цель] — id, ссылка на VK или ответ на сообщение пользователя.", ""]
    lines += [f"• {u} — {d}" for lvl, u, d in HELP if lvl <= r]
    lines += ["", "Для всех в чате: созвать модеров, иерархия."]
    send(uid, "\n".join(lines))
