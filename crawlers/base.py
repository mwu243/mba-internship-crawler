"""Base crawler with security hardening."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
import requests
import time

from core.logger import get_logger, sanitize_error

logger = get_logger("crawler")


@dataclass
class RawJob:
    title: str
    company: str
    url: str
    location: str = ""
    description_snippet: str = ""
    posted_date: str | None = None


class BaseCrawler(ABC):
    name: str = "base"

    # Rate limiting configuration
    DEFAULT_DELAY = 1.0  # seconds between requests
    MAX_RETRIES = 3
    BACKOFF_FACTOR = 2.0  # exponential backoff multiplier

    def __init__(self, config: dict):
        self.config = config
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": config.get("user_agent", "MBA-Internship-Crawler/1.0"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        })

        # Get configurable timeouts
        self._request_timeout = config.get("request_timeout", 30)
        self._request_delay = config.get("request_delay", self.DEFAULT_DELAY)

    def _get(self, url: str, **kwargs) -> requests.Response:
        """
        Make a GET request with security hardening.

        - Enforces SSL verification (cannot be disabled)
        - Implements exponential backoff for rate limiting
        - Sanitizes error messages
        """
        # SECURITY: Prevent SSL verification bypass
        if kwargs.get("verify") is False:
            raise ValueError("SSL verification cannot be disabled for security reasons")

        # Force SSL verification
        kwargs["verify"] = True
        kwargs.setdefault("timeout", self._request_timeout)

        last_error = None

        for attempt in range(self.MAX_RETRIES):
            # Polite delay between requests
            if attempt > 0:
                # Exponential backoff for retries
                delay = self._request_delay * (self.BACKOFF_FACTOR ** attempt)
                logger.debug(f"Retry {attempt + 1}/{self.MAX_RETRIES} after {delay:.1f}s delay")
                time.sleep(delay)
            else:
                time.sleep(self._request_delay)

            try:
                resp = self.session.get(url, **kwargs)

                # Handle rate limiting (HTTP 429)
                if resp.status_code == 429:
                    retry_after = resp.headers.get("Retry-After")
                    if retry_after:
                        try:
                            wait_time = min(int(retry_after), 60)  # Cap at 60 seconds
                        except ValueError:
                            wait_time = self._request_delay * (self.BACKOFF_FACTOR ** (attempt + 1))
                    else:
                        wait_time = self._request_delay * (self.BACKOFF_FACTOR ** (attempt + 1))

                    logger.warning(f"Rate limited (429) on {url}, waiting {wait_time:.1f}s")
                    time.sleep(wait_time)
                    continue

                resp.raise_for_status()
                return resp

            except requests.exceptions.SSLError as e:
                logger.error(f"SSL error for {url}: certificate verification failed")
                raise  # Don't retry SSL errors

            except requests.exceptions.Timeout as e:
                last_error = e
                logger.warning(f"Timeout on {url} (attempt {attempt + 1}/{self.MAX_RETRIES})")

            except requests.exceptions.ConnectionError as e:
                last_error = e
                logger.warning(f"Connection error on {url} (attempt {attempt + 1}/{self.MAX_RETRIES})")

            except requests.exceptions.HTTPError as e:
                # Don't retry client errors (4xx) except 429
                if e.response is not None and 400 <= e.response.status_code < 500:
                    if e.response.status_code != 429:
                        logger.error(f"HTTP {e.response.status_code} on {url}")
                        raise
                last_error = e
                logger.warning(f"HTTP error on {url} (attempt {attempt + 1}/{self.MAX_RETRIES})")

            except requests.exceptions.RequestException as e:
                last_error = e
                logger.warning(f"Request error on {url}: {sanitize_error(e)}")

        # All retries exhausted
        logger.error(f"Failed after {self.MAX_RETRIES} attempts: {url}")
        if last_error:
            raise last_error
        raise requests.exceptions.RequestException(f"Failed to fetch {url}")

    @abstractmethod
    def crawl(self) -> list[RawJob]:
        ...
