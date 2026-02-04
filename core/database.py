import sqlite3
import os
from datetime import datetime, timezone


SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hash TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    company TEXT,
    url TEXT NOT NULL,
    source TEXT NOT NULL,
    location TEXT,
    location_tag TEXT,
    industry_tag TEXT,
    job_type TEXT DEFAULT 'unknown',
    description_snippet TEXT,
    posted_date TEXT,
    first_seen_at TEXT NOT NULL,
    alerted INTEGER DEFAULT 0,
    is_active INTEGER DEFAULT 1
);

CREATE INDEX IF NOT EXISTS idx_jobs_hash ON jobs(hash);
CREATE INDEX IF NOT EXISTS idx_jobs_first_seen ON jobs(first_seen_at);
CREATE INDEX IF NOT EXISTS idx_jobs_alerted ON jobs(alerted);

CREATE TABLE IF NOT EXISTS crawl_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    jobs_found INTEGER DEFAULT 0,
    new_jobs INTEGER DEFAULT 0,
    error TEXT
);
"""


class Database:
    def __init__(self, db_path: str):
        # Normalize and validate path to prevent directory traversal
        db_path = os.path.normpath(os.path.abspath(db_path))
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

        # Ensure database path is within the project directory
        if not db_path.startswith(base_dir):
            raise ValueError(f"Database path must be within project directory: {base_dir}")

        os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
        self.db_path = db_path
        self._init_db()
        self._migrate()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._conn() as conn:
            conn.executescript(SCHEMA)

    def _migrate(self):
        """Add columns that may not exist in older databases."""
        with self._conn() as conn:
            cols = {row[1] for row in conn.execute("PRAGMA table_info(jobs)").fetchall()}
            if "job_type" not in cols:
                conn.execute("ALTER TABLE jobs ADD COLUMN job_type TEXT DEFAULT 'unknown'")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_job_type ON jobs(job_type)")

    def backfill_job_types(self, classify_fn):
        """Backfill job_type for all rows using a source-aware classifier."""
        with self._conn() as conn:
            rows = conn.execute("SELECT id, title, description_snippet, source FROM jobs").fetchall()
            for row in rows:
                jt = classify_fn(row[1], row[2] or "", row[3] or "")
                conn.execute("UPDATE jobs SET job_type = ? WHERE id = ?", (jt, row[0]))

    def insert_job(self, job: dict) -> bool:
        """Insert a job. Returns True if it was new (not a duplicate)."""
        now = datetime.now(timezone.utc).isoformat()
        try:
            with self._conn() as conn:
                conn.execute(
                    """INSERT INTO jobs
                       (hash, title, company, url, source, location, location_tag,
                        industry_tag, job_type, description_snippet, posted_date, first_seen_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        job["hash"], job["title"], job.get("company"),
                        job["url"], job["source"], job.get("location"),
                        job.get("location_tag"), job.get("industry_tag"),
                        job.get("job_type", "unknown"),
                        job.get("description_snippet"), job.get("posted_date"),
                        now,
                    ),
                )
            return True
        except sqlite3.IntegrityError:
            return False

    def get_all_jobs(self, filters: dict | None = None) -> list[dict]:
        query = "SELECT * FROM jobs WHERE is_active = 1"
        params = []
        if filters:
            if filters.get("location_tags"):
                placeholders = ",".join("?" * len(filters["location_tags"]))
                query += f" AND location_tag IN ({placeholders})"
                params.extend(filters["location_tags"])
            if filters.get("industry_tags"):
                placeholders = ",".join("?" * len(filters["industry_tags"]))
                query += f" AND industry_tag IN ({placeholders})"
                params.extend(filters["industry_tags"])
            if filters.get("job_types"):
                placeholders = ",".join("?" * len(filters["job_types"]))
                query += f" AND job_type IN ({placeholders})"
                params.extend(filters["job_types"])
            if filters.get("new_only"):
                query += " AND alerted = 0"
            if filters.get("date_from"):
                query += " AND first_seen_at >= ?"
                params.append(filters["date_from"])
            if filters.get("date_to"):
                query += " AND first_seen_at <= ?"
                params.append(filters["date_to"])
        query += " ORDER BY COALESCE(posted_date, first_seen_at) DESC"
        with self._conn() as conn:
            rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    def get_unalerted_jobs(self) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM jobs WHERE alerted = 0 AND is_active = 1 ORDER BY industry_tag, first_seen_at"
            ).fetchall()
        return [dict(r) for r in rows]

    def mark_alerted(self, ids: list[int]):
        if not ids:
            return
        # Validate all IDs are integers to prevent injection
        validated_ids = []
        for id_val in ids:
            if not isinstance(id_val, int):
                raise ValueError(f"Invalid job ID type: {type(id_val)}")
            validated_ids.append(id_val)

        placeholders = ",".join("?" * len(validated_ids))
        with self._conn() as conn:
            conn.execute(f"UPDATE jobs SET alerted = 1 WHERE id IN ({placeholders})", validated_ids)

    def get_job_count(self) -> int:
        with self._conn() as conn:
            return conn.execute("SELECT COUNT(*) FROM jobs WHERE is_active = 1").fetchone()[0]

    def get_new_today_count(self) -> int:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self._conn() as conn:
            return conn.execute(
                "SELECT COUNT(*) FROM jobs WHERE is_active = 1 AND first_seen_at >= ?",
                (today,),
            ).fetchone()[0]

    def log_crawl(self, source: str, started_at: str, finished_at: str,
                  jobs_found: int, new_jobs: int, error: str | None = None):
        with self._conn() as conn:
            conn.execute(
                """INSERT INTO crawl_log (source, started_at, finished_at, jobs_found, new_jobs, error)
                   VALUES (?,?,?,?,?,?)""",
                (source, started_at, finished_at, jobs_found, new_jobs, error),
            )

    def get_last_crawl(self) -> dict | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM crawl_log ORDER BY finished_at DESC LIMIT 1"
            ).fetchone()
        return dict(row) if row else None
