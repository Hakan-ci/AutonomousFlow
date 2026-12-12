"""SQLite storage (D6-A) with a deterministic demo seed."""
import datetime as dt
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "autonomousflow.db"

SCHEMA = """
CREATE TABLE suppliers(id INTEGER PRIMARY KEY, name TEXT, match_keys TEXT);
CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT, unit TEXT, stock REAL,
    reorder_level REAL, last_confirmed_at TEXT, last_confirmed_source TEXT);
CREATE TABLE aliases(id INTEGER PRIMARY KEY, product_id INT, alias TEXT, learned INT DEFAULT 0);
CREATE TABLE prices(id INTEGER PRIMARY KEY, supplier_id INT, product_id INT, unit_price REAL,
    date TEXT, source TEXT);
CREATE TABLE purchase_orders(id INTEGER PRIMARY KEY, supplier_id INT, status TEXT, eta TEXT,
    eta_confident INT DEFAULT 0, created_at TEXT);
CREATE TABLE po_lines(id INTEGER PRIMARY KEY, po_id INT, product_id INT, qty REAL, agreed_price REAL);
CREATE TABLE documents(id INTEGER PRIMARY KEY, kind TEXT, doc_no TEXT UNIQUE, supplier_id INT,
    po_id INT, data TEXT, created_at TEXT);
CREATE TABLE doc_lines(id INTEGER PRIMARY KEY, document_id INT, raw_name TEXT, product_id INT,
    qty REAL, unit_price REAL, match_score REAL, match_method TEXT);
CREATE TABLE stock_movements(id INTEGER PRIMARY KEY, product_id INT, delta REAL, reason TEXT,
    po_id INT, source TEXT, created_at TEXT);
CREATE TABLE discrepancies(id INTEGER PRIMARY KEY, po_id INT, supplier_id INT, product_id INT,
    type TEXT, detail TEXT, amount REAL, status TEXT, UNIQUE(po_id, product_id, type));
CREATE TABLE reservations(id INTEGER PRIMARY KEY, customer TEXT, product_id INT, qty REAL,
    po_line_id INT, status TEXT, created_at TEXT);
CREATE TABLE messages(id INTEGER PRIMARY KEY, pane TEXT, direction TEXT, text TEXT,
    voice INT DEFAULT 0, attachment TEXT, created_at TEXT);
CREATE TABLE events(id INTEGER PRIMARY KEY, stage TEXT, text TEXT, created_at TEXT);
CREATE TABLE pending(pane TEXT PRIMARY KEY, data TEXT);
CREATE TABLE demand(id INTEGER PRIMARY KEY, product_id INT, query TEXT, outcome TEXT, created_at TEXT);
"""

TABLES = ["suppliers", "products", "aliases", "prices", "purchase_orders", "po_lines", "documents",
          "doc_lines", "stock_movements", "discrepancies", "reservations", "messages", "events",
          "pending", "demand"]


class DB:
    def __init__(self, path=DB_PATH):
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row

    def q(self, sql, args=()):
        return [dict(r) for r in self.conn.execute(sql, args).fetchall()]

    def one(self, sql, args=()):
        r = self.conn.execute(sql, args).fetchone()
        return dict(r) if r else None

    def x(self, sql, args=()):
        cur = self.conn.execute(sql, args)
        self.conn.commit()
        return cur.lastrowid

    def reset(self, now: dt.datetime):
        for t in TABLES:
            self.conn.execute(f"DROP TABLE IF EXISTS {t}")
        self.conn.executescript(SCHEMA)
        seed(self, now)
        self.conn.commit()


def seed(db: DB, now: dt.datetime):
    def ago(days):
        return (now - dt.timedelta(days=days)).isoformat(timespec="seconds")

    db.conn.executemany("INSERT INTO suppliers VALUES (?,?,?)", [
        (1, "Ahmet Toptan", "ahmet"),
        (2, "Ege Temizlik Dağıtım", "ege"),
        (3, "Yıldız Gıda", "yıldız"),
    ])
    # (id, name, unit, stock, reorder, last confirmed days ago, source)
    products = [
        (1, "Matik Deterjan 4kg", "koli", 0, 5, 0.2, "sayım"),
        (2, "Bulaşık Deterjanı 750ml", "koli", 14, 5, 0.5, "sayım"),
        (3, "Şampuan 500ml", "koli", 9, 4, 12, "sayım"),       # stale -> low confidence
        (4, "Çamaşır Suyu 1L", "koli", 22, 6, 3, "sayım"),     # medium confidence
        (5, "Peçete 100'lü", "koli", 40, 10, 0.3, "sayım"),
    ]
    db.conn.executemany("INSERT INTO products VALUES (?,?,?,?,?,?,?)",
                        [(i, n, u, s, r, ago(d), src) for i, n, u, s, r, d, src in products])
    aliases = {
        1: ["matik deterjan 4kg limon", "matik deterjan", "deterjan", "çamaşır deterjanı"],
        2: ["bulaşık deterjanı 750ml", "bulaşık deterjanı", "bulaşık"],
        3: ["şampuan 500ml", "şampuan"],
        4: ["çamaşır suyu 1l", "çamaşır suyu"],
        5: ["peçete 100", "peçete"],
    }
    db.conn.executemany("INSERT INTO aliases(product_id, alias) VALUES (?,?)",
                        [(p, a) for p, al in aliases.items() for a in al])
    # ~3 months of price history (SPEC B1 onboarding import, seeded).
    db.conn.executemany(
        "INSERT INTO prices(supplier_id, product_id, unit_price, date, source) VALUES (?,?,?,?,?)", [
            (1, 1, 820, ago(90), "fatura"), (1, 1, 830, ago(60), "fatura"), (1, 1, 840, ago(30), "fatura"),
            (2, 1, 785, ago(25), "fatura"),
            (1, 2, 310, ago(30), "fatura"), (3, 2, 335, ago(40), "fatura"),
            (1, 3, 450, ago(45), "fatura"), (2, 4, 180, ago(20), "fatura"), (3, 5, 95, ago(15), "fatura"),
        ])
