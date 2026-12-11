from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from careerlab.domain.models import JobOpportunity
from careerlab.storage.repository import CareerRepository


@dataclass(frozen=True, slots=True)
class IngestionReport:
    received: int
    unique: int
    fingerprints: tuple[str, ...]
    duplicates: int = 0
    possible_duplicates: int = 0


def ingest_opportunities(
    repository: CareerRepository,
    opportunities: Iterable[JobOpportunity],
) -> IngestionReport:
    fingerprints: list[str] = []
    for opportunity in opportunities:
        fingerprints.append(repository.upsert_opportunity(opportunity))

    unique_fingerprints = tuple(dict.fromkeys(fingerprints))
    touched = set(unique_fingerprints)
    links = [
        link
        for link in repository.list_opportunity_links()
        if link.fingerprint in touched
    ]
    return IngestionReport(
        received=len(fingerprints),
        unique=len(unique_fingerprints),
        fingerprints=unique_fingerprints,
        duplicates=sum(1 for link in links if link.relation == "duplicada"),
        possible_duplicates=sum(1 for link in links if link.relation == "possivel_repetida"),
    )
