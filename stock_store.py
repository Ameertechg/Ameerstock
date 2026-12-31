"""SQLite operations for Ameer Stock."""
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import sqlite3

DB_PATH = Path(__file__).with_name("ameer_stock.db")


@contextmanager
def connection(path=DB_PATH):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize(path=DB_PATH):
    with connection(path) as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL, price REAL NOT NULL, quantity INTEGER NOT NULL,
                category TEXT, condition TEXT, available INTEGER, description TEXT
            );
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_name TEXT NOT NULL, action_type TEXT NOT NULL,
                quantity_changed INTEGER NOT NULL, total_amount REAL NOT NULL,
                timestamp TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS preferences (
                key TEXT PRIMARY KEY, value TEXT NOT NULL
            );
        """)
        # Older databases have no cost information. Leave it unknown on migration.
        for table, column in (("products", "unit_cost"), ("transactions", "unit_cost"),
                              ("transactions", "profit_amount")):
            existing = {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}
            if column not in existing:
                db.execute(f"ALTER TABLE {table} ADD COLUMN {column} REAL")


def products(path=DB_PATH):
    with connection(path) as db:
        return [dict(row) for row in db.execute("SELECT * FROM products ORDER BY name, id")]


def history(path=DB_PATH):
    with connection(path) as db:
        return [dict(row) for row in db.execute("SELECT * FROM transactions ORDER BY id DESC")]


def log_event(db, name, action, quantity, amount, unit_cost=None, profit=None):
    db.execute("""INSERT INTO transactions
        (product_name, action_type, quantity_changed, total_amount, timestamp, unit_cost, profit_amount)
        VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (name, action, quantity, amount, datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
         unit_cost, profit))


def add_product(name, price, quantity, category, condition, available, description, path=DB_PATH, *, unit_cost=None):
    name = name.strip()
    if not name or price <= 0 or quantity < 0 or int(quantity) != quantity:
        raise ValueError("Enter a name, a positive price and a whole nonnegative quantity.")
    validate_cost(unit_cost)
    with connection(path) as db:
        db.execute("""INSERT INTO products
            (name, price, quantity, category, condition, available, description, unit_cost)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (name, price, int(quantity), category, condition, int(available), description, unit_cost))
        if quantity:
            log_event(db, name, "Initial Stock", int(quantity),
                      unit_cost * quantity if unit_cost is not None else 0, unit_cost)


def validate_cost(unit_cost):
    if unit_cost is not None and unit_cost < 0:
        raise ValueError("Purchase cost cannot be negative.")


def move_stock(product_id, action, quantity, path=DB_PATH, *, purchase_cost=None):
    if action not in ("Restock", "Sale") or quantity < 1 or int(quantity) != quantity:
        raise ValueError("Choose an action and a positive whole quantity.")
    validate_cost(purchase_cost)
    with connection(path) as db:
        db.execute("BEGIN IMMEDIATE")
        item = db.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if item is None:
            raise ValueError("Product no longer exists.")
        if action == "Sale" and not item["available"]:
            raise ValueError("This product is marked unavailable.")
        if action == "Sale" and quantity > item["quantity"]:
            raise ValueError("There is not enough stock for this sale.")
        balance = item["quantity"] + (quantity if action == "Restock" else -quantity)
        cost = item["unit_cost"]
        if action == "Restock":
            # Moving weighted-average cost. Unknown existing stock remains unknown.
            if item["quantity"] == 0:
                new_cost = purchase_cost
            elif cost is None or purchase_cost is None:
                new_cost = None
            else:
                new_cost = round((cost * item["quantity"] + purchase_cost * quantity) / balance, 6)
            db.execute("UPDATE products SET quantity = ?, unit_cost = ? WHERE id = ?",
                       (balance, new_cost, product_id))
            log_event(db, item["name"], action, int(quantity),
                      purchase_cost * quantity if purchase_cost is not None else 0, purchase_cost)
        else:
            db.execute("UPDATE products SET quantity = ? WHERE id = ?", (balance, product_id))
            profit = round((item["price"] - cost) * quantity, 2) if cost is not None else None
            log_event(db, item["name"], action, int(quantity), round(item["price"] * quantity, 2), cost, profit)
        return balance


def remove_product(product_id, path=DB_PATH):
    with connection(path) as db:
        result = db.execute("DELETE FROM products WHERE id = ?", (product_id,))
        if not result.rowcount:
            raise ValueError("Product no longer exists.")


def edit_product(product_id, name, price, category, condition, available, description, path=DB_PATH, *, unit_cost=None):
    if not name.strip() or price <= 0:
        raise ValueError("Enter a name and a positive price.")
    validate_cost(unit_cost)
    with connection(path) as db:
        result = db.execute("""UPDATE products SET name=?, price=?, category=?, condition=?,
            available=?, description=?, unit_cost=? WHERE id=?""",
            (name.strip(), price, category, condition, int(available), description, unit_cost, product_id))
        if not result.rowcount:
            raise ValueError("Product no longer exists.")


def low_stock_threshold(path=DB_PATH):
    with connection(path) as db:
        row = db.execute("SELECT value FROM preferences WHERE key='low_stock_threshold'").fetchone()
        return int(row[0]) if row else 5


def set_low_stock_threshold(value, path=DB_PATH):
    if value < 0 or int(value) != value:
        raise ValueError("Enter a whole nonnegative threshold.")
    with connection(path) as db:
        db.execute("INSERT OR REPLACE INTO preferences (key, value) VALUES (?, ?)",
                   ("low_stock_threshold", str(int(value))))
