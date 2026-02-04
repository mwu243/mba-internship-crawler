"""Ashby ATS board crawler with input validation."""

import json
from bs4 import BeautifulSoup
from crawlers.base import BaseCrawler, RawJob, logger


class AshbyCrawler(BaseCrawler):
    name = "ashby"

    def crawl(self) -> list[RawJob]:
        cfg = self.config.get("crawlers", {}).get("ashby_boards", {})
        boards = cfg.get("boards", [])
        jobs = []
        for board in boards:
            company = board["company"]
            slug = board["board"]
            url = f"https://jobs.ashbyhq.com/{slug}"
            try:
                resp = self._get(url)
            except Exception as e:
                logger.warning(f"Ashby error ({company}): failed to fetch")
                continue
            jobs.extend(self._parse_board(resp.text, company, url))
        return jobs

    def _parse_board(self, html: str, company: str, base_url: str) -> list[RawJob]:
        soup = BeautifulSoup(html, "lxml")
        results = []

        # Ashby embeds job data in a __NEXT_DATA__ script tag (Next.js)
        script = soup.select_one("script#__NEXT_DATA__")
        if script and script.string:
            try:
                data = json.loads(script.string)

                # Validate JSON structure before accessing
                if not isinstance(data, dict):
                    raise ValueError("Expected dict from JSON data")

                props = data.get("props")
                if not isinstance(props, dict):
                    raise ValueError("Invalid props structure")

                page_props = props.get("pageProps")
                if not isinstance(page_props, dict):
                    raise ValueError("Invalid pageProps structure")

                job_board = page_props.get("jobBoard")
                if not isinstance(job_board, dict):
                    raise ValueError("Invalid jobBoard structure")

                job_postings = job_board.get("jobPostings", [])
                if not isinstance(job_postings, list):
                    raise ValueError("Expected list of job postings")

                for jp in job_postings:
                    if not isinstance(jp, dict):
                        continue

                    # Safely extract with type validation
                    title = jp.get("title", "")
                    if not isinstance(title, str):
                        title = str(title) if title else ""

                    job_id = jp.get("id", "")
                    if not isinstance(job_id, str):
                        job_id = str(job_id) if job_id else ""

                    location = jp.get("locationName", "") or jp.get("location", "")
                    if not isinstance(location, str):
                        location = str(location) if location else ""

                    team = jp.get("departmentName", "") or jp.get("team", "")
                    if not isinstance(team, str):
                        team = str(team) if team else ""

                    if title and job_id:
                        results.append(RawJob(
                            title=title[:500],  # Limit field lengths
                            company=company[:200],
                            url=f"{base_url}/{job_id}"[:2000],
                            location=location[:200],
                            description_snippet=team[:500],
                        ))
                return results

            except json.JSONDecodeError as e:
                logger.warning(f"Ashby JSON parse error for {company}: invalid JSON")
            except (ValueError, KeyError, TypeError) as e:
                logger.warning(f"Ashby data structure error for {company}: {type(e).__name__}")

        # Fallback: parse HTML links
        for link in soup.select("a[href*='/jobs/'], a[href*='/posting/']"):
            title = link.get_text(strip=True)
            href = link.get("href", "")
            if title and href and len(title) > 5:
                if href.startswith("/"):
                    href = f"https://jobs.ashbyhq.com{href}"
                results.append(RawJob(
                    title=title[:500],
                    company=company[:200],
                    url=href[:2000],
                ))
        return results
