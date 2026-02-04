"""Y Combinator Work at a Startup crawler with input validation."""

import json
from bs4 import BeautifulSoup
from crawlers.base import BaseCrawler, RawJob, logger


class WaaSCrawler(BaseCrawler):
    name = "workatastartup"

    def crawl(self) -> list[RawJob]:
        urls = [
            "https://www.workatastartup.com/jobs?query=product+manager+intern&type=intern",
            "https://www.workatastartup.com/jobs?query=venture+capital+intern&type=intern",
            "https://www.workatastartup.com/jobs?query=MBA+intern&type=intern",
        ]
        jobs = []
        seen = set()
        for url in urls:
            try:
                resp = self._get(url)
            except Exception as e:
                logger.warning("WaaS error: failed to fetch")
                continue
            for job in self._parse(resp.text):
                if job.url not in seen:
                    seen.add(job.url)
                    jobs.append(job)
        return jobs

    def _parse(self, html: str) -> list[RawJob]:
        soup = BeautifulSoup(html, "lxml")
        results = []

        # Try Next.js data
        script = soup.select_one("script#__NEXT_DATA__")
        if script and script.string:
            try:
                data = json.loads(script.string)

                # Validate JSON structure
                if not isinstance(data, dict):
                    raise ValueError("Expected dict from JSON data")

                props = data.get("props")
                if not isinstance(props, dict):
                    raise ValueError("Invalid props structure")

                page_props = props.get("pageProps")
                if not isinstance(page_props, dict):
                    raise ValueError("Invalid pageProps structure")

                job_list = page_props.get("jobs", [])
                if not isinstance(job_list, list):
                    raise ValueError("Expected list of jobs")

                for j in job_list:
                    if not isinstance(j, dict):
                        continue

                    # Safely extract title
                    title = j.get("title", "")
                    if not isinstance(title, str):
                        title = str(title) if title else ""

                    # Safely extract company (may be dict or string)
                    company_data = j.get("company")
                    if isinstance(company_data, dict):
                        company = company_data.get("name", "")
                    else:
                        company = j.get("company_name", "")
                    if not isinstance(company, str):
                        company = str(company) if company else ""

                    # Safely extract slug/id
                    slug = j.get("slug", "") or j.get("id", "")
                    if not isinstance(slug, str):
                        slug = str(slug) if slug else ""

                    # Safely extract location
                    location = j.get("location", "") or j.get("pretty_location", "")
                    if not isinstance(location, str):
                        location = str(location) if location else ""

                    if title and slug:
                        results.append(RawJob(
                            title=title[:500],  # Limit field lengths
                            company=company[:200],
                            url=f"https://www.workatastartup.com/jobs/{slug}"[:2000],
                            location=location[:200],
                        ))
                return results

            except json.JSONDecodeError:
                logger.warning("WaaS JSON parse error: invalid JSON")
            except (ValueError, KeyError, TypeError) as e:
                logger.warning(f"WaaS data structure error: {type(e).__name__}")

        # Fallback: HTML parsing
        for card in soup.select("[class*='job-listing'], [class*='JobListing'], .job-card, tr"):
            link = card.select_one("a[href*='/jobs/']")
            if not link:
                continue
            title = link.get_text(strip=True)
            href = link.get("href", "")
            if not title or not href:
                continue
            if href.startswith("/"):
                href = f"https://www.workatastartup.com{href}"

            company_el = card.select_one("[class*='company'], .company-name")
            company = company_el.get_text(strip=True) if company_el else ""
            loc_el = card.select_one("[class*='location']")
            location = loc_el.get_text(strip=True) if loc_el else ""

            results.append(RawJob(
                title=title[:500],
                company=company[:200],
                url=href[:2000],
                location=location[:200],
            ))
        return results
