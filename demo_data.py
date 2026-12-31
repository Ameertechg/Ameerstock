"""Fictional inventory for the public demonstration."""
from datetime import datetime, timedelta
import stock_store as store


def seed_demo(path):
    products = [
        ("Arabica coffee", 6500, 4200, 28, "Food"),
        ("Green tea", 3800, 2400, 19, "Drinks"),
        ("Oat milk", 2900, 1800, 5, "Drinks"),
        ("Dark chocolate", 4500, 2900, 16, "Food"),
        ("Vanilla syrup", 5200, 3400, 4, "Food"),
    ]
    for name, price, cost, quantity, category in products:
        store.add_product(name, price, quantity, category, "New", True, "", path, unit_cost=cost)
    by_name = {p["name"]: p["id"] for p in store.products(path)}
    for days, name, quantity in [(3, "Arabica coffee", 3), (2, "Green tea", 2),
                                  (1, "Dark chocolate", 4), (0, "Arabica coffee", 2)]:
        store.move_stock(by_name[name], "Sale", quantity, path)
        with store.connection(path) as db:
            stamp = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
            db.execute("UPDATE transactions SET timestamp=? WHERE id=(SELECT MAX(id) FROM transactions)", (stamp,))
