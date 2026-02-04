import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timezone
from html import escape
from itertools import groupby

from core.database import Database


INDUSTRY_LABELS = {
    "vc": "Venture Capital",
    "corporate_vc": "Corporate VC",
    "pm": "Product Management",
}


def _build_html(jobs: list[dict]) -> str:
    jobs_sorted = sorted(jobs, key=lambda j: j.get("industry_tag", ""))
    sections = []
    for tag, group in groupby(jobs_sorted, key=lambda j: j.get("industry_tag", "other")):
        label = INDUSTRY_LABELS.get(tag, tag.upper())
        rows = ""
        for j in group:
            # Escape all user-controlled content to prevent XSS
            safe_url = escape(j['url'])
            safe_title = escape(j['title'])
            safe_company = escape(j.get('company') or 'N/A')
            safe_location = escape(j.get('location') or 'N/A')
            safe_source = escape(j['source'])
            rows += f"""<tr>
                <td><a href="{safe_url}">{safe_title}</a></td>
                <td>{safe_company}</td>
                <td>{safe_location}</td>
                <td>{safe_source}</td>
            </tr>"""
        sections.append(f"""
            <h3>{label}</h3>
            <table border="1" cellpadding="6" cellspacing="0" style="border-collapse:collapse;width:100%">
                <tr style="background:#f0f0f0">
                    <th>Title</th><th>Company</th><th>Location</th><th>Source</th>
                </tr>
                {rows}
            </table>
        """)

    return f"""<html><body>
        <h2>New MBA Internship Listings</h2>
        <p>Found {len(jobs)} new posting(s) as of {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}</p>
        {''.join(sections)}
        <p style="color:#888;font-size:12px">Sent by MBA Internship Crawler</p>
    </body></html>"""


def send_alerts(db: Database, config: dict):
    email_cfg = config.get("email", {})
    if not email_cfg.get("enabled"):
        return

    jobs = db.get_unalerted_jobs()
    if not jobs:
        print("No new jobs to alert on.")
        return

    html = _build_html(jobs)
    today = datetime.now(timezone.utc).strftime("%b %d, %Y")
    subject = f"{email_cfg['subject_prefix']} {len(jobs)} new jobs - {today}"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = email_cfg["from_addr"]
    msg["To"] = ", ".join(email_cfg["to_addrs"])
    msg.attach(MIMEText(html, "html"))

    with smtplib.SMTP_SSL(email_cfg["smtp_host"], email_cfg["smtp_port"]) as server:
        server.login(email_cfg["smtp_user"], email_cfg["smtp_pass"])
        server.send_message(msg)

    db.mark_alerted([j["id"] for j in jobs])
    print(f"Alert sent: {len(jobs)} jobs emailed to {email_cfg['to_addrs']}")
