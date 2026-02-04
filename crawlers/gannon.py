from bs4 import BeautifulSoup
from crawlers.base import BaseCrawler, RawJob


class GannonCrawler(BaseCrawler):
    name = "gannon"

    def crawl(self) -> list[RawJob]:
        cfg = self.config.get("crawlers", {}).get("gannon", {})
        url = cfg.get("url", "https://johngannonblog.com/venture-capital-internships/")
        resp = self._get(url)
        soup = BeautifulSoup(resp.text, "lxml")
        jobs = []

        # The page typically has lists of links with job postings
        for a in soup.select("article a, .entry-content a"):
            href = a.get("href", "")
            text = a.get_text(strip=True)
            if not href or not text or len(text) < 5:
                continue
            # Skip navigation/internal links and meta links
            if href.startswith("#") or "johngannonblog.com" in href:
                continue
            if any(skip in text.lower() for skip in ["submit", "click here", "contact", "subscribe"]):
                continue
            # Look for job-like links
            lower = text.lower()
            if any(kw in lower for kw in ["intern", "associate", "fellow", "analyst", "venture", "vc"]):
                jobs.append(RawJob(
                    title=text,
                    company=self._extract_company(text),
                    url=href,
                ))
        return jobs

    @staticmethod
    def _extract_company(title: str) -> str:
        # Titles often formatted as "Company - Role" or "Role at Company"
        if " - " in title:
            return title.split(" - ")[0].strip()
        if " at " in title.lower():
            idx = title.lower().index(" at ")
            return title[idx + 4:].strip()
        return ""
