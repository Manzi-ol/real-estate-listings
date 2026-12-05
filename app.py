#!/usr/bin/env python3
"""Real estate listings with filters and inquiries. Project #73."""
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from flask import Flask, abort, flash, g, redirect, render_template, request, url_for

DB_PATH = Path(os.environ.get("PROPERTY_DB", "properties.db"))
TYPES = ["Apartment", "House", "Townhouse", "Studio"]

app = Flask(__name__)
app.secret_key = "demo-secret-change-me"

SCHEMA = """
CREATE TABLE IF NOT EXISTS properties (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    price INTEGER NOT NULL,
    bedrooms INTEGER NOT NULL DEFAULT 0,
    bathrooms INTEGER NOT NULL DEFAULT 1,
    location TEXT NOT NULL,
    property_type TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS inquiries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    property_id INTEGER NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

SEED = [
    ("Sunny 2-bed near the park", "Bright corner unit with a balcony and secure parking.", 245000, 2, 1, "Riverside", "Apartment"),
    ("Modern family house", "Four bedrooms, garden and a double garage in a quiet street.", 480000, 4, 2, "Hillcrest", "House"),
    ("Compact studio", "Walk to the station, ideal first home or rental.", 129000, 0, 1, "Central", "Studio"),
    ("Renovated townhouse", "New kitchen, two bathrooms and a private courtyard.", 355000, 3, 2, "Old Town", "Townhouse"),
    ("Lakeview apartment", "Top floor unit with lake views and a shared pool.", 298000, 2, 2, "Riverside", "Apartment"),
    ("Garden cottage", "Two quiet bedrooms, large garden, pet friendly.", 219000, 2, 1, "Hillcrest", "House"),
]


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    with closing(sqlite3.connect(DB_PATH)) as db:
        db.executescript(SCHEMA)
        if db.execute("SELECT COUNT(*) FROM properties").fetchone()[0] == 0:
            db.executemany(
                "INSERT INTO properties (title, description, price, bedrooms, bathrooms, location, property_type)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)", SEED)
            db.execute(
                "INSERT INTO inquiries (property_id, name, email, message)"
                " VALUES (1, 'Maya Chen', 'maya@example.com', 'Is the parking included?')")
        db.commit()


def clean_listing(form):
    title = (form.get("title") or "").strip()
    description = (form.get("description") or "").strip()
    location = (form.get("location") or "").strip()
    ptype = form.get("property_type") or ""
    try:
        price = int(form.get("price") or 0)
        bedrooms = int(form.get("bedrooms") or 0)
        bathrooms = int(form.get("bathrooms") or 0)
    except ValueError:
        return None, "Price, bedrooms and bathrooms must be whole numbers"
    if not title:
        return None, "Title is required"
    if not location:
        return None, "Location is required"
    if ptype not in TYPES:
        return None, "Choose a valid property type"
    if price <= 0:
        return None, "Price must be greater than zero"
    if bedrooms < 0 or bathrooms < 1:
        return None, "Bedrooms cannot be negative and bathrooms must be at least 1"
    return (title, description, price, bedrooms, bathrooms, location, ptype), None


@app.get("/")
def index():
    args = request.args
    where, params = ["1=1"], []
    q = (args.get("q") or "").strip()
    if q:
        where.append("(title LIKE ? OR description LIKE ? OR location LIKE ?)")
        params += [f"%{q}%"] * 3
    location = (args.get("location") or "").strip()
    if location:
        where.append("location = ?")
        params.append(location)
    if (args.get("min_price") or "").isdigit():
        where.append("price >= ?")
        params.append(int(args["min_price"]))
    if (args.get("max_price") or "").isdigit():
        where.append("price <= ?")
        params.append(int(args["max_price"]))
    if (args.get("bedrooms") or "").isdigit():
        where.append("bedrooms >= ?")
        params.append(int(args["bedrooms"]))
    if args.get("property_type") in TYPES:
        where.append("property_type = ?")
        params.append(args["property_type"])
    db = get_db()
    rows = db.execute("SELECT * FROM properties WHERE " + " AND ".join(where) + " ORDER BY price", params).fetchall()
    locations = [r["location"] for r in db.execute("SELECT DISTINCT location FROM properties ORDER BY location")]
    return render_template("index.html", properties=rows, locations=locations, types=TYPES, filters=args)


@app.get("/property/<int:pid>")
def detail(pid):
    prop = get_db().execute("SELECT * FROM properties WHERE id = ?", (pid,)).fetchone()
    if prop is None:
        abort(404)
    return render_template("detail.html", p=prop, form={}, error="")


@app.post("/property/<int:pid>/inquire")
def inquire(pid):
    prop = get_db().execute("SELECT * FROM properties WHERE id = ?", (pid,)).fetchone()
    if prop is None:
        abort(404)
    name = (request.form.get("name") or "").strip()
    email = (request.form.get("email") or "").strip()
    message = (request.form.get("message") or "").strip()
    error = ""
    if not name:
        error = "Please enter your name"
    elif "@" not in email or "." not in email.split("@")[-1]:
        error = "Please enter a valid email address"
    elif not message:
        error = "Please add a short message"
    if error:
        return render_template("detail.html", p=prop, form=request.form, error=error), 400
    db = get_db()
    db.execute("INSERT INTO inquiries (property_id, name, email, message) VALUES (?, ?, ?, ?)",
               (pid, name, email, message))
    db.commit()
    flash("Your inquiry was sent. The agent will reply by email.")
    return redirect(url_for("detail", pid=pid))


@app.route("/listings/new", methods=["GET", "POST"])
def create():
    if request.method == "POST":
        values, error = clean_listing(request.form)
        if error:
            return render_template("form.html", p=None, form=request.form, types=TYPES, error=error), 400
        db = get_db()
        cursor = db.execute(
            "INSERT INTO properties (title, description, price, bedrooms, bathrooms, location, property_type)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)", values)
        db.commit()
        flash("Listing published.")
        return redirect(url_for("detail", pid=cursor.lastrowid))
    return render_template("form.html", p=None, form={}, types=TYPES, error="")


@app.route("/listings/<int:pid>/edit", methods=["GET", "POST"])
def edit(pid):
    prop = get_db().execute("SELECT * FROM properties WHERE id = ?", (pid,)).fetchone()
    if prop is None:
        abort(404)
    if request.method == "POST":
        values, error = clean_listing(request.form)
        if error:
            return render_template("form.html", p=prop, form=request.form, types=TYPES, error=error), 400
        db = get_db()
        db.execute(
            "UPDATE properties SET title=?, description=?, price=?, bedrooms=?, bathrooms=?, location=?,"
            " property_type=? WHERE id=?", values + (pid,))
        db.commit()
        flash("Listing updated.")
        return redirect(url_for("detail", pid=pid))
    return render_template("form.html", p=prop, form=dict(prop), types=TYPES, error="")


@app.post("/listings/<int:pid>/delete")
def remove(pid):
    db = get_db()
    db.execute("DELETE FROM properties WHERE id = ?", (pid,))
    db.commit()
    flash("Listing deleted.")
    return redirect(url_for("index"))


@app.get("/inquiries")
def inquiries():
    rows = get_db().execute(
        "SELECT inquiries.*, properties.title FROM inquiries"
        " JOIN properties ON properties.id = inquiries.property_id ORDER BY inquiries.id DESC").fetchall()
    return render_template("inquiries.html", inquiries=rows)


init_db()

if __name__ == "__main__":
    app.run(debug=True)