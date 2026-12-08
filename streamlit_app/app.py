"""Luxury jewellery social media marketing dashboard (Streamlit)."""

from __future__ import annotations

import html
import json
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from db import (  # noqa: E402
    INSTAGRAM_URL,
    PLATFORMS,
    add_post,
    delete_post,
    due_posts,
    get_stats,
    init_db,
    list_posts,
    platform_counts,
    recent_events,
    upcoming_posts,
    update_status,
)
from media import UPLOAD_DIR, save_upload, thumbnail_uri  # noqa: E402

CSS_PATH = BASE_DIR / "assets" / "styles.css"

EVENT_META = {
    "scheduled": ("Scheduled", "event-scheduled"),
    "published": ("Published", "event-published"),
    "unpublished": ("Returned to pending", "event-pending"),
    "deleted": ("Deleted", "event-deleted"),
}

st.set_page_config(
    page_title="Jewellery Marketing Studio",
    page_icon="💎",
    layout="wide",
    initial_sidebar_state="collapsed",
)

init_db()
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def load_styles() -> None:
    if CSS_PATH.is_file():
        st.markdown(
            f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>",
            unsafe_allow_html=True,
        )


load_styles()

for key, default in (("form_epoch", 0), ("uploader_epoch", 0)):
    st.session_state.setdefault(key, default)
st.session_state.setdefault("notified_due_ids", set())


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def format_datetime(value: str | datetime) -> str:
    moment = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    return moment.strftime("%a, %d %b %Y · %I:%M %p")


def format_short_datetime(value: str | datetime) -> str:
    moment = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    return moment.strftime("%d %b · %I:%M %p")


def relative_label(value: str | datetime) -> str:
    moment = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    seconds = (moment - datetime.now()).total_seconds()

    if seconds < 0:
        return "Overdue"
    if seconds < 3600:
        return f"in {max(1, int(seconds // 60))} min"
    if seconds < 86_400:
        return f"in {int(seconds // 3600)} h"

    days = int(seconds // 86_400)
    if days == 1:
        return "Tomorrow"
    if days < 7:
        return f"In {days} days"
    return moment.strftime("%d %b")


def status_badge(published: int | bool) -> str:
    if published:
        return '<span class="badge badge-published">Published</span>'
    return '<span class="badge badge-pending">Pending</span>'


def combined_caption(post: dict) -> str:
    parts = [
        (post.get("caption") or "").strip(),
        (post.get("hashtags") or "").strip(),
    ]
    return "\n\n".join(part for part in parts if part)


def card_image_html(post: dict) -> str:
    uri = thumbnail_uri(post.get("image_path"))
    alt = html.escape(post["product_name"], quote=True)
    if uri:
        return f'<div class="card-image"><img src="{uri}" alt="{alt}"></div>'
    return '<div class="card-image card-image-empty"><span>◆</span></div>'


def mini_post_html(post: dict) -> str:
    uri = thumbnail_uri(post.get("image_path"), (320, 320))
    if uri:
        thumb = f'<div class="mini-thumb" style="background-image:url(\'{uri}\')"></div>'
    else:
        thumb = '<div class="mini-thumb mini-thumb-empty">◆</div>'

    return f"""
    <div class="mini-post">
        {thumb}
        <div class="mini-body">
            <div class="mini-top">
                <span class="platform-chip">{html.escape(post['platform'])}</span>
                <span class="mini-relative">{relative_label(post['scheduled_at'])}</span>
            </div>
            <div class="mini-title">{html.escape(post['product_name'])}</div>
            <div class="mini-meta">{format_datetime(post['scheduled_at'])}</div>
        </div>
    </div>
    """


def render_metric(label: str, value: int, hint: str) -> None:
    st.markdown(
        f"""
        <div class="metric-card">
            <span class="metric-label">{label}</span>
            <span class="metric-value">{value}</span>
            <span class="metric-hint">{hint}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_empty_state(title: str, copy: str) -> None:
    st.markdown(
        f"""
        <div class="empty-state">
            <div class="empty-mark">◇</div>
            <div class="empty-title">{title}</div>
            <div class="empty-copy">{copy}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_due_notification(due: list[dict]) -> None:
    if not due:
        return

    count = len(due)
    names = ", ".join(html.escape(post["product_name"]) for post in due[:3])
    if count > 3:
        names += f" and {count - 3} more"

    st.markdown(
        f"""
        <div class="due-banner">
            <div class="due-icon">⏰</div>
            <div>
                <div class="due-title">{count} post{"s" if count != 1 else ""} due for publishing</div>
                <div class="due-text">{names} · Open the Instagram tab to copy the caption,
                publish manually, then mark the post as published.</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    notified = st.session_state["notified_due_ids"]
    for post in due[:3]:
        if post["id"] not in notified:
            st.toast(f'"{post["product_name"]}" is due to publish.', icon="⏰")
            notified.add(post["id"])


COPY_TEMPLATE = """
<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
    html, body {{
        margin: 0;
        padding: 0;
        background: transparent;
        font-family: 'Jost', 'Segoe UI', sans-serif;
    }}
    button {{
        width: 100%;
        padding: 10px 14px;
        border-radius: 999px;
        border: 1px solid rgba(201, 162, 75, 0.45);
        background: rgba(201, 162, 75, 0.10);
        color: #f6efe3;
        font-size: 12px;
        font-weight: 500;
        letter-spacing: 0.1em;
        text-transform: uppercase;
        cursor: pointer;
        transition: all 0.2s ease;
    }}
    button:hover {{
        border-color: #e8c97a;
        color: #e8c97a;
        background: rgba(201, 162, 75, 0.18);
    }}
    .msg {{
        display: block;
        min-height: 15px;
        margin-top: 5px;
        text-align: center;
        color: #a9d3b5;
        font-size: 11px;
    }}
</style>
</head>
<body>
    <button id="copy-btn" type="button">Copy Caption</button>
    <span class="msg" id="msg"></span>
    <script>
        const text = {payload};
        const button = document.getElementById("copy-btn");
        const message = document.getElementById("msg");

        button.addEventListener("click", async () => {{
            try {{
                if (navigator.clipboard && window.isSecureContext) {{
                    await navigator.clipboard.writeText(text);
                }} else {{
                    const area = document.createElement("textarea");
                    area.value = text;
                    area.style.position = "fixed";
                    area.style.opacity = "0";
                    document.body.appendChild(area);
                    area.focus();
                    area.select();
                    document.execCommand("copy");
                    area.remove();
                }}
                message.textContent = "Copied to clipboard";
                message.style.color = "#a9d3b5";
            }} catch (error) {{
                message.textContent = "Copy blocked — use the copy-ready text below";
                message.style.color = "#e8b4a6";
            }}
            setTimeout(() => {{ message.textContent = ""; }}, 3000);
        }});
    </script>
</body>
</html>
"""


def copy_caption_button(text: str) -> None:
    payload = json.dumps(text).replace("<", "\\u003c")
    markup = COPY_TEMPLATE.format(payload=payload)
    if hasattr(st, "iframe"):
        st.iframe(markup, height=64)
    else:  # compatibility with older Streamlit releases
        components.html(markup, height=64, scrolling=False)


def render_due_card(post: dict) -> None:
    with st.container(border=True):
        image_column, detail_column = st.columns([1, 1.55], gap="large")

        with image_column:
            st.markdown(card_image_html(post), unsafe_allow_html=True)

        with detail_column:
            caption_html = (
                html.escape(post["caption"])
                if post["caption"].strip()
                else '<span class="muted">No caption added.</span>'
            )
            hashtags_html = (
                f'<div class="hashtag-text">{html.escape(post["hashtags"])}</div>'
                if post.get("hashtags")
                else ""
            )

            st.markdown(
                f"""
                <div class="card-topline">
                    <span class="platform-chip">{html.escape(post['platform'])}</span>
                    <span class="badge badge-due">Due now</span>
                </div>
                <div class="card-title">{html.escape(post['product_name'])}</div>
                <div class="card-meta">Scheduled {format_datetime(post['scheduled_at'])}</div>
                <div class="caption-box">
                    <div class="caption-label">Caption</div>
                    <div class="caption-text">{caption_html}</div>
                    {hashtags_html}
                </div>
                """,
                unsafe_allow_html=True,
            )

            copy_caption_button(combined_caption(post))
            st.caption(
                "Copies the caption and hashtags. If your browser blocks "
                "clipboard access, use the copy icon below."
            )

            with st.expander("Copy-ready text"):
                st.code(combined_caption(post), language=None)

            if st.button(
                "Mark as Published",
                key=f"publish_due_{post['id']}",
                type="primary",
                use_container_width=True,
            ):
                update_status(post["id"], True)
                st.session_state["notified_due_ids"].discard(post["id"])
                st.session_state.flash = (
                    f'"{post["product_name"]}" marked as published. '
                    "Nice work — the history has been updated."
                )
                st.rerun()


def render_history(events: list[dict]) -> None:
    rows = ""
    for event in events:
        label, dot_class = EVENT_META.get(
            event["action"], (event["action"].title(), "event-scheduled")
        )
        rows += f"""
        <div class="history-row">
            <span class="history-dot {dot_class}"></span>
            <div class="history-body">
                <div class="history-title">{html.escape(event['product_name'])}</div>
                <div class="history-sub">{html.escape(event['platform'])} · {label}</div>
            </div>
            <div class="history-time">{format_short_datetime(event['created_at'])}</div>
        </div>
        """

    st.markdown(f'<div class="history-card">{rows}</div>', unsafe_allow_html=True)


# --------------------------------------------------------------------------- #
# Page header
# --------------------------------------------------------------------------- #
today_label = datetime.now().strftime("%A, %d %B %Y")
st.markdown(
    f"""
    <div class="hero">
        <div class="hero-eyebrow">Social Media Atelier · {today_label}</div>
        <h1>Jewellery Marketing Studio</h1>
        <p>Curate, schedule and publish your pieces across every platform.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

flash = st.session_state.pop("flash", None)
if flash:
    st.markdown(f'<div class="flash">{html.escape(flash)}</div>', unsafe_allow_html=True)


@st.fragment(run_every=60)
def due_notification() -> None:
    """Refresh the due-post reminder every minute without reloading the page."""
    render_due_notification(due_posts())


due_notification()
due_now = due_posts()

overview_tab, create_tab, posts_tab, instagram_tab = st.tabs(
    ["Overview", "Create Post", "Scheduled Posts", "Instagram"]
)


# --------------------------------------------------------------------------- #
# Overview
# --------------------------------------------------------------------------- #
with overview_tab:
    stats = get_stats()

    metric_columns = st.columns(4, gap="medium")
    with metric_columns[0]:
        render_metric("Total Posts", stats["total"], "In your content library")
    with metric_columns[1]:
        render_metric("Pending", stats["pending"], "Waiting to be published")
    with metric_columns[2]:
        render_metric("Published", stats["published"], "Live across platforms")
    with metric_columns[3]:
        render_metric("Due Now", stats["due"], "Ready for manual publishing")

    schedule_column, glance_column = st.columns([1.7, 1], gap="large")

    with schedule_column:
        st.markdown(
            '<div class="section-title">Upcoming Schedule</div>',
            unsafe_allow_html=True,
        )
        upcoming = upcoming_posts(3)
        if upcoming:
            for post in upcoming:
                st.markdown(mini_post_html(post), unsafe_allow_html=True)
        else:
            render_empty_state(
                "Nothing on the calendar",
                "Schedule your next piece from the Create Post tab.",
            )

    with glance_column:
        st.markdown(
            '<div class="section-title">At a Glance</div>',
            unsafe_allow_html=True,
        )
        counts = platform_counts()
        total = max(sum(counts.values()), 1)
        bars = ""
        for platform in PLATFORMS:
            count = counts.get(platform, 0)
            width = round(count / total * 100)
            bars += f"""
            <div class="platform-row">
                <div class="platform-row-top">
                    <span>{platform}</span><span>{count}</span>
                </div>
                <div class="bar-track">
                    <div class="bar-fill" style="width:{width}%"></div>
                </div>
            </div>
            """

        st.markdown(
            f"""
            <div class="glance-card">
                <div class="glance-label">Platform mix</div>
                <div class="glance-value">{stats['total']} posts</div>
                {bars}
                <div class="glance-divider"></div>
                <div class="glance-foot"><span>Pending</span><strong>{stats['pending']}</strong></div>
                <div class="glance-foot"><span>Published</span><strong>{stats['published']}</strong></div>
                <div class="glance-foot"><span>Due now</span><strong>{stats['due']}</strong></div>
            </div>
            """,
            unsafe_allow_html=True,
        )


# --------------------------------------------------------------------------- #
# Create post
# --------------------------------------------------------------------------- #
with create_tab:
    epoch = st.session_state.form_epoch
    uploader_epoch = st.session_state.uploader_epoch

    image_column, form_column = st.columns([1, 1.35], gap="large")

    with image_column:
        st.markdown(
            '<div class="section-title">Product Image</div>',
            unsafe_allow_html=True,
        )
        uploaded = st.file_uploader(
            "Upload product image",
            type=["png", "jpg", "jpeg", "webp"],
            key=f"upload_{uploader_epoch}",
            label_visibility="collapsed",
        )
        if uploaded is not None:
            st.image(uploaded, use_container_width=True)
        else:
            st.markdown(
                """
                <div class="upload-placeholder">
                    <span>◇</span>
                    <div>Your product image will appear here</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        st.caption("PNG, JPG or WEBP · up to 8 MB")

    with form_column:
        st.markdown(
            '<div class="section-title">Post Details</div>',
            unsafe_allow_html=True,
        )

        product_name = st.text_input(
            "Product name",
            key=f"product_name_{epoch}",
            max_chars=100,
            placeholder="e.g. Aurelia Diamond Pendant",
        )
        caption = st.text_area(
            "Caption",
            key=f"caption_{epoch}",
            max_chars=2200,
            height=160,
            placeholder="Tell the story of this piece…",
        )
        st.markdown(
            f'<div class="char-count">{len(caption):,} / 2,200 characters</div>',
            unsafe_allow_html=True,
        )

        hashtags = st.text_input(
            "Hashtags",
            key=f"hashtags_{epoch}",
            max_chars=500,
            placeholder="#jewellery #gold #handcrafted",
        )

        platform = st.selectbox(
            "Platform",
            PLATFORMS,
            key=f"platform_{epoch}",
        )

        date_column, time_column = st.columns(2, gap="medium")
        with date_column:
            scheduled_date = st.date_input(
                "Date",
                value=date.today() + timedelta(days=1),
                min_value=date.today(),
                key=f"date_{epoch}",
            )
        with time_column:
            scheduled_time = st.time_input(
                "Time",
                value=time(10, 0),
                step=timedelta(minutes=15),
                key=f"time_{epoch}",
            )

        st.write("")
        schedule_clicked = st.button(
            "Schedule Post",
            key=f"schedule_{epoch}",
            type="primary",
            use_container_width=True,
        )

        if schedule_clicked:
            errors: list[str] = []
            if not product_name.strip():
                errors.append("Please add a product name.")
            if not caption.strip():
                errors.append("Please add a caption for the post.")
            if not isinstance(scheduled_date, date):
                errors.append("Please choose a date.")

            scheduled_at = datetime.combine(scheduled_date, scheduled_time)
            if scheduled_at <= datetime.now():
                errors.append("Choose a date and time in the future.")

            if errors:
                for error in errors:
                    st.error(error)
            else:
                image_filename = None
                try:
                    if uploaded is not None:
                        image_filename = save_upload(uploaded)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    add_post(
                        product_name=product_name.strip(),
                        caption=caption.strip(),
                        hashtags=hashtags.strip(),
                        platform=platform,
                        image_path=image_filename,
                        scheduled_at=scheduled_at,
                    )
                    st.session_state.flash = (
                        f'"{product_name.strip()}" scheduled for '
                        f"{format_datetime(scheduled_at)}."
                    )
                    st.session_state.form_epoch += 1
                    st.session_state.uploader_epoch += 1
                    st.rerun()


# --------------------------------------------------------------------------- #
# Scheduled posts
# --------------------------------------------------------------------------- #
with posts_tab:
    st.markdown(
        '<div class="section-title">Post Library</div>',
        unsafe_allow_html=True,
    )

    filter_columns = st.columns([1.8, 1, 1], gap="medium")
    with filter_columns[0]:
        search = st.text_input(
            "Search",
            placeholder="Search by product name, caption or hashtags",
            key="filter_search",
        )
    with filter_columns[1]:
        status_filter = st.selectbox(
            "Status",
            ["All", "Pending", "Published"],
            key="filter_status",
        )
    with filter_columns[2]:
        platform_filter = st.selectbox(
            "Platform",
            ["All", *PLATFORMS],
            key="filter_platform",
        )

    posts = list_posts(
        status=status_filter,
        platform=platform_filter,
        search=search,
    )

    st.markdown(
        f'<div class="results-count">{len(posts)} post{"s" if len(posts) != 1 else ""}</div>',
        unsafe_allow_html=True,
    )

    if not posts:
        render_empty_state(
            "No posts to show",
            "Try a different filter, or create a new scheduled post.",
        )
    else:
        left_column, right_column = st.columns(2, gap="large")
        for index, post in enumerate(posts):
            column = left_column if index % 2 == 0 else right_column
            with column, st.container(border=True):
                st.markdown(card_image_html(post), unsafe_allow_html=True)

                overdue = (
                    not post["published"]
                    and datetime.fromisoformat(post["scheduled_at"]) < datetime.now()
                )
                overdue_html = (
                    ' <span class="overdue">· overdue</span>' if overdue else ""
                )
                caption_html = (
                    html.escape(post["caption"])
                    if post["caption"].strip()
                    else '<span class="muted">No caption added.</span>'
                )
                hashtags_html = (
                    f'<div class="card-hashtags">{html.escape(post["hashtags"])}</div>'
                    if post.get("hashtags")
                    else ""
                )

                st.markdown(
                    f"""
                    <div class="card-topline">
                        <span class="platform-chip">{html.escape(post['platform'])}</span>
                        {status_badge(post['published'])}
                    </div>
                    <div class="card-title">{html.escape(post['product_name'])}</div>
                    <div class="card-meta">{format_datetime(post['scheduled_at'])}{overdue_html}</div>
                    <div class="card-caption">{caption_html}</div>
                    {hashtags_html}
                    """,
                    unsafe_allow_html=True,
                )

                publish_column, delete_column = st.columns(2, gap="small")
                with publish_column:
                    publish_label = (
                        "Move to Pending" if post["published"] else "Mark Published"
                    )
                    if st.button(
                        publish_label,
                        key=f"toggle_{post['id']}",
                        type="secondary" if post["published"] else "primary",
                        use_container_width=True,
                    ):
                        update_status(post["id"], not post["published"])
                        st.session_state["notified_due_ids"].discard(post["id"])
                        st.session_state.flash = (
                            f'"{post["product_name"]}" marked as '
                            f'{"pending" if post["published"] else "published"}.'
                        )
                        st.rerun()

                with delete_column:
                    with st.popover("Delete", use_container_width=True):
                        st.markdown("Remove this post permanently?")
                        if st.button(
                            "Confirm delete",
                            key=f"confirm_delete_{post['id']}",
                            type="primary",
                            use_container_width=True,
                        ):
                            removed_image = delete_post(post["id"])
                            if removed_image:
                                (UPLOAD_DIR / removed_image).unlink(missing_ok=True)
                            st.session_state["notified_due_ids"].discard(post["id"])
                            st.session_state.flash = (
                                f'"{post["product_name"]}" was deleted.'
                            )
                            st.rerun()


# --------------------------------------------------------------------------- #
# Instagram — manual publishing (no API, no login automation)
# --------------------------------------------------------------------------- #
with instagram_tab:
    st.markdown(
        '<div class="section-title">Connect Instagram</div>',
        unsafe_allow_html=True,
    )

    connect_column, steps_column = st.columns([1.25, 1], gap="large")

    with connect_column:
        st.markdown(
            """
            <div class="connect-card">
                <div class="connect-top">
                    <div>
                        <div class="connect-eyebrow">Manual publishing mode</div>
                        <div class="connect-title">Instagram</div>
                    </div>
                    <span class="connect-status">Not connected</span>
                </div>
                <p class="connect-copy">
                    This dashboard never signs in to Instagram. You publish from
                    your own browser session, so your account stays fully in your
                    control.
                </p>
                <ul class="connect-list">
                    <li>No Instagram API is used</li>
                    <li>No Instagram password is stored</li>
                    <li>No Selenium or Playwright automation</li>
                    <li>You upload and publish manually</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.link_button(
            "Open Instagram",
            INSTAGRAM_URL,
            type="primary",
            use_container_width=True,
        )

    with steps_column:
        st.markdown(
            """
            <div class="steps-card">
                <div class="steps-title">How it works</div>
                <ol class="steps-list">
                    <li>Open Instagram and sign in yourself.</li>
                    <li>Copy the caption and hashtags from this dashboard.</li>
                    <li>Upload the product image and paste the caption.</li>
                    <li>Return here and mark the post as published.</li>
                </ol>
                <div class="steps-note">
                    The dashboard sends an in-app reminder when a post's
                    scheduled time arrives.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        '<div class="section-title">Ready to Publish</div>',
        unsafe_allow_html=True,
    )

    if due_now:
        st.markdown(
            f'<div class="results-count">{len(due_now)} due · copy, post, then mark published</div>',
            unsafe_allow_html=True,
        )
        for post in due_now:
            render_due_card(post)
    else:
        render_empty_state(
            "No posts are due",
            "Scheduled posts will appear here when their date and time arrive.",
        )

    st.markdown(
        '<div class="section-title">Publishing History</div>',
        unsafe_allow_html=True,
    )

    events = recent_events(40)
    if events:
        render_history(events)
    else:
        render_empty_state(
            "No history yet",
            "Publishing activity will appear here as posts are scheduled and published.",
        )


st.markdown(
    '<div class="app-footer">All times shown in your local timezone · '
    "Manual Instagram publishing only — no API, logins or passwords · "
    "Content saved locally in SQLite</div>",
    unsafe_allow_html=True,
)
