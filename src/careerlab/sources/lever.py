"""Fonte Lever: vagas do quadro público de uma empresa.

Endpoint: GET https://api.lever.co/v0/postings/<empresa>?mode=json
Sem login, sem token. A API devolve a lista inteira; o filtro por termo e por
remoto é feito aqui, e o limite corta a lista.
"""

from __future__ import annotations

import time
import urllib.parse
from collections.abc import Callable, Iterator
from datetime import datetime, timezone
from typing import Any

from careerlab.domain.models import JobOpportunity, WorkMode
from careerlab.sources import gupy as _gupy
from careerlab.sources.gupy import (
    DEFAULT_MAX_REQUESTS,
    DEFAULT_MIN_INTERVAL,
    DEFAULT_TIMEOUT,
    Fetcher,
    _clean_text,
)

BASE_URL = "https://api.lever.co/v0/postings"

_WORK_MODES = {
    "remote": WorkMode.REMOTE,
    "hybrid": WorkMode.HYBRID,
    "on-site": WorkMode.ONSITE,
    "onsite": WorkMode.ONSITE,
}


class LeverError(RuntimeError):
    pass


def _http_fetch(url: str, timeout: float) -> Any:
    try:
        return _gupy._http_fetch(url, timeout)
    except _gupy.GupyError as exc:
        raise LeverError(str(exc).replace("Gupy", "Lever")) from exc


def job_from_lever(item: dict[str, Any], company: str) -> JobOpportunity:
    categories = item.get("categories") or {}
    location = (categories.get("location") or "").strip()
    created = item.get("createdAt")
    published = (
        datetime.fromtimestamp(created / 1000, tz=timezone.utc)
        if isinstance(created, (int, float))
        else None
    )
    mode = _WORK_MODES.get(str(item.get("workplaceType") or "").lower(), WorkMode.UNKNOWN)
    return JobOpportunity(
        source="lever",
        external_id=str(item["id"]),
        title=(item.get("text") or "").strip(),
        company=company,
        description=item.get("descriptionPlain") or _clean_text(item.get("description")),
        url=item.get("hostedUrl") or None,
        location=location or None,
        work_mode=mode,
        published_at=published,
    )


class LeverSource:
    name = "lever"

    def __init__(
        self,
        company: str,
        term: str | None = None,
        remote: bool = False,
        limit: int = 50,
        max_requests: int = DEFAULT_MAX_REQUESTS,
        min_interval: float = DEFAULT_MIN_INTERVAL,
        timeout: float = DEFAULT_TIMEOUT,
        fetcher: Fetcher | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.company, self.term, self.remote = company.strip(), term, remote
        self.limit = max(0, limit)
        self.max_requests = max(1, max_requests)
        self.min_interval = min_interval
        self.timeout = timeout
        self._fetch = fetcher or _http_fetch
        self.requests_made = 0

    def build_url(self) -> str:
        return f"{BASE_URL}/{urllib.parse.quote(self.company, safe='')}?mode=json"

    def collect(self) -> Iterator[JobOpportunity]:
        if not self.company:
            raise LeverError("Empresa não informada")
        if self.limit == 0:
            return
        self.requests_made += 1
        items = self._fetch(self.build_url(), self.timeout)
        if not isinstance(items, list):
            raise LeverError("Resposta do Lever sem lista de vagas")
        yielded = 0
        for item in items:
            job = job_from_lever(item, self.company)
            if self.term and self.term.lower() not in f"{job.title} {job.description}".lower():
                continue
            if self.remote and job.work_mode is not WorkMode.REMOTE:
                continue
            yield job
            yielded += 1
            if yielded >= self.limit:
                return
