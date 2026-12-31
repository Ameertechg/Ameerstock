import tempfile
import unittest
import sqlite3
from contextlib import closing
from pathlib import Path

import stock_store as store


class StockStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "test.db"
        store.initialize(self.db)
        store.add_product("Rice", 1200, 10, "Food", "New", True, "", self.db)
        self.id = store.products(self.db)[0]["id"]

    def test_stock_movements_and_history(self):
        self.assertEqual(store.move_stock(self.id, "Sale", 3, self.db), 7)
        self.assertEqual(store.move_stock(self.id, "Restock", 2, self.db), 9)
        events = store.history(self.db)
        self.assertEqual([e["action_type"] for e in events], ["Restock", "Sale", "Initial Stock"])
        self.assertEqual(events[1]["total_amount"], 3600)

    def test_invalid_sale_leaves_stock_and_history_unchanged(self):
        with self.assertRaises(ValueError):
            store.move_stock(self.id, "Sale", 11, self.db)
        self.assertEqual(store.products(self.db)[0]["quantity"], 10)
        self.assertEqual(len(store.history(self.db)), 1)

    def test_edit_unavailable_and_delete_preserves_history(self):
        store.edit_product(self.id, "Rice bag", 1500, "Food", "New", False, "", self.db)
        with self.assertRaises(ValueError):
            store.move_stock(self.id, "Sale", 1, self.db)
        store.remove_product(self.id, self.db)
        self.assertEqual(store.products(self.db), [])
        self.assertEqual(len(store.history(self.db)), 1)

    def test_threshold_persists(self):
        self.assertEqual(store.low_stock_threshold(self.db), 5)
        store.set_low_stock_threshold(12, self.db)
        store.initialize(self.db)
        self.assertEqual(store.low_stock_threshold(self.db), 12)

    def test_weighted_cost_and_sale_profit_snapshot(self):
        store.edit_product(self.id, "Rice", 1500, "Food", "New", True, "", self.db, unit_cost=800)
        store.move_stock(self.id, "Restock", 10, self.db, purchase_cost=1000)
        self.assertEqual(store.products(self.db)[0]["unit_cost"], 900)
        store.move_stock(self.id, "Sale", 3, self.db)
        sale = store.history(self.db)[0]
        self.assertEqual(sale["profit_amount"], 1800)
        self.assertEqual(sale["unit_cost"], 900)
        store.edit_product(self.id, "Rice", 1700, "Food", "New", True, "", self.db, unit_cost=1100)
        self.assertEqual(store.history(self.db)[0]["profit_amount"], 1800)

    def test_unknown_cost_is_never_invented(self):
        store.move_stock(self.id, "Restock", 2, self.db, purchase_cost=700)
        self.assertIsNone(store.products(self.db)[0]["unit_cost"])
        store.move_stock(self.id, "Sale", 1, self.db)
        self.assertIsNone(store.history(self.db)[0]["profit_amount"])

    def test_legacy_database_migration(self):
        old = Path(self.temp.name) / "legacy.db"
        with closing(sqlite3.connect(old)) as db:
            db.executescript("""
                CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT, price REAL,
                    quantity INTEGER, category TEXT, condition TEXT, available INTEGER, description TEXT);
                CREATE TABLE transactions (id INTEGER PRIMARY KEY, product_name TEXT, action_type TEXT,
                    quantity_changed INTEGER, total_amount REAL, timestamp TEXT);
                INSERT INTO products VALUES (1, 'Rice', 100, 5, 'Food', 'New', 1, '');
                INSERT INTO transactions VALUES (1, 'Rice', 'Sale', 2, 200, '2026-01-01 12:00:00');
            """)
        store.initialize(old)
        store.initialize(old)
        self.assertIsNone(store.products(old)[0]["unit_cost"])
        self.assertIsNone(store.history(old)[0]["profit_amount"])
        self.assertEqual(store.history(old)[0]["total_amount"], 200)


if __name__ == "__main__":
    unittest.main()
