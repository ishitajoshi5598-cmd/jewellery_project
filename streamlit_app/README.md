# Jewellery Marketing Studio — Streamlit Dashboard

A standalone Streamlit dashboard for planning and tracking jewellery social
media content. It is separate from the Django app in the repository root and
uses its own local SQLite database.

## Features

- Elegant dark + gold luxury theme with responsive layout
- Dashboard overview with totals, pending/published counts and due posts
- Product image upload with preview and validation
- Product name, caption editor and hashtag field
- Instagram / Facebook / Pinterest selection
- Date and time scheduler with future-date validation
- Scheduled posts library with search and status/platform filters
- Pending / published badges, manual publish toggle and delete
- Upcoming schedule preview with thumbnails
- Local SQLite persistence and image storage
- Instagram tab for safe, manual publishing:
  - Connect Instagram guidance and an **Open Instagram** link
  - Due-post reminders (banner + toast) with a 60-second auto-check
  - Full image, caption and hashtag preview for due posts
  - **Copy Caption** button with a copy-ready fallback
  - **Mark as Published** workflow and publishing history timeline

## Manual Instagram publishing

This app intentionally does **not** use the Instagram API, does not store
Instagram credentials, and does not automate logins or publishing with Selenium
or Playwright. You remain in control of the browser session:

1. Open the **Instagram** tab and click **Open Instagram**.
2. Sign in to Instagram yourself in the browser.
3. Copy the caption from the dashboard and publish the image manually.
4. Return to the dashboard and click **Mark as Published**.

When a post's scheduled time arrives, the dashboard shows a due banner and an
in-app toast. It re-checks every 60 seconds while the page is open. No external
notification service is used.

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
  is tracked as a status and an activity log.
- Existing databases from earlier versions are migrated automatically with new
  `hashtags`, `published_at` and `post_events` fields.
- Times are saved as local naive timestamps and displayed in local time.
- Uploaded images are limited to PNG, JPG, JPEG or WEBP, up to 8 MB.
- Instagram credentials are never requested, stored or transmitted.
- To reset the dashboard, stop Streamlit and delete `data/posts.db` and the
  contents of `uploads/`.
