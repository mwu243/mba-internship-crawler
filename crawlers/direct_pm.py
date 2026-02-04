"""Direct PM company career page crawler -- scrapes career pages of top PM internship companies."""

from urllib.parse import urljoin
from bs4 import BeautifulSoup
from crawlers.base import BaseCrawler, RawJob


PM_KEYWORDS = [
    "product manager", "product management", "pm intern", "apm",
    "associate product", "product intern", "mba intern", "mba product",
    "summer associate", "summer intern",
]

NOISE_PATTERNS = [
    "home page", "apply", "jobs powered", "portfolio",
    "sign in", "log in", "cookie", "privacy", "terms",
    "about us", "contact", "blog", "news", "submit",
]

MIN_TITLE_LEN = 10


class DirectPMCrawler(BaseCrawler):
    name = "direct_pm"

    def crawl(self) -> list[RawJob]:
        cfg = self.config.get("crawlers", {}).get("direct_pm", {})
        companies = cfg.get("companies", [])
        jobs = []
        for company in companies:
            company_jobs = self._crawl_company(company)
            jobs.extend(company_jobs)
        return jobs

    def _crawl_company(self, company: dict) -> list[RawJob]:
        name = company["name"]
        url = company["careers_url"]
        selector = company.get("link_selector", "a[href*='job'], a[href*='career']")

        try:
            resp = self._get(url)
        except Exception as e:
            print(f"  DirectPM error ({name}): {e}")
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        seen_urls = set()
        results = []

        # First pass: configured selector with PM keyword match
        for a in soup.select(selector):
            job = self._extract_job(a, url, name)
            if job and job.url not in seen_urls:
                seen_urls.add(job.url)
                results.append(job)

        # Second pass: job platform links
        for a in soup.find_all("a", href=True):
            href_lower = a["href"].lower()
            is_job_platform = any(p in href_lower for p in [
                "lever.co/", "greenhouse.io/", "ashbyhq.com/",
                "workday", "boards.greenhouse", "myworkday",
                "smartrecruiters", "icims",
            ])
            if is_job_platform:
                job = self._extract_job_loose(a, url, name)
                if job and job.url not in seen_urls:
                    seen_urls.add(job.url)
                    results.append(job)
        return results

    def _extract_job(self, a, base_url: str, company: str) -> RawJob | None:
        text = a.get_text(strip=True)
        href = a.get("href", "")
        if not text or not href or len(text) < MIN_TITLE_LEN:
            return None

        lower = text.lower()
        if any(n in lower for n in NOISE_PATTERNS):
            return None
        if not any(kw in lower for kw in PM_KEYWORDS):
            return None

        href = urljoin(base_url, href)
        location = ""
        for loc_marker in ["\u2014", " - ", "|"]:
            if loc_marker in text:
                parts = text.split(loc_marker)
                if len(parts) >= 2:
                    location = parts[-1].strip()
                    text = parts[0].strip()
                break

        return RawJob(
            title=text,
            company=company,
            url=href,
            location=location,
        )

    def _extract_job_loose(self, a, base_url: str, company: str) -> RawJob | None:
        """Looser extraction for job platform links."""
        text = a.get_text(strip=True)
        href = a.get("href", "")
        if not text or not href or len(text) < MIN_TITLE_LEN:
            return None

        lower = text.lower()
        if any(n in lower for n in NOISE_PATTERNS):
            return None
        # Still require at least a loose PM signal
        if not any(kw in lower for kw in PM_KEYWORDS + ["intern", "mba", "product"]):
            return None

        href = urljoin(base_url, href)
        location = ""
        for loc_marker in ["\u2014", " - ", "|"]:
            if loc_marker in text:
                parts = text.split(loc_marker)
                if len(parts) >= 2:
                    location = parts[-1].strip()
                    text = parts[0].strip()
                break

        return RawJob(
            title=text,
            company=company,
            url=href,
            location=location,
        )
