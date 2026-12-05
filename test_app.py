import os
import sqlite3
import tempfile
import unittest
from contextlib import closing

_tmp = tempfile.TemporaryDirectory()
os.environ["PROPERTY_DB"] = os.path.join(_tmp.name, "test.db")

from app import app, init_db  # noqa: E402

DB = os.environ["PROPERTY_DB"]


class ListingTests(unittest.TestCase):
    def setUp(self):
        app.testing = True
        self.client = app.test_client()
        with closing(sqlite3.connect(DB)) as db:
            db.execute("DELETE FROM inquiries")
            db.execute("DELETE FROM properties")
            db.commit()

    def add(self, title="Test home", price="200000", bedrooms="2", location="Riverside"):
        return self.client.post("/listings/new", data={
            "title": title, "description": "Nice place", "price": price,
            "bedrooms": bedrooms, "bathrooms": "1", "location": location,
            "property_type": "House"})

    def seed_one(self, **overrides):
        values = {"title": "Sea view", "description": "", "price": 300000, "bedrooms": 3,
                  "bathrooms": 2, "location": "Riverside", "property_type": "Apartment"}
        values.update(overrides)
        with closing(sqlite3.connect(DB)) as db:
            cursor = db.execute(
                "INSERT INTO properties (title, description, price, bedrooms, bathrooms, location, property_type)"
                " VALUES (:title, :description, :price, :bedrooms, :bathrooms, :location, :property_type)", values)
            db.commit()
            return cursor.lastrowid

    def test_index_and_price_filter(self):
        self.seed_one(title="Cheap flat", price=100000, bedrooms=1)
        self.seed_one(title="Posh villa", price=900000, bedrooms=5)
        body = self.client.get("/").get_data(as_text=True)
        self.assertIn("Cheap flat", body)
        self.assertIn("Posh villa", body)
        body = self.client.get("/?min_price=500000&bedrooms=4").get_data(as_text=True)
        self.assertNotIn("Cheap flat", body)
        self.assertIn("Posh villa", body)

    def test_location_and_keyword_filters(self):
        self.seed_one(title="Lake house", location="Hillcrest")
        self.seed_one(title="City flat", location="Central")
        body = self.client.get("/?location=Central").get_data(as_text=True)
        self.assertNotIn("Lake house", body)
        self.assertIn("City flat", body)
        body = self.client.get("/?q=Lake").get_data(as_text=True)
        self.assertIn("Lake house", body)
        self.assertNotIn("City flat", body)

    def test_create_edit_and_delete(self):
        response = self.add()
        self.assertEqual(response.status_code, 302)
        pid = response.headers["Location"].rsplit("/", 1)[-1]
        body = self.client.get(f"/property/{pid}").get_data(as_text=True)
        self.assertIn("Test home", body)
        response = self.client.post(f"/listings/{pid}/edit", data={
            "title": "Renamed home", "description": "", "price": "250000",
            "bedrooms": "3", "bathrooms": "2", "location": "Old Town",
            "property_type": "Townhouse"})
        self.assertEqual(response.status_code, 302)
        self.assertIn("Renamed home", self.client.get(f"/property/{pid}").get_data(as_text=True))
        self.client.post(f"/listings/{pid}/delete")
        self.assertEqual(self.client.get(f"/property/{pid}").status_code, 404)

    def test_create_validation(self):
        self.assertEqual(self.add(title="").status_code, 400)
        self.assertEqual(self.add(price="0").status_code, 400)
        self.assertEqual(self.add(price="abc").status_code, 400)
        with closing(sqlite3.connect(DB)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM properties").fetchone()[0], 0)

    def test_inquiry_validation_and_success(self):
        pid = self.seed_one()
        url = f"/property/{pid}/inquire"
        self.assertEqual(self.client.post(url, data={"name": "", "email": "a@b.com", "message": "Hi"}).status_code, 400)
        self.assertEqual(self.client.post(url, data={"name": "Ada", "email": "bad", "message": "Hi"}).status_code, 400)
        response = self.client.post(url, data={"name": "Ada", "email": "ada@example.com", "message": "Viewing?"})
        self.assertEqual(response.status_code, 302)
        body = self.client.get("/inquiries").get_data(as_text=True)
        self.assertIn("Ada", body)
        self.assertIn("Sea view", body)

    def test_seed_runs_once(self):
        init_db()
        with closing(sqlite3.connect(DB)) as db:
            first = db.execute("SELECT COUNT(*) FROM properties").fetchone()[0]
        init_db()
        with closing(sqlite3.connect(DB)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM properties").fetchone()[0], first)
        self.assertGreaterEqual(first, 5)


if __name__ == "__main__":
    unittest.main()