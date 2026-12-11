"""Fonte Gupy: busca vagas pela API JSON pública do portal (portal.gupy.io).

Endpoint: GET https://portal.gupy.io/api/job-search/jobs
Parâmetros usados: jobName, city, state, workplaceType, limit, offset.
Sem login, sem token. O robots.txt do portal não proíbe nenhum caminho.
"""

from __future__ import annotations

import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime, timezone
from typing import Any

from careerlab.domain.models import JobOpportunity, WorkMode

BASE_URL = "https://portal.gupy.io/api/job-search/jobs"
USER_AGENT = "Mozilla/5.0 (compatible; careerlab-source/1.0)"
PAGE_SIZE = 20
DEFAULT_MIN_INTERVAL = 1.0
DEFAULT_TIMEOUT = 20.0
DEFAULT_MAX_REQUESTS = 10

_WORK_MODES = {
    "remote": WorkMode.REMOTE,
    "hybrid": WorkMode.HYBRID,
    "on-site": WorkMode.ONSITE,
    "onsite": WorkMode.ONSITE,
}

Fetcher = Callable[[str, float], Any]


class GupyError(RuntimeError):
    pass


def _http_fetch(url: str, timeout: float) -> Any:
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise GupyError(f"Gupy respondeu HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise GupyError(f"Falha ao consultar a Gupy: {exc}") from exc


def _clean_text(value: str | None) -> str:
    text = re.sub(r"<[^>]+>", " ", value or "")
    text = html.unescape(text).replace("\xa0", " ")
    return re.sub(r"[ \t]+", " ", text).strip()


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def job_from_gupy(item: dict[str, Any]) -> JobOpportunity:
    city = (item.get("city") or "").strip()
    state = (item.get("state") or "").strip()
    location = ", ".join(part for part in (city, state) if part) or None
    return JobOpportunity(
        source="gupy",
        external_id=str(item["id"]),
        title=(item.get("name") or "").strip(),
        company=(item.get("careerPageName") or "").strip(),
        description=_clean_text(item.get("description")),
        url=item.get("jobUrl") or None,
        location=location,
        work_mode=_WORK_MODES.get(str(item.get("workplaceType") or "").lower(), WorkMode.UNKNOWN),
        published_at=_parse_datetime(item.get("publishedDate")),
    )


class GupySource:
    name = "gupy"

    def __init__(
        self,
        term: str | None = None,
        city: str | None = None,
        state: str | None = None,
        remote: bool = False,
        limit: int = 50,
        max_requests: int = DEFAULT_MAX_REQUESTS,
        min_interval: float = DEFAULT_MIN_INTERVAL,
        timeout: float = DEFAULT_TIMEOUT,
        fetcher: Fetcher | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.term, self.city, self.state, self.remote = term, city, state, remote
        self.limit = max(0, limit)
        self.max_requests = max(1, max_requests)
        self.min_interval = min_interval
        self.timeout = timeout
        self._fetch = fetcher or _http_fetch
        self._sleep, self._clock = sleep, clock
        self.requests_made = 0
        self._last_request: float | None = None

    def build_url(self, offset: int, page_size: int) -> str:
        params: dict[str, str | int] = {"limit": page_size, "offset": offset}
        if self.term:
            params["jobName"] = self.term
        if self.city:
            params["city"] = self.city
        if self.state:
            params["state"] = self.state
        if self.remote:
            params["workplaceType"] = "remote"
        return f"{BASE_URL}?{urllib.parse.urlencode(params)}"

    def _throttled_fetch(self, url: str) -> Any:
        if self._last_request is not None:
            wait = self.min_interval - (self._clock() - self._last_request)
            if wait > 0:
                self._sleep(wait)
        self._last_request = self._clock()
        self.requests_made += 1
        return self._fetch(url, self.timeout)

    def collect(self) -> Iterator[JobOpportunity]:
        offset, yielded = 0, 0
        while yielded < self.limit and self.requests_made < self.max_requests:
            page_size = min(PAGE_SIZE, self.limit - yielded)
            payload = self._throttled_fetch(self.build_url(offset, page_size))
            items = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(items, list):
                raise GupyError("Resposta da Gupy sem lista de vagas")
            if not items:
                return
            for item in items:
                if yielded >= self.limit:
                    return
                yield job_from_gupy(item)
                yielded += 1
            offset += len(items)
            total = (payload.get("pagination") or {}).get("total")
            if isinstance(total, int) and offset >= total:
                return


def collect_all(source: GupySource) -> Iterable[JobOpportunity]:
    return list(source.collect())
