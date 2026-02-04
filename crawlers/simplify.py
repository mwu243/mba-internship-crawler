"""Simplify.jobs internship aggregator crawler."""

import json
from bs4 import BeautifulSoup
from crawlers.base import BaseCrawler, RawJob


class SimplifyCrawler(BaseCrawler):
    name = "simplify"

    def crawl(self) -> list[RawJob]:
        # Simplify has a GitHub repo with internship listings as JSON
        urls = [
            "https://raw.githubusercontent.com/SimplifyJobs/Summer2026-Internships/dev/.github/scripts/listings.json",
        ]
        jobs = []
        for url in urls:
            try:
                resp = self._get(url)
                data = resp.json()
                for item in data:
                    title = item.get("title", "") or item.get("role", "")
                    company = item.get("company_name", "") or item.get("company", "")
                    link = item.get("url", "") or item.get("link", "")
                    locations = item.get("locations", [])
                    location = ", ".join(locations) if isinstance(locations, list) else str(locations)
                    is_active = item.get("is_visible", True) and not item.get("is_closed", False)

                    if title and link and is_active:
                        # Filter for PM/VC/MBA relevant roles (tight)
                        lower = title.lower()
                        if any(kw in lower for kw in [
                            "product manag", "product market", "product strat",
                            "product ops", "product analys", "product design",
                            "pm intern", "apm", "associate product",
                            "venture", "vc intern", "vc analyst",
                            "investment analyst", "investment bank",
                            "strategy analyst", "strategy intern", "strategy consult",
                            "business analyst", "business development",
                            "business operations", "business strat",
                            "mba intern", "mba summer",
                        ]):
                            posted = item.get("date_posted") or item.get("date_updated") or None
                            if posted and isinstance(posted, int):
                                from datetime import datetime, timezone
                                posted = datetime.fromtimestamp(posted / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
                            jobs.append(RawJob(
                                title=title,
                                company=company,
                                url=link,
                                location=location,
                                posted_date=str(posted) if posted else None,
                            ))
            except Exception as e:
                print(f"  Simplify error: {e}")

        # Also try the website
        try:
            resp = self._get("https://simplify.jobs/l/Top-Summer-Internships")
            jobs.extend(self._parse_html(resp.text))
        except Exception as e:
            print(f"  Simplify HTML error: {e}")

        return jobs

    def _parse_html(self, html: str) -> list[RawJob]:
        soup = BeautifulSoup(html, "lxml")
        results = []
        for card in soup.select("[class*='job'], [class*='listing'], tr"):
            link = card.select_one("a[href]")
            if not link:
                continue
            title = link.get_text(strip=True)
            href = link.get("href", "")
            if not title or not href or len(title) < 5:
                continue
            lower = title.lower()
            if any(kw in lower for kw in [
                "product manag", "product market", "product strat", "apm",
                "associate product", "venture", "investment analyst",
                "strategy analyst", "strategy intern", "business analyst",
                "business development", "mba",
            ]):
                if href.startswith("/"):
                    href = f"https://simplify.jobs{href}"
                company_el = card.select_one("[class*='company']")
                results.append(RawJob(
                    title=title,
                    company=company_el.get_text(strip=True) if company_el else "",
                    url=href,
                ))
        return results
