from bs4 import BeautifulSoup
from crawlers.base import BaseCrawler, RawJob


class InternListCrawler(BaseCrawler):
    name = "internlist"

    def crawl(self) -> list[RawJob]:
        cfg = self.config.get("crawlers", {}).get("internlist", {})
        url = cfg.get("url", "https://www.intern-list.com/pm-intern-list")
        try:
            resp = self._get(url)
        except Exception as e:
            print(f"  InternList error: {e}")
            return []
        return self._parse_results(resp.text)

    def _parse_results(self, html: str) -> list[RawJob]:
        soup = BeautifulSoup(html, "lxml")
        results = []

        # Try table-based layout
        for row in soup.select("table tr, tbody tr"):
            cells = row.select("td")
            if len(cells) < 2:
                continue
            link = row.select_one("a[href]")
            if not link:
                continue
            title = link.get_text(strip=True)
            href = link.get("href", "")
            if not title or not href:
                continue

            company = cells[0].get_text(strip=True) if cells else ""
            location = cells[2].get_text(strip=True) if len(cells) > 2 else ""

            results.append(RawJob(
                title=title,
                company=company,
                url=href,
                location=location,
            ))

        # Fallback: list-based layout
        if not results:
            for item in soup.select("li a, .listing a, .job-item a"):
                text = item.get_text(strip=True)
                href = item.get("href", "")
                if text and href and len(text) > 5:
                    lower = text.lower()
                    if any(kw in lower for kw in ["intern", "product", "pm", "associate"]):
                        results.append(RawJob(
                            title=text,
                            company="",
                            url=href,
                        ))
        return results
