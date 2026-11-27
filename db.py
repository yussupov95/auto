"""База данных (SQLite): пользователи, объявления, обращения в поддержку, модерация чата."""
import json, sqlite3

db = sqlite3.connect("bot.db", check_same_thread=False)
db.row_factory = sqlite3.Row
db.executescript("""
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, state TEXT DEFAULT 'menu', data TEXT DEFAULT '{}',
  free_used INT DEFAULT 0, credits INT DEFAULT 0, banned INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY AUTOINCREMENT, uid INT, data TEXT, status TEXT, url TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY AUTOINCREMENT, uid INT, status TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS staff(id INTEGER PRIMARY KEY, role INT);
CREATE TABLE IF NOT EXISTS members(id INTEGER PRIMARY KEY, nick TEXT DEFAULT '', warns INT DEFAULT 0, warn_ts REAL DEFAULT 0,
  muted INT DEFAULT 0, ban INT DEFAULT 0, all_n INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS mlog(id INTEGER PRIMARY KEY AUTOINCREMENT, actor INT, act TEXT, target INT, reason TEXT, ts REAL);
""")


def U(uid):
    r = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not r:
        db.execute("INSERT INTO users(id) VALUES(?)", (uid,)); db.commit()
        return U(uid)
    d = dict(r); d["data"] = json.loads(d["data"]); return d


def S(uid, **kw):
    if "data" in kw: kw["data"] = json.dumps(kw["data"], ensure_ascii=False)
    db.execute(f"UPDATE users SET {','.join(k + '=?' for k in kw)} WHERE id=?", (*kw.values(), uid)); db.commit()
