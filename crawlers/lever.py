"""Lever ATS crawler using the public JSON API."""

from crawlers.base import BaseCrawler, RawJob


class LeverCrawler(BaseCrawler):
    name = "lever"

    def crawl(self) -> list[RawJob]:
        cfg = self.config.get("crawlers", {}).get("lever", {})
        boards = cfg.get("boards", [])
        jobs = []
        for board in boards:
            company = board["company"]
            slug = board["board"]
            url = f"https://api.lever.co/v0/postings/{slug}"
            try:
                resp = self._get(url, headers={"Accept": "application/json"})
                data = resp.json()
                if not isinstance(data, list):
                    continue
            except Exception as e:
                print(f"  Lever error ({company}): {e}")
                continue
            for posting in data:
                title = posting.get("text", "")
                href = posting.get("hostedUrl", "") or posting.get("applyUrl", "")
                cats = posting.get("categories", {})
                location = cats.get("location", "")
                team = cats.get("team", "") or cats.get("department", "")
                created = posting.get("createdAt")
                posted = None
                if created and isinstance(created, int):
                    from datetime import datetime, timezone
                    posted = datetime.fromtimestamp(created / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
                if title and href:
                    jobs.append(RawJob(
                        title=title,
                        company=company,
                        url=href,
                        location=location,
                        description_snippet=team,
                        posted_date=posted,
                    ))
        return jobs
