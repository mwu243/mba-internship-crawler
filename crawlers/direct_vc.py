from urllib.parse import urljoin
from bs4 import BeautifulSoup
from crawlers.base import BaseCrawler, RawJob


# At least one of these must appear in the link text for it to be a real job posting
JOB_KEYWORDS = [
    "intern", "associate", "fellow", "mba", "analyst",
    "summer", "investment", "product manager", "venture",
]

# Links matching these are noise, not job postings
NOISE_PATTERNS = [
    "home page", "apply", "jobs powered", "portfolio",
    "sign in", "log in", "cookie", "privacy", "terms",
    "about us", "contact", "blog", "news",
]

MIN_TITLE_LEN = 10


class DirectVCCrawler(BaseCrawler):
    name = "direct_vc"

    def crawl(self) -> list[RawJob]:
        cfg = self.config.get("crawlers", {}).get("direct_vc", {})
        firms = cfg.get("firms", [])
        jobs = []
        for firm in firms:
            firm_jobs = self._crawl_firm(firm)
            jobs.extend(firm_jobs)
        return jobs

    def _crawl_firm(self, firm: dict) -> list[RawJob]:
        name = firm["name"]
        url = firm["careers_url"]
        selector = firm.get("link_selector", "a[href*='job'], a[href*='career']")

        try:
            resp = self._get(url)
        except Exception as e:
            print(f"  DirectVC error ({name}): {e}")
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        seen_urls = set()
        results = []

        # First pass: use configured selector
        for a in soup.select(selector):
            job = self._extract_job(a, url, name)
            if job and job.url not in seen_urls:
                seen_urls.add(job.url)
                results.append(job)

        # Second pass: scan all links for job platform URLs
        for a in soup.find_all("a", href=True):
            href_lower = a["href"].lower()
            is_job_platform = any(p in href_lower for p in [
                "lever.co/", "greenhouse.io/", "ashbyhq.com/",
                "workday", "boards.greenhouse",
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

        # Skip noise
        if any(n in lower for n in NOISE_PATTERNS):
            return None

        # Must contain at least one job keyword
        if not any(kw in lower for kw in JOB_KEYWORDS):
            return None

        href = urljoin(base_url, href)

        # Extract location from title if present
        location = ""
        for loc_marker in ["—", " - ", "|"]:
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
        """Looser extraction for job platform links -- accept any real job title."""
        text = a.get_text(strip=True)
        href = a.get("href", "")
        if not text or not href or len(text) < MIN_TITLE_LEN:
            return None

        lower = text.lower()
        if any(n in lower for n in NOISE_PATTERNS):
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
