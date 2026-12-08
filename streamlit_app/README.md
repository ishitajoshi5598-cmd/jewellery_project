# Jewellery Marketing Studio — Streamlit Dashboard

A standalone Streamlit dashboard for planning and tracking jewellery social
media content. It is separate from the Django app in the repository root and
uses its own local SQLite database.

## Features

- Elegant dark + gold luxury theme with responsive layout
- Dashboard overview with totals, pending/published counts and next 7 days
- Product image upload with preview and validation
- Product name and caption editor with character count
- Instagram / Facebook / Pinterest selection
- Date and time scheduler with future-date validation
- Scheduled posts library with search and status/platform filters
- Pending / published badges, manual publish toggle and delete
- Upcoming schedule preview with thumbnails
- Local SQLite persistence and image storage

## Setup

From the repository root:

```powershell
python -m pip install -r streamlit_app/requirements.txt
```

## Run

```powershell
cd streamlit_app
streamlit run app.py
```

Then open the URL Streamlit prints (usually http://localhost:8501).

> Running from inside `streamlit_app/` lets Streamlit pick up
> `.streamlit/config.toml`. The custom CSS still applies if you run
> `streamlit run streamlit_app/app.py` from the repository root.

## Files

| File | Purpose |
| --- | --- |
| `app.py` | Dashboard UI and interactions |
| `db.py` | SQLite schema and queries |
| `media.py` | Upload validation, storage and thumbnails |
| `assets/styles.css` | Luxury theme and responsive styling |
| `.streamlit/config.toml` | Streamlit base theme |
| `data/posts.db` | Local database (created automatically) |
| `uploads/` | Uploaded product images (created automatically) |

## Data notes

- Everything is stored locally; no social platform APIs are called. Publishing
  is tracked as a status.
- Times are saved as local naive timestamps and displayed in local time.
- Uploaded images are limited to PNG, JPG, JPEG or WEBP, up to 8 MB.
- To reset the dashboard, stop Streamlit and delete `data/posts.db` and the
  contents of `uploads/`.
