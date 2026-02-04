"""Google Jobs crawler -- searches Google for job listings across multiple sites."""

from urllib.parse import quote_plus
from bs4 import BeautifulSoup
from crawlers.base import BaseCrawler, RawJob


NOISE_TITLES = {"click here", "sign in", "log in", "accept", "cookie", "consent"}


class GoogleJobsCrawler(BaseCrawler):
    name = "google_jobs"

    def crawl(self) -> list[RawJob]:
        queries = (
            self.config.get("search_queries", {}).get("vc", [])
            + self.config.get("search_queries", {}).get("pm", [])
        )
        jobs = []
        for query in queries:
            url = f"https://www.google.com/search?q={quote_plus(query + ' 2026')}&ibp=htl;jobs"
            try:
                resp = self._get(url)
            except Exception as e:
                print(f"  GoogleJobs error ({query}): {e}")
                continue
            jobs.extend(self._parse(resp.text, query))
        return jobs

    def _parse(self, html: str, query: str) -> list[RawJob]:
        soup = BeautifulSoup(html, "lxml")
        results = []

        # Google Jobs embeds structured job data
        for card in soup.select("[data-ved] .BjJfJf, [data-ved] .PwjeAc, .job_seen_beacon"):
            title_el = card.select_one(".BjJfJf, .PwjeAc, .title")
            company_el = card.select_one(".vNEEBe, .company")
            location_el = card.select_one(".Qk80Jf, .location")

            title = title_el.get_text(strip=True) if title_el else ""
            if not title or title.lower() in NOISE_TITLES:
                continue

            company = company_el.get_text(strip=True) if company_el else ""
            location = location_el.get_text(strip=True) if location_el else ""

            # Google Jobs doesn't give direct URLs easily, construct a search link
            link = f"https://www.google.com/search?q={quote_plus(title + ' ' + company + ' apply')}"

            results.append(RawJob(
                title=title,
                company=company,
                url=link,
                location=location,
            ))

        return results
