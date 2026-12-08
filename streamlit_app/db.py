"""SQLite persistence for the jewellery marketing dashboard."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("JEWELLERY_DATA_DIR", BASE_DIR / "data"))
DB_PATH = Path(os.environ.get("JEWELLERY_DB_PATH", DATA_DIR / "posts.db"))

PLATFORMS = ("Instagram", "Facebook", "Pinterest")
INSTAGRAM_URL = "https://www.instagram.com/"


@contextmanager
def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def _columns(connection: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}


def _log_event(
    connection: sqlite3.Connection,
    *,
    post_id: int,
    product_name: str,
    platform: str,
    action: str,
) -> None:
    connection.execute(
        """
        INSERT INTO post_events (post_id, product_name, platform, action, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            post_id,
            product_name,
            platform,
            action,
            datetime.now().isoformat(timespec="seconds"),
        ),
    )


def init_db() -> None:
    """Create tables/indexes and migrate older databases in place."""
    with _connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_name TEXT NOT NULL,
                caption TEXT NOT NULL DEFAULT '',
                hashtags TEXT NOT NULL DEFAULT '',
                platform TEXT NOT NULL,
                image_path TEXT,
                scheduled_at TEXT NOT NULL,
                published INTEGER NOT NULL DEFAULT 0,
                published_at TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS post_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id INTEGER,
                product_name TEXT NOT NULL,
                platform TEXT NOT NULL,
                action TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )

        # Migrate databases created by earlier versions of the dashboard.
        columns = _columns(connection, "posts")
        if "hashtags" not in columns:
            connection.execute(
                "ALTER TABLE posts ADD COLUMN hashtags TEXT NOT NULL DEFAULT ''"
            )
        if "published_at" not in columns:
            connection.execute("ALTER TABLE posts ADD COLUMN published_at TEXT")

        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_posts_scheduled ON posts (scheduled_at)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_posts_published ON posts (published)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_events_created ON post_events (created_at)"
        )


def add_post(
    *,
    product_name: str,
    caption: str,
    platform: str,
    image_path: str | None,
    scheduled_at: datetime,
    hashtags: str = "",
) -> int:
    with _connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO posts
                (product_name, caption, hashtags, platform, image_path,
                 scheduled_at, published, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                product_name,
                caption,
                hashtags,
                platform,
                image_path,
                scheduled_at.isoformat(timespec="minutes"),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        post_id = int(cursor.lastrowid)
        _log_event(
            connection,
            post_id=post_id,
            product_name=product_name,
            platform=platform,
            action="scheduled",
        )
        return post_id


def list_posts(
    *,
    status: str = "All",
    platform: str = "All",
    search: str = "",
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []

    if status == "Pending":
        clauses.append("published = 0")
    elif status == "Published":
        clauses.append("published = 1")

    if platform != "All":
        clauses.append("platform = ?")
        params.append(platform)

    if search.strip():
        like = f"%{search.strip()}%"
        clauses.append("(product_name LIKE ? OR caption LIKE ? OR hashtags LIKE ?)")
        params.extend([like, like, like])

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"""
        SELECT * FROM posts
        {where}
        ORDER BY
            published ASC,
            CASE WHEN published = 0 THEN scheduled_at END ASC,
            CASE WHEN published = 1 THEN scheduled_at END DESC
    """

    with _connect() as connection:
        rows = connection.execute(query, params).fetchall()

    return [dict(row) for row in rows]


def update_status(post_id: int, published: bool) -> None:
    now = datetime.now().isoformat(timespec="seconds")
    action = "published" if published else "unpublished"

    with _connect() as connection:
        row = connection.execute(
            "SELECT product_name, platform FROM posts WHERE id = ?", (post_id,)
        ).fetchone()
        if row is None:
            return

        connection.execute(
            "UPDATE posts SET published = ?, published_at = ? WHERE id = ?",
            (1 if published else 0, now if published else None, post_id),
        )
        _log_event(
            connection,
            post_id=post_id,
            product_name=row["product_name"],
            platform=row["platform"],
            action=action,
        )


def delete_post(post_id: int) -> str | None:
    """Delete a post, log the event and return its stored image filename."""
    with _connect() as connection:
        row = connection.execute(
            "SELECT product_name, platform, image_path FROM posts WHERE id = ?",
            (post_id,),
        ).fetchone()
        if row is None:
            return None

        connection.execute("DELETE FROM posts WHERE id = ?", (post_id,))
        _log_event(
            connection,
            post_id=post_id,
            product_name=row["product_name"],
            platform=row["platform"],
            action="deleted",
        )
        return row["image_path"]


def get_stats() -> dict[str, int]:
    now = datetime.now()
    week_ahead = now + timedelta(days=7)
    now_iso = now.isoformat(timespec="minutes")

    with _connect() as connection:
        row = connection.execute(
            """
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(published = 0), 0) AS pending,
                COALESCE(SUM(published = 1), 0) AS published,
                COALESCE(SUM(published = 0 AND scheduled_at <= ?), 0) AS due
            FROM posts
            """,
            (now_iso,),
        ).fetchone()
        upcoming = connection.execute(
            """
            SELECT COUNT(*) FROM posts
            WHERE published = 0 AND scheduled_at >= ? AND scheduled_at <= ?
            """,
            (now_iso, week_ahead.isoformat(timespec="minutes")),
        ).fetchone()[0]

    return {
        "total": int(row["total"]),
        "pending": int(row["pending"]),
        "published": int(row["published"]),
        "due": int(row["due"]),
        "upcoming": int(upcoming),
    }


def due_posts(limit: int | None = None) -> list[dict[str, Any]]:
    """Pending posts whose scheduled time has arrived."""
    query = """
        SELECT * FROM posts
        WHERE published = 0 AND scheduled_at <= ?
        ORDER BY scheduled_at ASC
    """
    params: list[Any] = [datetime.now().isoformat(timespec="minutes")]
    if limit is not None:
        query += " LIMIT ?"
        params.append(limit)

    with _connect() as connection:
        rows = connection.execute(query, params).fetchall()

    return [dict(row) for row in rows]


def upcoming_posts(limit: int = 3) -> list[dict[str, Any]]:
    with _connect() as connection:
        rows = connection.execute(
            """
            SELECT * FROM posts
            WHERE published = 0 AND scheduled_at >= ?
            ORDER BY scheduled_at ASC
            LIMIT ?
            """,
            (datetime.now().isoformat(timespec="minutes"), limit),
        ).fetchall()

    return [dict(row) for row in rows]


def platform_counts() -> dict[str, int]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT platform, COUNT(*) AS count FROM posts GROUP BY platform"
        ).fetchall()

    return {row["platform"]: int(row["count"]) for row in rows}


def recent_events(limit: int = 40) -> list[dict[str, Any]]:
    """Activity log used for publishing history."""
    with _connect() as connection:
        rows = connection.execute(
            """
            SELECT * FROM post_events
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [dict(row) for row in rows]
