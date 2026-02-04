#!/usr/bin/env python3
"""Streamlit dashboard for MBA Internship Crawler."""

import sys
import os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

import streamlit as st
import pandas as pd
from core.config_loader import load_config
from core.database import Database

st.set_page_config(page_title="MBA Internship Tracker", page_icon="🎯", layout="wide")

LOCATION_OPTIONS = {
    "remote": "Remote",
    "nyc": "NYC",
    "sf_bay": "SF / Bay Area",
    "boston": "Boston",
    "la": "Los Angeles",
    "other": "Other",
}

INDUSTRY_OPTIONS = {
    "vc": "Venture Capital",
    "corporate_vc": "Corporate VC",
    "pm": "Product Management",
    "other": "Other",
}

JOB_TYPE_OPTIONS = {
    "internship": "Internship",
    "fellowship": "Fellowship",
    "full_time": "Full-Time",
    "unknown": "Unknown",
}


@st.cache_resource
def get_db():
    config = load_config()
    return Database(config["database"]["path"])


def main():
    st.title("MBA Internship Tracker")

    db = get_db()

    # --- Sidebar filters ---
    st.sidebar.header("Filters")

    location_filter = st.sidebar.multiselect(
        "Location",
        options=list(LOCATION_OPTIONS.keys()),
        format_func=lambda x: LOCATION_OPTIONS[x],
        default=list(LOCATION_OPTIONS.keys()),
    )

    industry_filter = st.sidebar.multiselect(
        "Industry",
        options=list(INDUSTRY_OPTIONS.keys()),
        format_func=lambda x: INDUSTRY_OPTIONS[x],
        default=list(INDUSTRY_OPTIONS.keys()),
    )

    job_type_filter = st.sidebar.multiselect(
        "Job Type",
        options=list(JOB_TYPE_OPTIONS.keys()),
        format_func=lambda x: JOB_TYPE_OPTIONS[x],
        default=["internship", "fellowship"],
    )

    status_filter = st.sidebar.radio(
        "Status",
        options=["All", "New Only", "Seen Only"],
        index=0,
    )

    date_range = st.sidebar.date_input(
        "First seen after",
        value=datetime.now() - timedelta(days=30),
    )

    # Build filter dict
    filters = {
        "location_tags": location_filter,
        "industry_tags": industry_filter,
        "job_types": job_type_filter,
    }
    if status_filter == "New Only":
        filters["new_only"] = True
    if date_range:
        filters["date_from"] = str(date_range)

    if st.sidebar.button("Refresh Data"):
        st.cache_resource.clear()
        st.rerun()

    # --- Metrics ---
    all_jobs = db.get_all_jobs(filters)
    total = db.get_job_count()
    new_today = db.get_new_today_count()
    last_crawl = db.get_last_crawl()

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Showing", len(all_jobs))
    col2.metric("Total Jobs", total)
    col3.metric("New Today", new_today)
    col4.metric("Last Crawl", last_crawl["finished_at"][:16] if last_crawl else "Never")

    # --- Data table ---
    if not all_jobs:
        st.info("No jobs found matching your filters. Try adjusting the filters or run the crawler first.")
        st.code("python run_crawler.py", language="bash")
        return

    df = pd.DataFrame(all_jobs)

    # Format for display
    display_cols = ["title", "company", "location", "job_type", "industry_tag", "source", "posted_date", "first_seen_at", "url", "alerted"]
    df_display = df[[c for c in display_cols if c in df.columns]].copy()

    df_display["status"] = df_display["alerted"].map({0: "New", 1: "Seen"})
    df_display["industry"] = df_display["industry_tag"].map(INDUSTRY_OPTIONS).fillna(df_display["industry_tag"])
    df_display["type"] = df_display["job_type"].map(JOB_TYPE_OPTIONS).fillna(df_display["job_type"])
    if "posted_date" in df_display.columns:
        df_display["posted"] = df_display["posted_date"].fillna("")
    else:
        df_display["posted"] = ""
    df_display["first_seen"] = pd.to_datetime(df_display["first_seen_at"]).dt.strftime("%Y-%m-%d")

    # Clickable links
    df_display["link"] = df_display["url"].apply(lambda x: x)

    st.dataframe(
        df_display[["status", "title", "company", "type", "posted", "location", "industry", "source", "first_seen", "link"]],
        column_config={
            "status": st.column_config.TextColumn("Status", width="small"),
            "title": st.column_config.TextColumn("Title", width="large"),
            "company": st.column_config.TextColumn("Company", width="medium"),
            "type": st.column_config.TextColumn("Type", width="small"),
            "posted": st.column_config.TextColumn("Posted", width="small"),
            "location": st.column_config.TextColumn("Location", width="medium"),
            "industry": st.column_config.TextColumn("Industry", width="medium"),
            "source": st.column_config.TextColumn("Source", width="small"),
            "first_seen": st.column_config.TextColumn("First Seen", width="small"),
            "link": st.column_config.LinkColumn("Apply", width="small", display_text="Open"),
        },
        hide_index=True,
        use_container_width=True,
    )

    # --- Summary by source ---
    st.subheader("Jobs by Source")
    if "source" in df.columns:
        source_counts = df["source"].value_counts()
        st.bar_chart(source_counts)


if __name__ == "__main__":
    main()
