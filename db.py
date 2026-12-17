import sqlite3
import secrets
import string
import time

def connect(path):
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE IF NOT EXISTS orders (
        ref TEXT PRIMARY KEY,
        chat_id INTEGER,
        username TEXT,
        lang TEXT,
        plan TEXT,
        amount_cents INTEGER,
        status TEXT DEFAULT 'awaiting_tx',
        txid TEXT,
        access_code TEXT,
        expires_at INTEGER,
        created_at INTEGER,
        decided_by INTEGER
    )""")
    conn.commit()
    return conn

def parse_payload(payload):
    try:
        parts = payload.split("_")
        if len(parts) < 3:
            return None
        ref = "_".join(parts[:-2])
        plan = parts[-2]
        cents = int(parts[-1])
        if plan not in ("one", "month", "three"):
            return None
        return ref, plan, cents
    except Exception:
        return None

def create_order(conn, ref, chat_id, username, lang, plan, cents):
    cur = conn.execute("SELECT * FROM orders WHERE ref=?", (ref,))
    row = cur.fetchone()
    if row:
        if row["chat_id"] != chat_id:
            return None
        return dict(row)
    conn.execute("INSERT INTO orders (ref, chat_id, username, lang, plan, amount_cents, created_at) VALUES (?,?,?,?,?,?,?)",
                 (ref, chat_id, username, lang, plan, cents, int(time.time())))
    conn.commit()
    return dict(conn.execute("SELECT * FROM orders WHERE ref=?", (ref,)).fetchone())

def latest_awaiting(conn, chat_id):
    row = conn.execute("SELECT * FROM orders WHERE chat_id=? AND status='awaiting_tx' ORDER BY created_at DESC LIMIT 1", (chat_id,)).fetchone()
    return dict(row) if row else None

def set_txid(conn, ref, chat_id, txid):
    txid = txid.strip()
    if len(txid) != 64 or not all(c in string.hexdigits for c in txid):
        raise ValueError("format")
    dup = conn.execute("SELECT * FROM orders WHERE txid=? AND ref!=?", (txid, ref)).fetchone()
    if dup:
        raise ValueError("duplicate")
    conn.execute("UPDATE orders SET txid=?, status='pending' WHERE ref=? AND chat_id=?", (txid, ref, chat_id))
    conn.commit()
    return dict(conn.execute("SELECT * FROM orders WHERE ref=?", (ref,)).fetchone())

def pending(conn):
    return [dict(r) for r in conn.execute("SELECT * FROM orders WHERE status='pending' ORDER BY created_at ASC").fetchall()]

def stats(conn):
    counts = {}
    for r in conn.execute("SELECT status, COUNT(*) c FROM orders GROUP BY status").fetchall():
        counts[r["status"]] = r["c"]
    total = conn.execute("SELECT COALESCE(SUM(amount_cents),0) FROM orders WHERE status='approved'").fetchone()[0]
    active = conn.execute("SELECT COUNT(*) FROM orders WHERE status='approved' AND (expires_at IS NULL OR expires_at > ?)", (int(time.time()),)).fetchone()[0]
    return counts, total, active

def find(conn, key):
    row = conn.execute("SELECT * FROM orders WHERE ref=? OR access_code=?", (key, key)).fetchone()
    return dict(row) if row else None

def approve(conn, ref, admin_id):
    row = conn.execute("SELECT * FROM orders WHERE ref=? AND status='pending'", (ref,)).fetchone()
    if not row:
        return None
    order = dict(row)
    code = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(8))
    days = {"one": None, "month": 30, "three": 90}[order["plan"]]
    expires = int(time.time()) + days*86400 if days else None
    conn.execute("UPDATE orders SET status='approved', access_code=?, expires_at=?, decided_by=? WHERE ref=?", (code, expires, admin_id, ref))
    conn.commit()
    order.update(status="approved", access_code=code, expires_at=expires)
    return order

def reject(conn, ref, admin_id):
    row = conn.execute("SELECT * FROM orders WHERE ref=? AND status='pending'", (ref,)).fetchone()
    if not row:
        return None
    conn.execute("UPDATE orders SET status='rejected', decided_by=? WHERE ref=?", (admin_id, ref))
    conn.commit()
    order = dict(row)
    order["status"] = "rejected"
    return order

def revoke(conn, code, admin_id):
    row = conn.execute("SELECT * FROM orders WHERE access_code=? AND status='approved'", (code,)).fetchone()
    if not row:
        return None
    conn.execute("UPDATE orders SET status='revoked', decided_by=? WHERE access_code=?", (admin_id, code))
    conn.commit()
    return dict(row)
