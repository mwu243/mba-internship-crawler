#!/usr/bin/env python3
"""MBA Internship Crawler - crawl all sources and send alerts."""

import sys
import os
from datetime import datetime, timezone

# Ensure project root is on path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.config_loader import load_config
from core.database import Database
from core.dedup import compute_hash
from core.classifier import classify_location, classify_industry, classify_job_type
from core.alerter import send_alerts
from core.logger import setup_logging, sanitize_error
from crawlers import CRAWLER_REGISTRY

# Initialize logger
logger = setup_logging("crawler")


def run(config_path: str = "config.yaml"):
    config = load_config(config_path)
    db = Database(config["database"]["path"])

    # Backfill job_type for any existing rows missing it
    db.backfill_job_types(classify_job_type)

    crawlers_cfg = config.get("crawlers", {})
    total_new = 0

    for crawler_name, crawler_cls in CRAWLER_REGISTRY.items():
        cfg = crawlers_cfg.get(crawler_name, {})
        if not cfg.get("enabled", False):
            logger.debug(f"[{crawler_name}] Skipped (disabled)")
            continue

        logger.info(f"[{crawler_name}] Crawling...")
        started = datetime.now(timezone.utc).isoformat()
        error = None
        jobs_found = 0
        new_jobs = 0

        try:
            crawler = crawler_cls(config)
            raw_jobs = crawler.crawl()
            jobs_found = len(raw_jobs)

            for rj in raw_jobs:
                loc_tag = classify_location(rj.location)
                ind_tag = classify_industry(rj.title, rj.description_snippet, crawler_name)
                job_type = classify_job_type(rj.title, rj.description_snippet, crawler_name)
                job_hash = compute_hash(rj.url, rj.title)

                job_dict = {
                    "hash": job_hash,
                    "title": rj.title,
                    "company": rj.company,
                    "url": rj.url,
                    "source": crawler_name,
                    "location": rj.location,
                    "location_tag": loc_tag,
                    "industry_tag": ind_tag,
                    "job_type": job_type,
                    "description_snippet": rj.description_snippet,
                    "posted_date": rj.posted_date,
                }
                if db.insert_job(job_dict):
                    new_jobs += 1

            total_new += new_jobs
            logger.info(f"[{crawler_name}] Found {jobs_found} jobs, {new_jobs} new")

        except Exception as e:
            # Sanitize error to prevent sensitive info disclosure
            error = sanitize_error(e)
            logger.error(f"[{crawler_name}] Crawl error: {error}")

        finished = datetime.now(timezone.utc).isoformat()
        db.log_crawl(crawler_name, started, finished, jobs_found, new_jobs, error)

    logger.info(f"Total new jobs: {total_new}")
    logger.info(f"Total jobs in database: {db.get_job_count()}")

    # Send email alerts
    try:
        send_alerts(db, config)
    except Exception as e:
        logger.error(f"Alert error: {sanitize_error(e)}")


if __name__ == "__main__":
    config_file = sys.argv[1] if len(sys.argv) > 1 else "config.yaml"
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    run(config_file)
