import time
import logging
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
import requests
from config import settings

log = logging.getLogger(__name__)

class SiteClient:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers["User-Agent"] = settings.user_agent
        self._robots = {}
        self._last = 0.0
        # Separate connection and read limits prevent one slow page from
        # holding the entire catalogue run for an excessive period.
        self.timeout = (5, 12)

    def allowed(self, url):
        p = urlparse(url)
        origin = f"{p.scheme}://{p.netloc}"
        if origin not in self._robots:
            rp = RobotFileParser()
            rp.set_url(origin + "/robots.txt")
            try:
                r = self.session.get(rp.url, timeout=self.timeout)
                if r.status_code in (404, 410):
                    self._robots[origin] = True
                elif r.status_code >= 400:
                    self._robots[origin] = False
                else:
                    rp.parse(r.text.splitlines())
                    self._robots[origin] = rp
            except requests.RequestException as exc:
                log.warning("robots.txt could not be verified: %s", exc)
                self._robots[origin] = False
        policy = self._robots[origin]
        return policy if isinstance(policy, bool) else policy.can_fetch(settings.user_agent, url)

    def get(self, url, check_robots=True):
        if check_robots and not self.allowed(url):
            log.info("Skipped disallowed/unverified URL: %s", url)
            return None
        wait = settings.delay - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        try:
            response = self.session.get(url, timeout=self.timeout)
            self._last = time.monotonic()
            response.raise_for_status()
            return response
        except requests.RequestException:
            log.exception("HTTP request failed: %s", url)
            raise
