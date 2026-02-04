"""Greenhouse ATS crawler using the public JSON API."""

from crawlers.base import BaseCrawler, RawJob


class GreenhouseCrawler(BaseCrawler):
    name = "greenhouse"

    def crawl(self) -> list[RawJob]:
        cfg = self.config.get("crawlers", {}).get("greenhouse", {})
        boards = cfg.get("boards", [])
        jobs = []
        for board in boards:
            company = board["company"]
            slug = board["board"]
            url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"
            try:
                resp = self._get(url)
                data = resp.json()
            except Exception as e:
                print(f"  Greenhouse error ({company}): {e}")
                continue
            for job in data.get("jobs", []):
                title = job.get("title", "")
                href = job.get("absolute_url", "")
                loc = job.get("location", {})
                location = loc.get("name", "") if isinstance(loc, dict) else ""
                depts = job.get("departments", [])
                dept = depts[0].get("name", "") if depts else ""
                updated = job.get("updated_at", "")
                posted = updated[:10] if updated and len(updated) >= 10 else None
                if title and href:
                    jobs.append(RawJob(
                        title=title,
                        company=company,
                        url=href,
                        location=location,
                        description_snippet=dept,
                        posted_date=posted,
                    ))
        return jobs
