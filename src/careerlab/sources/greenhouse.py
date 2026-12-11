"""Fonte Greenhouse: vagas do quadro público de uma empresa.

Endpoint: GET https://boards-api.greenhouse.io/v1/boards/<empresa>/jobs?content=true
Sem login, sem token. A API devolve todas as vagas numa resposta só; o filtro
por termo e por remoto é feito aqui, e o limite corta a lista.
"""

from __future__ import annotations

import html
import time
import urllib.parse
from collections.abc import Callable, Iterator
from typing import Any

from careerlab.domain.models import JobOpportunity, WorkMode
from careerlab.sources import gupy as _gupy
from careerlab.sources.gupy import (
    DEFAULT_MAX_REQUESTS,
    DEFAULT_MIN_INTERVAL,
    DEFAULT_TIMEOUT,
    Fetcher,
    _clean_text,
    _parse_datetime,
)

BASE_URL = "https://boards-api.greenhouse.io/v1/boards"


class GreenhouseError(RuntimeError):
    pass


def _http_fetch(url: str, timeout: float) -> Any:
    try:
        return _gupy._http_fetch(url, timeout)
    except _gupy.GupyError as exc:
        raise GreenhouseError(str(exc).replace("Gupy", "Greenhouse")) from exc


def _work_mode(location: str) -> WorkMode:
    return WorkMode.REMOTE if "remote" in location.lower() or "remoto" in location.lower() else WorkMode.UNKNOWN


def job_from_greenhouse(item: dict[str, Any], company: str) -> JobOpportunity:
    location = ((item.get("location") or {}).get("name") or "").strip()
    return JobOpportunity(
        source="greenhouse",
        external_id=str(item["id"]),
        title=(item.get("title") or "").strip(),
        company=(item.get("company_name") or company).strip(),
        description=_clean_text(html.unescape(item.get("content") or "")),
        url=item.get("absolute_url") or None,
        location=location or None,
        work_mode=_work_mode(location),
        published_at=_parse_datetime(item.get("first_published") or item.get("updated_at")),
    )


class GreenhouseSource:
    name = "greenhouse"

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
        slug = urllib.parse.quote(self.company, safe="")
        return f"{BASE_URL}/{slug}/jobs?content=true"

    def collect(self) -> Iterator[JobOpportunity]:
        if not self.company:
            raise GreenhouseError("Empresa não informada")
        if self.limit == 0:
            return
        self.requests_made += 1
        payload = self._fetch(self.build_url(), self.timeout)
        items = payload.get("jobs") if isinstance(payload, dict) else None
        if not isinstance(items, list):
            raise GreenhouseError("Resposta do Greenhouse sem lista de vagas")
        yielded = 0
        for item in items:
            job = job_from_greenhouse(item, self.company)
            if self.term and self.term.lower() not in f"{job.title} {job.description}".lower():
                continue
            if self.remote and job.work_mode is not WorkMode.REMOTE:
                continue
            yield job
            yielded += 1
            if yielded >= self.limit:
                return

