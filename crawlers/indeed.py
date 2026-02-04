"""Indeed crawler using Google search. Filters out consent/CAPTCHA noise."""

from urllib.parse import quote_plus, unquote
from bs4 import BeautifulSoup
from crawlers.base import BaseCrawler, RawJob

NOISE = {"click here", "sign in", "accept all", "before you continue", "consent"}


class IndeedCrawler(BaseCrawler):
    name = "indeed"

    def crawl(self) -> list[RawJob]:
        queries = (
            self.config.get("search_queries", {}).get("vc", [])
            + self.config.get("search_queries", {}).get("pm", [])
        )
        jobs = []
        seen = set()
        for query in queries:
            google_url = (
                f"https://www.google.com/search?q=site:indeed.com+{quote_plus(query)}&num=20"
            )
            try:
                resp = self._get(google_url)
            except Exception as e:
                print(f"  Indeed/Google error ({query}): {e}")
                continue

            # Detect CAPTCHA/consent page
            if "consent.google" in resp.url or "sorry/index" in resp.url:
                print(f"  Indeed/Google: hit CAPTCHA, skipping")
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
            if "indeed.com" not in href:
                continue

            title_el = g.select_one("h3")
            title = title_el.get_text(strip=True) if title_el else link.get_text(strip=True)

            if not title or len(title) < 10 or title.lower().strip() in NOISE:
                continue

            # Parse "Title - Company - Location - Indeed.com"
            title, company, location = self._parse_snippet(title)
            if not title:
                continue

            results.append(RawJob(title=title, company=company, url=href, location=location))
        return results

    @staticmethod
    def _parse_snippet(text: str) -> tuple[str, str, str]:
        parts = [p.strip() for p in text.split(" - ")]
        parts = [p for p in parts if p.lower() not in ("indeed", "indeed.com", "")]
        if not parts:
            return "", "", ""
        return parts[0], parts[1] if len(parts) > 1 else "", parts[2] if len(parts) > 2 else ""
