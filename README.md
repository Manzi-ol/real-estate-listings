# Real Estate Listings

> Project #73 - [Manzi's 100 GitHub Projects Roadmap](https://github.com/Manzi-ol)

A small property portal: publish listings, search them by price, bedrooms and
location, and capture buyer inquiries.

## Features

- Listing grid with price, bedrooms, bathrooms and location
- Combined filters: keyword, location, type, price range, minimum bedrooms
- Property detail page with an inquiry form
- Full listing CRUD: create, read, update, delete
- Inquiry inbox with the property each message belongs to
- Server-side validation for prices, emails and required fields
- Demo listings seeded automatically on first run

## Install and run

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

App: http://127.0.0.1:5000

## Test

```bash
python -m unittest -v
```

## Structure

| File | Purpose |
|------|---------|
| `app.py` | Schema, routes, validation and seeding |
| `templates/index.html` | Filters and listing grid |
| `templates/detail.html` | Property page and inquiry form |
| `templates/form.html` | Shared create/edit form |
| `templates/inquiries.html` | Inquiry inbox |
| `static/style.css` | Styling |
| `test_app.py` | Tests |

## Filter building

Filters are appended to a single SQL `WHERE` clause with bound parameters, so
user input never reaches the query string:

```python
where.append("price >= ?")
params.append(int(raw))
```

---

Built by [Manzi](https://github.com/Manzi-ol) - Phase 4: Full Stack & Impact.