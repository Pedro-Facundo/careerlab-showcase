from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

from careerlab.domain.models import JobOpportunity
from careerlab.io.serialization import job_from_dict


class ManualJSONSource:
    name = "manual-json"

    def __init__(self, paths: Iterable[str | Path]) -> None:
        self.paths = tuple(Path(path) for path in paths)

    def collect(self) -> Iterable[JobOpportunity]:
        for path in self.paths:
            with path.open("r", encoding="utf-8") as handle:
                payload = json.load(handle)
            yield job_from_dict(payload)
