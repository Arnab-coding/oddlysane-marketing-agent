import logging
import time
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests

from config import settings

log = logging.getLogger(__name__)

# Retry only temporary network failures and transient server/rate-limit responses.
MAX_ATTEMPTS = 3
BACKOFF_SECONDS = 2
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class SiteClient:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers["User-Agent"] = settings.user_agent
        self._robots = {}
        self._last = 0.0
        # Separate connection and read limits prevent one slow page from
        # holding the entire catalogue run for an excessive period.
        self.timeout = (5, 20)

    def _polite_wait(self):
        wait = settings.delay - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)

    def _request(self, url, allow_not_found=False):
        """Fetch a URL with bounded retries for transient failures only."""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            self._polite_wait()
            try:
                response = self.session.get(url, timeout=self.timeout)
                self._last = time.monotonic()
                if response.status_code in RETRYABLE_STATUS_CODES:
                    if attempt < MAX_ATTEMPTS:
                        delay = BACKOFF_SECONDS * (2 ** (attempt - 1))
                        log.warning(
                            "Temporary HTTP %s for %s; retrying in %ss (%s/%s)",
                            response.status_code, url, delay, attempt, MAX_ATTEMPTS,
                        )
                        time.sleep(delay)
                        continue
                if allow_not_found and response.status_code in (404, 410):
                    return response
                response.raise_for_status()
                return response
            except (requests.Timeout, requests.ConnectionError):
                self._last = time.monotonic()
                if attempt >= MAX_ATTEMPTS:
                    log.exception("HTTP request failed after %s attempts: %s", MAX_ATTEMPTS, url)
                    raise
                delay = BACKOFF_SECONDS * (2 ** (attempt - 1))
                log.warning(
                    "Temporary network failure for %s; retrying in %ss (%s/%s)",
                    url, delay, attempt, MAX_ATTEMPTS,
                )
                time.sleep(delay)
        # The loop returns or raises on every path; this is defensive.
        raise requests.RequestException(f"Request failed after {MAX_ATTEMPTS} attempts: {url}")

    def allowed(self, url):
        p = urlparse(url)
        origin = f"{p.scheme}://{p.netloc}"
        if origin not in self._robots:
            rp = RobotFileParser()
            rp.set_url(origin + "/robots.txt")
            try:
                r = self._request(rp.url, allow_not_found=True)
                if r.status_code in (404, 410):
                    self._robots[origin] = True
                elif r.status_code >= 400:
                    self._robots[origin] = False
                else:
                    rp.parse(r.text.splitlines())
                    self._robots[origin] = rp
            except requests.RequestException as exc:
                # Fail closed: never crawl when robots.txt cannot be verified.
                log.warning("robots.txt could not be verified after retries: %s", exc)
                self._robots[origin] = False
        policy = self._robots[origin]
        return policy if isinstance(policy, bool) else policy.can_fetch(settings.user_agent, url)

    def get(self, url, check_robots=True):
        if check_robots and not self.allowed(url):
            log.info("Skipped disallowed/unverified URL: %s", url)
            return None
        try:
            return self._request(url)
        except requests.RequestException:
            log.exception("HTTP request failed: %s", url)
            raise
