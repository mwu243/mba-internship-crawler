"""BuiltIn job board crawler - city-based tech job boards."""

from bs4 import BeautifulSoup
from crawlers.base import BaseCrawler, RawJob


class BuiltInCrawler(BaseCrawler):
    name = "builtin"

    def crawl(self) -> list[RawJob]:
        cfg = self.config.get("crawlers", {}).get("builtin", {})
        city_slugs = cfg.get("cities", ["", "nyc", "chicago", "boston", "colorado", "la", "seattle", "sf", "austin"])
        search_terms = ["product+manager+intern", "venture+capital+intern", "MBA+intern"]
        jobs = []
        seen = set()

        for city in city_slugs:
            for term in search_terms:
                base = f"https://builtin{city}.com" if city else "https://builtin.com"
                url = f"{base}/jobs?search={term}&type=internship"
                try:
                    resp = self._get(url)
                except Exception as e:
                    print(f"  BuiltIn error ({city}, {term}): {e}")
                    continue
                for job in self._parse(resp.text, base):
                    if job.url not in seen:
                        seen.add(job.url)
                        jobs.append(job)
        return jobs

    def _parse(self, html: str, base_url: str) -> list[RawJob]:
        soup = BeautifulSoup(html, "lxml")
        results = []

        for card in soup.select("[class*='job-card'], [class*='JobCard'], [data-id]"):
            title_el = card.select_one("h2 a, h3 a, [class*='title'] a")
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            href = title_el.get("href", "")
            if not title or not href:
                continue
            if href.startswith("/"):
                href = f"{base_url}{href}"

            company_el = card.select_one("[class*='company-name'], [class*='Company']")
            company = company_el.get_text(strip=True) if company_el else ""

            loc_el = card.select_one("[class*='location'], [class*='Location']")
            location = loc_el.get_text(strip=True) if loc_el else ""

            results.append(RawJob(
                title=title, company=company, url=href, location=location,
            ))
        return results
