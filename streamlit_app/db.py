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


def init_db() -> None:
    """Create the posts table and indexes if they do not exist yet."""
    with _connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_name TEXT NOT NULL,
                caption TEXT NOT NULL DEFAULT '',
                platform TEXT NOT NULL,
                image_path TEXT,
                scheduled_at TEXT NOT NULL,
                published INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_posts_scheduled ON posts (scheduled_at)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_posts_published ON posts (published)"
        )


def add_post(
    *,
    product_name: str,
    caption: str,
    platform: str,
    image_path: str | None,
    scheduled_at: datetime,
) -> int:
    with _connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO posts
                (product_name, caption, platform, image_path, scheduled_at, published, created_at)
            VALUES (?, ?, ?, ?, ?, 0, ?)
            """,
            (
                product_name,
                caption,
                platform,
                image_path,
                scheduled_at.isoformat(timespec="minutes"),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        return int(cursor.lastrowid)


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
        clauses.append("(product_name LIKE ? OR caption LIKE ?)")
        params.extend([like, like])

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
    with _connect() as connection:
        connection.execute(
            "UPDATE posts SET published = ? WHERE id = ?",
            (1 if published else 0, post_id),
        )


def delete_post(post_id: int) -> str | None:
    """Delete a post and return its stored image filename, if any."""
    with _connect() as connection:
        row = connection.execute(
            "SELECT image_path FROM posts WHERE id = ?", (post_id,)
        ).fetchone()
        connection.execute("DELETE FROM posts WHERE id = ?", (post_id,))
    return row["image_path"] if row else None


def get_stats() -> dict[str, int]:
    now = datetime.now()
    week_ahead = now + timedelta(days=7)

    with _connect() as connection:
        row = connection.execute(
            """
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(published = 0), 0) AS pending,
                COALESCE(SUM(published = 1), 0) AS published
            FROM posts
            """
        ).fetchone()
        upcoming = connection.execute(
            """
            SELECT COUNT(*) FROM posts
            WHERE published = 0 AND scheduled_at >= ? AND scheduled_at <= ?
            """,
            (
                now.isoformat(timespec="minutes"),
                week_ahead.isoformat(timespec="minutes"),
            ),
        ).fetchone()[0]

    return {
        "total": int(row["total"]),
        "pending": int(row["pending"]),
        "published": int(row["published"]),
        "upcoming": int(upcoming),
    }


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
