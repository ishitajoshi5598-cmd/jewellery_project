"""Luxury jewellery social media marketing dashboard (Streamlit)."""

from __future__ import annotations

import html
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from db import (  # noqa: E402
    PLATFORMS,
    add_post,
    delete_post,
    get_stats,
    init_db,
    list_posts,
    platform_counts,
    upcoming_posts,
    update_status,
)
from media import UPLOAD_DIR, save_upload, thumbnail_uri  # noqa: E402

CSS_PATH = BASE_DIR / "assets" / "styles.css"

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


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def format_datetime(value: str | datetime) -> str:
    moment = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    return moment.strftime("%a, %d %b %Y · %I:%M %p")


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

overview_tab, create_tab, posts_tab = st.tabs(
    ["Overview", "Create Post", "Scheduled Posts"]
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
        render_metric("Next 7 Days", stats["upcoming"], "Posts scheduled soon")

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
            placeholder="Search by product name or caption",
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

                st.markdown(
                    f"""
                    <div class="card-topline">
                        <span class="platform-chip">{html.escape(post['platform'])}</span>
                        {status_badge(post['published'])}
                    </div>
                    <div class="card-title">{html.escape(post['product_name'])}</div>
                    <div class="card-meta">{format_datetime(post['scheduled_at'])}{overdue_html}</div>
                    <div class="card-caption">{caption_html}</div>
                    """,
                    unsafe_allow_html=True,
                )

                publish_column, delete_column = st.columns(2, gap="small")
                with publish_column:
                    publish_label = "Unpublish" if post["published"] else "Publish"
                    if st.button(
                        publish_label,
                        key=f"toggle_{post['id']}",
                        type="secondary" if post["published"] else "primary",
                        use_container_width=True,
                    ):
                        update_status(post["id"], not post["published"])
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
                            st.session_state.flash = (
                                f'"{post["product_name"]}" was deleted.'
                            )
                            st.rerun()


st.markdown(
    '<div class="app-footer">All times shown in your local timezone · '
    "Content saved locally in SQLite</div>",
    unsafe_allow_html=True,
)
