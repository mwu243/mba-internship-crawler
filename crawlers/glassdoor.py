"""Glassdoor crawler using Google search. Filters out consent/CAPTCHA noise."""

from urllib.parse import quote_plus
from bs4 import BeautifulSoup
from crawlers.base import BaseCrawler, RawJob

NOISE = {"click here", "sign in", "accept all", "before you continue", "consent"}


class GlassdoorCrawler(BaseCrawler):
    name = "glassdoor"

    def crawl(self) -> list[RawJob]:
        queries = (
            self.config.get("search_queries", {}).get("vc", [])
            + self.config.get("search_queries", {}).get("pm", [])
        )
        jobs = []
        seen = set()
        for query in queries:
            google_url = (
                f"https://www.google.com/search?q=site:glassdoor.com/job+{quote_plus(query)}&num=20"
            )
            try:
                resp = self._get(google_url)
            except Exception as e:
                print(f"  Glassdoor/Google error ({query}): {e}")
                continue

            if "consent.google" in resp.url or "sorry/index" in resp.url:
                print(f"  Glassdoor/Google: hit CAPTCHA, skipping")
                continue

            for job in self._parse_google_results(resp.text):
                if job.url not in seen:
                    seen.add(job.url)
                    jobs.append(job)
        return jobs

    def _parse_google_results(self, html: str) -> list[RawJob]:
        soup = BeautifulSoup(html, "lxml")
        results = []
        for g in soup.select("div.g, div[data-sokoban-container]"):
            link = g.select_one("a[href]")
            if not link:
                continue
            href = link.get("href", "")
            if "glassdoor.com" not in href:
                continue

            title_el = g.select_one("h3")
            title = title_el.get_text(strip=True) if title_el else ""
            if not title or len(title) < 10 or title.lower().strip() in NOISE:
                continue

            parts = [p.strip() for p in title.split(" - ")]
            parts = [p for p in parts if p.lower() not in ("glassdoor", "glassdoor.com", "")]
            if not parts:
                continue

            results.append(RawJob(
                title=parts[0],
                company=parts[1] if len(parts) > 1 else "",
                url=href,
                location=parts[2] if len(parts) > 2 else "",
            ))
        return results
