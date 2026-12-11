from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol

from careerlab.domain.models import JobOpportunity


class JobSource(Protocol):
    name: str

    def collect(self) -> Iterable[JobOpportunity]: ...
